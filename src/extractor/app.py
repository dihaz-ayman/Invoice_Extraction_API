from fastapi import FastAPI, UploadFile, File, HTTPException
import logging
from extractor.txt_extraction import txt_extraction
from extractor.prompts import prompt1, prompt2, prompt3
from extractor.LLM_endpoint import get_response
from extractor.schemas import Invoice1, Invoice2

import logging

logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logging.getLogger("extractor").setLevel(logging.INFO) 

logger = logging.getLogger(__name__)

App = FastAPI()

@App.get("/health")
def health():
    print("begining extraction process...")
    return {"status": "ok"}

@App.post("/extract")
def extract(file: UploadFile = File(...)):
    logger.info("begining extraction process...")
    if file.size > 5000000 :
        raise HTTPException(status_code=413, detail="file must be less then 5Mb.")
    file.filename

    file_text = txt_extraction(file)

    if not file_text.strip():
        raise HTTPException(status_code=422, detail="No extractable text found")
    prompt = (f"{prompt3}{file_text}\n</document>")
    # Send to LLM

    response = get_response(prompt,Invoice2)
    logger.info("All done!")
    return response