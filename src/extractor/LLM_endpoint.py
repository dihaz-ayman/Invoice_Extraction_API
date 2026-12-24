import logging
from functools import lru_cache
from typing import TypeVar

from fastapi import HTTPException
from google import genai
from pydantic import BaseModel, ValidationError

logger = logging.getLogger(__name__)
client = genai.Client()

ModelT = TypeVar("ModelT", bound=BaseModel)
LLM = "gemini-3.5-flash-lite"


@lru_cache
def get_token_limit() -> int:
    return client.models.get(model=LLM).input_token_limit


def get_response(prompt: str, pydantic_model: type[ModelT]) -> ModelT:
    if not isinstance(prompt, str) or not prompt.strip():
        raise TypeError("prompt must be a non-empty str")
    if not (isinstance(pydantic_model, type) and issubclass(pydantic_model, BaseModel)):
        raise TypeError("pydantic_model must be a Pydantic BaseModel subclass")

    response_format = {
        "type": "text",
        "mime_type": "application/json",
        "schema": pydantic_model.model_json_schema(),
    }

    try:
        tokens = client.models.count_tokens(model=LLM, contents=prompt).total_tokens
        if tokens > get_token_limit():
            raise HTTPException(413, detail="Too many tokens, try a smaller file.")
        logger.info("Json extraction request sent to LLM, waiting for response ...")
        response = client.interactions.create(
            model=LLM, input=prompt, response_format=response_format
        )
        try:
            return pydantic_model.model_validate_json(response.output_text)
            
        except ValidationError as e:
            logger.info("LLM respnce had error trying again ...")
            retry = client.interactions.create(
                model=LLM,
                input=f"Try again, your output failed validation:\n{e}",
                response_format=response_format,
                previous_interaction_id=response.id,
            )
            return pydantic_model.model_validate_json(retry.output_text)

    except HTTPException:
        raise
    except ValidationError as e:
        logger.exception("Validation failed twice")
        raise HTTPException(502, detail="Model returned invalid data.") from e
    except Exception as e:
        logger.exception("LLM call failed")
        # .code is on models errors, .status_code on interactions errors
        status = getattr(e, "status_code", None) or getattr(e, "code", None)
        if status == 429:
            raise HTTPException(429, detail="Rate limited, try again later.") from e
        raise HTTPException(502, detail="Extraction failed.") from e