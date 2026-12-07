import re

from django.core.exceptions import ValidationError as DjangoValidationError

MOBILE_REGEX = re.compile(r'^\+?[1-9]\d{9,14}$')


def normalize_mobile_number(value: str) -> str:
    """Strip common separators from a mobile number string."""
    cleaned = re.sub(r'[\s().-]+', '', (value or '').strip())
    if cleaned.startswith('00') and len(cleaned) > 12:
        cleaned = '+' + cleaned[2:]
    elif len(cleaned) == 11 and cleaned.startswith('0') and cleaned[1] != '0':
        cleaned = cleaned[1:]
    return cleaned


def validate_mobile_number(value: str) -> str:
    """Validate and return a normalized mobile number (10-15 digits, optional leading +)."""
    normalized = normalize_mobile_number(value)
    if not normalized:
        raise DjangoValidationError('Mobile number is required.')

    digits = normalized[1:] if normalized.startswith('+') else normalized
    if not MOBILE_REGEX.match(normalized) or len(normalized) > 15 or len(set(digits)) == 1:
        raise DjangoValidationError(
            'Please enter a valid 10 to 15 digit mobile number (e.g., 9876543210 or +919876543210).'
        )
    return normalized
