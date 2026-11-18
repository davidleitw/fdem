"""A stand-in for fdem.Extractor so the demo's UI can be judged without a GPU (FDEM_DEMO_MOCK=1).

It keeps canned model answers for the presets and runs them through the real API post-processing (fdem.serve.finish),
so spans, null reasons, unresolved entries and the min_confidence gate behave as in production. Any other document
gets every field back empty.
"""

import hashlib
import json
import random
import time
from datetime import date
from pathlib import Path

from fdem.serve import ExtractionError, _decode_media, finish, validate

HERE = Path(__file__).parent
PROMPT_VERSIONS = {"fdem-9b": "general-v7-en", "fdem-4b": "general-v8-en"}

# What the model writes for each preset (before the API converts and checks it), with its confidence per field.
CANNED = {
    "invoice": {
        "answers": {"invoice_number": "INV-1042", "company": "Acme Trading Ltd.", "invoice_date": "2026-04-17",
                    "total_due": 3480, "due_date": None,
                    "items": [{"description": "Blue notebooks", "amount": 1200},
                              {"description": "Thermal paper rolls", "amount": 2280}]},
        "confidence": {"invoice_number": 0.9981, "company": 0.8712, "invoice_date": 0.9954, "total_due": 0.9702,
                       "items": 0.9135, "due_date": 0.9641},
        "usage": (412, 71),
    },
    "notice": {
        "answers": {"work_date": "2026-11-12", "start_time": "晚上8點", "duration": "PT2H", "move_cars_by": "開工前",
                    "contact_phone": None},
        "confidence": {"work_date": 0.9932, "start_time": 0.9318, "duration": 0.8807, "move_cars_by": 0.5264,
                       "contact_phone": 0.9873},
        "usage": (356, 48),
    },
    "receipt": {
        "answers": {"merchant_name": "la Poire Café", "purchase_date": "2021-10-24", "total_amount": 395,
                    "vat_amount": 48.51, "receipt_number": "29252", "tax_registration_number": None},
        "confidence": {"merchant_name": 0.9412, "purchase_date": 0.9718, "total_amount": 0.9603, "vat_amount": 0.7126,
                       "receipt_number": 0.5831, "tax_registration_number": 0.8347},
        "usage": (1846, 66),
    },
    "form": {
        "answers": {"llp_name": "Aldersgate Moor Partners LLP", "new_office_building": "Suite 5",
                    "new_office_street": "21 Exchange Quay", "new_office_street_line_2": None,
                    "new_office_post_town": "Salford", "new_office_county": "Greater Manchester",
                    "new_office_country": "England"},
        "confidence": {"llp_name": 0.9902, "new_office_building": 0.9655, "new_office_street": 0.9811,
                       "new_office_street_line_2": 0.9124, "new_office_post_town": 0.9934,
                       "new_office_county": 0.9587, "new_office_country": 0.9951},
        "usage": (2214, 74),
    },
    "business": {
        "answers": {"filer_ein": "521759743", "filer_name": "ROTARY CLUB OF ANNAPOLIS FOUNDATION",
                    "tax_period_end_date": "2025-06-30", "tax_year": 2024, "total_501c3_org_count": None,
                    "total_other_org_count": 3},
        "confidence": {"filer_ein": 0.8143, "filer_name": 0.9887, "tax_period_end_date": 0.9692, "tax_year": 0.9935,
                       "total_501c3_org_count": 0.6218, "total_other_org_count": 0.9046},
        "usage": (1978, 69),
    },
}


def _fingerprints():
    """Preset id by document text, and by image content hash."""
    found = {}
    for preset in json.loads((HERE / "examples" / "presets.json").read_text()):
        key = preset["state"] if preset["kind"] == "text" else hashlib.sha256((HERE / "examples" / preset["image"]).read_bytes()).hexdigest()
        found[key] = preset["id"]
    return found


class MockExtractor:
    def __init__(self, name):
        self.info = {"model_id": f"davidleitw/{name}", "prompt_version": PROMPT_VERSIONS[name], "backend": "mock"}
        self.fingerprints = _fingerprints()

    def extract(self, state=None, fields=None, reference_date=None, min_confidence=None,
                image=None, pdf=None, page=None, mode=None):
        body = {k: v for k, v in {"state": state, "fields": fields, "image": image, "pdf": pdf, "page": page,
                                  "mode": mode, "reference_date": reference_date,
                                  "min_confidence": min_confidence}.items() if v is not None}
        if err := validate(body):
            raise ExtractionError(400, **err)
        if image is not None:
            data, _ = _decode_media(image, "image")
            key = hashlib.sha256(data).hexdigest()
        else:
            key = state
        canned = CANNED.get(self.fingerprints.get(key), {"answers": {}, "confidence": {}, "usage": (900, 40)})
        time.sleep(random.uniform(0.6, 1.4))
        fields = {k: v | {"instructions": v.get("instructions", "")} for k, v in fields.items()}
        answers = {k: canned["answers"].get(k) for k in fields}
        confidence = {k: canned["confidence"].get(k, 0.97) for k in fields}
        reference = date.fromisoformat(reference_date) if reference_date else None
        response = finish(answers, {}, fields, state or "", reference, confidence, min_confidence)
        prompt, output = canned["usage"]
        response |= {"model": self.info.copy(),
                     "usage": {"prompt_tokens": prompt + 18 * len(fields), "cached_tokens": None, "output_tokens": output}}
        if pdf is not None:
            response["state"] = ""
        return response
