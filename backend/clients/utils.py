import re

from core.exceptions import DomainError


def normalize_phone(raw):
    """Kenyan numbers: 0712345678, +254712345678, 254712345678, 712345678 -> 254712345678."""
    digits = re.sub(r"\D", "", raw or "")
    if digits.startswith("0") and len(digits) == 10:
        digits = "254" + digits[1:]
    elif len(digits) == 9 and digits[0] in "71":
        digits = "254" + digits
    if not re.fullmatch(r"254[17]\d{8}", digits):
        raise DomainError("Enter a valid Kenyan phone number, e.g. 0712 345 678.")
    return digits
