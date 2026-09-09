"""MongoDB Atlas persistence for FoodStar feedback."""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol

from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.collection import Collection
from pymongo.errors import PyMongoError
from pymongo.server_api import ServerApi

from foodstar.models import CustomerInfo, MenuItem


MONGODB_URI_ENV = "FOODSTAR_MONGODB_URI"
MONGODB_DATABASE_ENV = "FOODSTAR_MONGODB_DATABASE"
MONGODB_COLLECTION_ENV = "FOODSTAR_MONGODB_COLLECTION"
DEFAULT_DATABASE_NAME = "foodstar"
DEFAULT_COLLECTION_NAME = "feedback"


class PersistenceError(RuntimeError):
    """Raised when feedback storage cannot be initialized or used."""


class PersistenceConfigurationError(PersistenceError):
    """Raised when the MongoDB configuration is missing or invalid."""


@dataclass(frozen=True, slots=True)
class MongoSettings:
    """Connection settings for the FoodStar MongoDB collection."""

    uri: str
    database: str = DEFAULT_DATABASE_NAME
    collection: str = DEFAULT_COLLECTION_NAME

    @classmethod
    def from_environment(
        cls,
        environ: Mapping[str, str] | None = None,
    ) -> MongoSettings:
        """Load settings from environment variables or root-level Streamlit secrets."""

        values = os.environ if environ is None else environ
        uri = values.get(MONGODB_URI_ENV, "").strip()
        database = values.get(MONGODB_DATABASE_ENV, DEFAULT_DATABASE_NAME).strip()
        collection = values.get(MONGODB_COLLECTION_ENV, DEFAULT_COLLECTION_NAME).strip()

        if not uri:
            raise PersistenceConfigurationError(
                f"{MONGODB_URI_ENV} is not configured. Add it to Streamlit secrets "
                "or the process environment."
            )
        if not uri.startswith(("mongodb://", "mongodb+srv://")):
            raise PersistenceConfigurationError(
                f"{MONGODB_URI_ENV} must use a mongodb:// or mongodb+srv:// URI."
            )
        if not database or len(database) > 63:
            raise PersistenceConfigurationError(
                f"{MONGODB_DATABASE_ENV} must contain between 1 and 63 characters."
            )
        if any(character in database for character in '/\\."$*<>:|?\x00'):
            raise PersistenceConfigurationError(
                f"{MONGODB_DATABASE_ENV} contains an unsupported character."
            )
        if not collection or "\x00" in collection or collection.startswith("system."):
            raise PersistenceConfigurationError(
                f"{MONGODB_COLLECTION_ENV} is not a valid application collection name."
            )

        return cls(uri=uri, database=database, collection=collection)


class FeedbackStore(Protocol):
    """Storage boundary used by the Streamlit application."""

    def save_feedback(
        self,
        selected_items: Sequence[MenuItem],
        ratings: Mapping[MenuItem, int],
        comment: str,
        customer: CustomerInfo,
    ) -> str:
        """Persist one complete feedback submission and return its identifier."""


class MongoFeedbackStore:
    """Persist each feedback submission as one atomic MongoDB document."""

    def __init__(self, collection: Collection[dict[str, Any]]) -> None:
        self._collection = collection

    def save_feedback(
        self,
        selected_items: Sequence[MenuItem],
        ratings: Mapping[MenuItem, int],
        comment: str,
        customer: CustomerInfo,
    ) -> str:
        document = build_feedback_document(
            selected_items,
            ratings,
            comment,
            customer,
        )
        try:
            result = self._collection.insert_one(document)
        except PyMongoError as exc:
            raise PersistenceError(
                "MongoDB Atlas could not save the feedback submission."
            ) from exc
        return str(result.inserted_id)


def initialize_database(settings: MongoSettings | None = None) -> MongoFeedbackStore:
    """Connect to Atlas, verify access, ensure indexes, and return a feedback store."""

    resolved_settings = settings or MongoSettings.from_environment()
    client: MongoClient[dict[str, Any]] | None = None
    try:
        client = MongoClient(
            resolved_settings.uri,
            appname="FoodStar",
            connectTimeoutMS=5_000,
            serverSelectionTimeoutMS=5_000,
            server_api=ServerApi("1"),
            tz_aware=True,
        )
        client.admin.command("ping")
        collection: Collection[dict[str, Any]] = client[resolved_settings.database][
            resolved_settings.collection
        ]
        collection.create_index(
            [("submitted_at", DESCENDING)],
            name="submitted_at_desc",
        )
        collection.create_index(
            [("ratings.item_key", ASCENDING), ("submitted_at", DESCENDING)],
            name="ratings_item_key_submitted_at",
        )
    except PyMongoError as exc:
        if client is not None:
            client.close()
        raise PersistenceError(
            "MongoDB Atlas is unavailable. Check the connection URI, database user, "
            "and Atlas network access list."
        ) from exc

    return MongoFeedbackStore(collection)


def build_feedback_document(
    selected_items: Sequence[MenuItem],
    ratings: Mapping[MenuItem, int],
    comment: str,
    customer: CustomerInfo,
    *,
    submitted_at: datetime | None = None,
) -> dict[str, Any]:
    """Build and defensively validate the MongoDB document without network access."""

    unique_items = set(selected_items)
    if (
        not selected_items
        or len(unique_items) != len(selected_items)
        or unique_items != set(ratings)
    ):
        raise ValueError("A rating is required for every unique selected menu item.")
    if any(type(value) is not int or not 1 <= value <= 10 for value in ratings.values()):
        raise ValueError("Ratings must be whole numbers from 1 to 10.")

    timestamp = submitted_at or datetime.now(UTC)
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError("The feedback timestamp must include timezone information.")
    timestamp = timestamp.astimezone(UTC).replace(microsecond=0)

    return {
        "schema_version": 1,
        "submitted_at": timestamp,
        "comment": comment or None,
        "customer": {
            "name": customer.name,
            "email": customer.email,
            "mobile": customer.mobile,
        },
        "ratings": [
            {
                "item_key": _item_key(item),
                "item_name": item.name,
                "category": item.category,
                "rating": ratings[item],
            }
            for item in selected_items
        ],
    }


def _item_key(item: MenuItem) -> str:
    """Return a stable case-insensitive key for dish-level reporting."""

    return f"{item.category.casefold()}\u241f{item.name.casefold()}"