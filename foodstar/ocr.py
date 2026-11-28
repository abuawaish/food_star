"""Menu OCR and text-to-menu parsing utilities."""

from __future__ import annotations

import os
import re
import shutil
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from PIL import Image, ImageOps, ImageStat

from foodstar.images import OCRProcessingError, read_menu_image
from foodstar.layout import menu_layout, read_lines
from foodstar.models import MenuItem


class OCRUnavailableError(RuntimeError):
    """Raised when the configured OCR engine cannot be used."""


@dataclass(frozen=True, slots=True)
class MenuExtraction:
    """The raw OCR text and structured menu items derived from it."""

    raw_text: str
    items: tuple[MenuItem, ...]
    menu_text: str
    needs_review: bool = False


CATEGORY_ALIASES: Final[dict[str, str]] = {
    "appetizer": "Starters",
    "appetizers": "Starters",
    "starter": "Starters",
    "starters": "Starters",
    "small plates": "Starters",
    "soup": "Soups",
    "soups": "Soups",
    "salad": "Salads",
    "salads": "Salads",
    "main": "Main Course",
    "mains": "Main Course",
    "main course": "Main Course",
    "main courses": "Main Course",
    "entree": "Main Course",
    "entrees": "Main Course",
    "entrée": "Main Course",
    "entrées": "Main Course",
    "rice": "Rice & Biryani",
    "biryani": "Rice & Biryani",
    "rice & biryani": "Rice & Biryani",
    "bread": "Breads",
    "breads": "Breads",
    "dessert": "Desserts",
    "desserts": "Desserts",
    "sweet": "Desserts",
    "sweets": "Desserts",
    "drink": "Beverages",
    "drinks": "Beverages",
    "beverage": "Beverages",
    "beverages": "Beverages",
    "mocktail": "Beverages",
    "mocktails": "Beverages",
    "special": "Chef's Specials",
    "specials": "Chef's Specials",
    "chef's special": "Chef's Specials",
    "chef's specials": "Chef's Specials",
}

IGNORED_LINES: Final[set[str]] = {
    "menu",
    "food menu",
    "restaurant menu",
    "our menu",
    "thank you",
    "taxes extra",
    "taxes applicable",
}

BULLET_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"^[\s\u2022\u2023\u25E6\u2043\u2219\u25AA\u25CF*\-–—]+"
)
NUMBERING_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"^\s*(?:\d{1,3}|[A-Za-z])[.)]\s+"
)
PRICE_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"(?:"
    r"\s*[.·]{2,}\s*(?:[$€£₹?]\s*)?\d{1,5}(?:[.,]\d{1,2})?"
    r"|\s+[$€£₹?]\s*\d{1,5}(?:[.,]\d{1,2})?"
    r"|\s+\d{1,5}[.,]\d{1,2}"
    r"|\s+\d{3,5}"
    r")\s*$"
)
ONLY_PRICE_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"^(?:[$€£₹?]\s*)?\d{1,5}(?:[.,]\d{1,2})?$"
)
CONTACT_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"(?:https?://|www\.|@|\b(?:tel|phone|mobile|address)\b)", re.IGNORECASE
)
LANGUAGE_PATTERN: Final[re.Pattern[str]] = re.compile(r"^[A-Za-z0-9_+.-]+$")


def extract_menu(image_bytes: bytes, turns: int = 0) -> MenuExtraction:
    """Run local Tesseract OCR over an image and parse the resulting menu text."""

    source = read_menu_image(image_bytes, turns)
    image = _prepare_image(source)
    enlarged = image.width > source.width
    del source

    try:
        import pytesseract
    except ImportError as exc:
        raise OCRUnavailableError(
            "The pytesseract package is not installed. Install the project dependencies "
            "or enter the menu text manually."
        ) from exc

    configured_command = os.getenv("FOODSTAR_TESSERACT_CMD")
    tesseract_command = shutil.which(
        str(Path(configured_command).expanduser())
        if configured_command
        else "tesseract"
    )
    if not tesseract_command:
        raise OCRUnavailableError(
            "Tesseract OCR was not found. Install Tesseract and add it to PATH, set "
            "FOODSTAR_TESSERACT_CMD to its executable, or enter the menu text manually."
        )
    language = os.getenv("FOODSTAR_OCR_LANGUAGE", "eng").strip()
    if not language or not LANGUAGE_PATTERN.fullmatch(language):
        raise OCRUnavailableError("FOODSTAR_OCR_LANGUAGE contains invalid characters.")

    pytesseract.pytesseract.tesseract_cmd = str(tesseract_command)

    def recognize(source: Image.Image, mode: int):
        data = pytesseract.image_to_data(
            source,
            lang=language,
            config=f"--oem 3 --psm {mode}",
            output_type=pytesseract.Output.DICT,
            timeout=18,
        )
        confidences = [
            float(score)
            for word, score in zip(data["text"], data["conf"])
            if word.strip()
        ]
        mean_confidence = sum(confidences) / len(confidences) if confidences else 0
        return read_lines(data), mean_confidence

    try:
        background = ImageStat.Stat(image).median[0]
        if background < 110:
            # Isolate light lettering from a dark patterned background.
            ceiling = 255 - background
            if enlarged:
                # Keep antialiasing around small letters during enlargement.
                low = background + 0.30 * ceiling
                high = background + 0.77 * ceiling
                sparse = image.point(
                    lambda value: max(0, min(255, 255 * (high - value) / (high - low)))
                )
            else:
                threshold = background + 0.55 * ceiling
                sparse = image.point(lambda value: 0 if value > threshold else 255)
        else:
            sparse = image
        lines, confidence = recognize(sparse, 11)
        if len(lines) < 3:
            alternate, alternate_confidence = recognize(image, 6)
            if sum(len(line.text) for line in alternate) > sum(
                len(line.text) for line in lines
            ):
                lines, confidence = alternate, alternate_confidence
    except pytesseract.TesseractNotFoundError as exc:
        raise OCRUnavailableError(
            "Tesseract OCR could not be started. Check FOODSTAR_TESSERACT_CMD or PATH."
        ) from exc
    except pytesseract.TesseractError as exc:
        raise OCRProcessingError(
            "Tesseract could not read this image. Try a clearer image or enter the menu manually."
        ) from exc
    except (RuntimeError, OSError) as exc:
        raise OCRProcessingError(
            "OCR could not finish. Crop to the menu, try a smaller image, or enter dishes manually."
        ) from exc

    raw_text = "\n".join(line.text for line in lines)
    if not any(char.isalpha() for char in raw_text):
        raise OCRProcessingError(
            "No text was detected. Try a sharper, well-lit image or enter the menu manually."
        )

    menu_text = menu_layout(lines)
    return MenuExtraction(
        raw_text=raw_text,
        items=parse_menu_text(menu_text),
        menu_text=menu_text,
        needs_review=confidence < 70,
    )


def parse_menu_text(text: str) -> tuple[MenuItem, ...]:
    """Convert OCR or manually entered menu text into unique, categorized items."""

    items: list[MenuItem] = []
    seen: set[tuple[str, str]] = set()
    current_category = "Other"

    for raw_line in text.splitlines():
        line = _normalize_line(raw_line)
        if not line:
            continue

        category = _category_from_heading(line)
        if category:
            current_category = category
            continue

        item_name = _clean_item_name(line)
        if not _is_likely_item(item_name):
            continue

        key = (item_name.casefold(), current_category.casefold())
        if key in seen:
            continue
        seen.add(key)
        items.append(MenuItem(name=item_name, category=current_category))

    return tuple(items)


def _prepare_image(image: Image.Image) -> Image.Image:
    image = ImageOps.autocontrast(image.convert("L"))
    scale = min(3.0, 2048 / max(image.size))
    if scale > 1:
        image = image.resize(
            (round(image.width * scale), round(image.height * scale)),
            Image.Resampling.LANCZOS,
        )
    return image


def _normalize_line(line: str) -> str:
    line = unicodedata.normalize("NFKC", line)
    line = BULLET_PATTERN.sub("", line.strip())
    line = NUMBERING_PATTERN.sub("", line)
    return re.sub(r"\s+", " ", line).strip(" |\t")


def _category_from_heading(line: str) -> str | None:
    heading = line.strip().rstrip(":").strip()
    normalized = re.sub(r"\s+", " ", heading.casefold())
    if normalized in CATEGORY_ALIASES:
        return CATEGORY_ALIASES[normalized]

    words = heading.split()
    limit = 8 if line.endswith(":") else 4
    is_short = 1 <= len(words) <= limit and len(heading) <= 60
    has_letters = any(character.isalpha() for character in heading)
    if (
        is_short
        and has_letters
        and not any(character.isdigit() for character in heading)
        and (line.rstrip().endswith(":") or heading.isupper())
        and normalized not in IGNORED_LINES
    ):
        return heading.title()
    return None


def _clean_item_name(line: str) -> str:
    line = PRICE_PATTERN.sub("", line).strip()
    line = re.sub(r"\s*[|/]\s*(?:[$€£₹?]?\s*\d.*)$", "", line).strip()
    line = line.rstrip(".-–—:;· |")
    return re.sub(r"\s+", " ", line)


def _is_likely_item(line: str) -> bool:
    if not line or len(line) < 2 or len(line) > 80:
        return False
    normalized = line.casefold().strip()
    if normalized in IGNORED_LINES or ONLY_PRICE_PATTERN.fullmatch(line):
        return False
    if CONTACT_PATTERN.search(line) or not any(
        character.isalpha() for character in line
    ):
        return False
    if len(line.split()) > 10:
        return False
    return not (line.endswith((".", "!", "?")) and len(line.split()) > 5)
