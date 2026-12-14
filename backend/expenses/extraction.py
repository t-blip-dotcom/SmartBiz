"""Receipt extraction. Output is only a SUGGESTION: the user must review and confirm before an expense exists."""
import hashlib
from datetime import date
from decimal import Decimal, InvalidOperation

import requests
from django.conf import settings

CATEGORY_KEYWORDS = {
    "Supplies and products": ["shampoo", "gel", "dye", "colour", "color", "braid", "weave", "wig", "nail", "polish",
                              "cream", "oil", "conditioner", "hair", "beauty", "cosmetic", "supplies", "wholesale"],
    "Electricity and water": ["kplc", "kenya power", "electric", "token", "water", "nairobi water", "tokens"],
    "Internet and communication": ["safaricom", "airtel", "wifi", "internet", "data bundle", "airtime", "zuku", "faiba"],
    "Transport": ["uber", "bolt", "fuel", "petrol", "matatu", "transport", "delivery", "little", "shell", "total"],
    "Rent": ["rent", "landlord", "lease"],
    "Equipment maintenance": ["repair", "maintenance", "service fee", "dryer", "clipper", "chair", "hardware"],
    "Employee salaries": ["salary", "wages", "payroll"],
}


def suggest_category(*texts):
    blob = " ".join(t for t in texts if t).lower()
    best, score = "", 0
    for cat, words in CATEGORY_KEYWORDS.items():
        s = sum(1 for w in words if w in blob)
        if s > score:
            best, score = cat, s
    return best or "Other expenses"


def _num(v):
    try:
        return str(Decimal(str(v)).quantize(Decimal("0.01")))
    except (InvalidOperation, TypeError):
        return None


def _mock(path, name):
    h = int(hashlib.md5(name.encode()).hexdigest(), 16)
    total = 800 + h % 4000
    items = [{"description": "Hair products (demo)", "amount": _num(total * 0.7)},
             {"description": "Packaging (demo)", "amount": _num(total * 0.3)}]
    return {"merchant": "Demo Beauty Supplies Ltd", "date": date.today().isoformat(), "items": items,
            "total": _num(total), "notice": "DEMO DATA: this was not read from your file. Set OCR_PROVIDER to a real service."}


def _mindee(path, name):
    key = settings.MINDEE_API_KEY
    if not key:
        raise RuntimeError("MINDEE_API_KEY is not set.")
    with open(path, "rb") as fh:
        r = requests.post("https://api.mindee.net/v1/products/mindee/expense_receipts/v5/predict",
                          headers={"Authorization": f"Token {key}"}, files={"document": (name, fh)}, timeout=60)
    r.raise_for_status()
    pred = r.json()["document"]["inference"]["prediction"]
    val = lambda k: (pred.get(k) or {}).get("value")
    items = [{"description": li.get("description"), "amount": _num(li.get("total_amount"))}
             for li in pred.get("line_items", []) if li.get("description")]
    return {"merchant": val("supplier_name"), "date": val("date"), "items": items, "total": _num(val("total_amount")),
            "provider_category": val("category")}


def extract(path, name):
    """Returns (extracted_dict, suggested_category). Raises RuntimeError with a readable message on failure."""
    provider = settings.OCR_PROVIDER
    if provider == "mock":
        data = _mock(path, name)
    elif provider == "mindee":
        try:
            data = _mindee(path, name)
        except RuntimeError:
            raise
        except Exception as e:                       # network, bad key, unreadable image ...
            raise RuntimeError(f"The extraction service could not read this receipt ({e.__class__.__name__}).")
    else:
        raise RuntimeError("Automatic extraction is not set up. Please enter the details manually.")
    if not data.get("total") and not data.get("merchant"):
        raise RuntimeError("Nothing could be read from this receipt. Please enter the details manually.")
    cat = suggest_category(data.get("merchant"), " ".join(i["description"] or "" for i in data.get("items", [])))
    return data, cat
