# Invoice Extraction API

A FastAPI service that turns an invoice file into structured JSON. [Docling](https://github.com/docling-project/docling) reads the document (including OCR and tables), and Google Gemini extracts the fields.

## Features

- Accepts PDF, JPG, PNG and UTF-8 TXT files up to 5 MB
- Returns output validated against a Pydantic schema, with one retry if validation fails
- Extracts header fields, line items, adjustments and reference numbers
- Flags invoices whose figures don't add up, or files containing several invoices

## How it works

1. The uploaded file is converted to Markdown text, page by page.
2. The text is sent to Gemini (`gemini-3.5-flash-lite`) with a JSON schema.
3. The reply is validated and the arithmetic is checked in Python.

## Setup

You need Python 3.14+, [uv](https://docs.astral.sh/uv/) and a [Gemini API key](https://aistudio.google.com/apikey).

```bash
git clone https://github.com/dihaz-ayman/Invoice_Extraction_API.git
cd Invoice_Extraction_API
uv sync
```

Set your key as an environment variable:

```bash
# macOS / Linux
export GEMINI_API_KEY="your-key"

# Windows PowerShell
$env:GEMINI_API_KEY="your-key"
```

## Run

```bash
uv run uvicorn extractor.app:App --reload
```

Open http://127.0.0.1:8000/docs to try it in the browser.

## API

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/extract` | Upload an invoice as `file`, get JSON back |

```bash
curl -F "file=@invoice.pdf" http://127.0.0.1:8000/extract
```

The response contains `vendor_name`, `invoice_number`, `invoice_date`, `due_date`, `currency`, `document_type`, `total_amount`, `tax`, `subtotal`, `line_items`, `adjustments`, `flagged` and `references`. Missing values are `null` or empty lists.

### Errors

| Code | Meaning |
|---|---|
| 400 | File couldn't be read, or TXT isn't UTF-8 |
| 413 | File or text is too large |
| 415 | Unsupported file format |
| 422 | Document is unreadable or has no text |
| 429 | Gemini rate limit reached |
| 502 | Extraction failed or the model returned invalid data |

## Project structure

```
src/extractor/
  app.py              API routes
  txt_extraction.py   Document to text
  LLM_endpoint.py     Gemini calls
  prompts.py          Extraction prompts
  schemas.py          Output models and checks
tests/                Tests
```

## Note

Document contents are sent to Google's Gemini API, so check that this is acceptable before uploading sensitive invoices.
