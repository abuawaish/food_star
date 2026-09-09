"""Validation rules for FoodStar feedback submissions."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from foodstar.models import CustomerInfo, MenuItem


class FeedbackValidationError(ValueError):
    """Raised when a feedback submission does not satisfy business rules."""


EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MOBILE_PATTERN = re.compile(r"^[+()\-\.\s\d]+$")


def validate_feedback(
    selected_items: Sequence[MenuItem],
    ratings: Mapping[MenuItem, int],
    comment: str,
    customer: CustomerInfo,
) -> tuple[str, CustomerInfo]:
    """Validate and normalize data before it reaches the persistence layer."""

    if not selected_items:
        raise FeedbackValidationError("Select at least one item you consumed.")

    selected_set = set(selected_items)
    if set(ratings) != selected_set:
        raise FeedbackValidationError("Every selected item must have one rating.")
    if any(type(rating) is not int or not 1 <= rating <= 10 for rating in ratings.values()):
        raise FeedbackValidationError("Ratings must be whole numbers from 1 to 10.")

    normalized_comment = comment.strip()
    if len(normalized_comment) > 1000:
        raise FeedbackValidationError("Comments cannot exceed 1000 characters.")
    if "\x00" in normalized_comment:
        raise FeedbackValidationError("Comments contain an unsupported character.")

    name = _normalize_optional(customer.name, "Name", 100)
    email = _normalize_optional(customer.email, "Email", 254)
    mobile = _normalize_optional(customer.mobile, "Mobile number", 30)

    if email and not EMAIL_PATTERN.fullmatch(email):
        raise FeedbackValidationError("Enter a valid email address or leave it blank.")
    if mobile:
        if not MOBILE_PATTERN.fullmatch(mobile):
            raise FeedbackValidationError(
                "Mobile number may contain only digits, spaces, +, -, parentheses, and periods."
            )
        digit_count = sum(character.isdigit() for character in mobile)
        if not 7 <= digit_count <= 15:
            raise FeedbackValidationError(
                "Mobile number must contain between 7 and 15 digits."
            )

    return normalized_comment, CustomerInfo(name=name, email=email, mobile=mobile)


def rating_label(rating: int) -> str:
    """Return the design-note label for a 1-to-10 rating."""

    if rating <= 3:
        return "Poor"
    if rating <= 6:
        return "Average"
    if rating <= 8:
        return "Good"
    return "Excellent"


def _normalize_optional(value: str | None, label: str, maximum: int) -> str | None:
    normalized = (value or "").strip()
    if not normalized:
        return None
    if len(normalized) > maximum:
        raise FeedbackValidationError(f"{label} cannot exceed {maximum} characters.")
    if any(not character.isprintable() for character in normalized):
        raise FeedbackValidationError(f"{label} contains an unsupported character.")
    return normalized