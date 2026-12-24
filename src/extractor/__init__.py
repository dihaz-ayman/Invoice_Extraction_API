from .app import App

from . import app
from . import LLM_endpoint
from . import schemas
from . import prompts
from . import txt_extraction

from .schemas import Invoice2



def main() -> None:
    print("Hello from my-go-of-doc-extraction!")
