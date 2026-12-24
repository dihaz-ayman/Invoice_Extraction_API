import json
from types import SimpleNamespace

import pymupdf
import pytest
from fastapi.testclient import TestClient



import extractor

http = TestClient(extractor.App)


class FakeGemini:
    """Stands in for genai.Client(). Returns the saved replies in order."""

    def __init__(self, replie: str):
        self.replie = replie
        self.interactions = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        reply = self.replie
        return SimpleNamespace(output_text=reply)


def make_pdf(text: str | None) -> bytes:
    """Build a tiny PDF. text=None gives a blank page, like a scan with no text layer."""
    doc = pymupdf.open()
    page = doc.new_page()
    if text:
        page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data

def post(pdf_bytes):
    return http.post(
        "/extract",
        files={"file": ("invoice.pdf", pdf_bytes, "application/pdf")}
    )

def test_good_pdf(monkeypatch):
    fake = FakeGemini(extractor.Invoice2(invoice_number = "A-1", total_amount = 10.5).model_dump_json())
    monkeypatch.setattr(extractor.LLM_endpoint, "client", fake)  # swap the real client for the fake

    response = post(make_pdf("Invoice A-1 Total 10.50"))

    assert response.status_code == 200
    assert response.text == extractor.Invoice2(invoice_number = "A-1", total_amount = 10.5).model_dump_json()
