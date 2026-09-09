"""Domain models shared by FoodStar services."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MenuItem:
    """A menu item extracted from the uploaded restaurant menu."""

    name: str
    category: str = "Other"


@dataclass(frozen=True, slots=True)
class CustomerInfo:
    """Optional customer details supplied with feedback."""

    name: str | None = None
    email: str | None = None
    mobile: str | None = None