"""Reassemble sparse Tesseract lines using their positions on the menu."""

from __future__ import annotations

import re
from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass
from itertools import pairwise
from statistics import median
from typing import Any

# Allow a misread currency symbol only in a separate, aligned price cell.
PRICE = re.compile(r"(?:[$€£₹?#]\s*)?\d{1,5}(?:[.,]\d{1,2})?")


@dataclass(frozen=True, slots=True)
class Line:
    text: str
    left: int
    top: int
    right: int
    height: int

    @property
    def middle(self) -> float:
        return self.top + self.height / 2


def read_lines(data: dict[str, list[Any]]) -> list[Line]:
    groups = defaultdict(list)
    for i, word in enumerate(data["text"]):
        if word.strip():
            key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
            groups[key].append(i)
    lines = []
    for indices in groups.values():
        words = [data["text"][i].strip() for i in indices]
        text = " ".join(words).strip(" |")
        confidence = sum(
            float(data["conf"][i]) * len(w) for i, w in zip(indices, words)
        )
        if not any(c.isalnum() for c in text):
            continue
        minimum = 75 if len(text) <= 2 else 55
        if confidence < minimum * sum(map(len, words)) and not PRICE.fullmatch(text):
            continue
        left = min(data["left"][i] for i in indices)
        top = min(data["top"][i] for i in indices)
        right = max(data["left"][i] + data["width"][i] for i in indices)
        bottom = max(data["top"][i] + data["height"][i] for i in indices)
        lines.append(Line(text, left, top, right, bottom - top))
    return lines


def _aligned_columns(lines: list[Line]) -> list[list[Line]]:
    columns: list[list[Line]] = []
    for line in sorted(lines, key=lambda line: line.left):
        if not columns or line.left - columns[-1][0].left > 2 * line.height:
            columns.append([])
        columns[-1].append(line)
    return columns


def _unpriced_layout(lines: list[Line]) -> str:
    # Only reorder when all lines fit distinct, side-by-side text columns.
    columns = _aligned_columns(lines)
    if len(columns) >= 2 and all(len(column) >= 2 for column in columns):
        separated = all(
            max(line.right for line in first) < min(line.left for line in second)
            for first, second in pairwise(columns)
        )
        overlap = max(min(line.top for line in col) for col in columns) <= min(
            max(line.top for line in col) for col in columns
        )
        if separated and overlap:
            return "\n\n".join(
                "\n".join(line.text for line in sorted(col, key=lambda line: line.top))
                for col in columns
            )
    return "\n".join(line.text for line in lines)


def menu_layout(lines: list[Line]) -> str:
    """Use repeated aligned name/price rows as evidence of menu columns."""
    text_lines = [line for line in lines if not PRICE.fullmatch(line.text)]
    pairs = {}
    # Search a small vertical window per price, even on dense menus.
    ordered = sorted(text_lines, key=lambda line: line.middle)
    centers = [line.middle for line in ordered]
    for price in lines:
        if not PRICE.fullmatch(price.text):
            continue
        lo = bisect_left(centers, price.middle - price.height)
        hi = bisect_right(centers, price.middle + price.height)
        names = [
            line
            for line in ordered[lo:hi]
            if line.right <= price.left
            and abs(line.middle - price.middle) <= 0.65 * max(line.height, price.height)
        ]
        if names:
            name = max(names, key=lambda line: line.right)
            pairs.setdefault(name, price)

    columns = _aligned_columns(list(pairs))
    anchors = [line for column in columns if len(column) >= 3 for line in column]
    if not anchors:
        if not pairs:
            return _unpriced_layout(lines)
        return "\n".join(line.text for line in lines)

    # Include short and unpriced neighboring columns in the same menu body.
    body_height = median(line.height for line in anchors)
    top = min(line.top for line in anchors) - 9 * body_height
    bottom = max(line.top for line in anchors) + 4 * body_height
    body = [line for line in text_lines if top <= line.top <= bottom]
    sections = []
    for column in _aligned_columns(body):
        names = [line for line in column if line in pairs]
        if not names:
            if len(column) >= 3:
                sections.append(
                    "\n".join(
                        line.text for line in sorted(column, key=lambda line: line.top)
                    )
                )
            continue
        height = median(line.height for line in names)
        first = min(line.top for line in names)
        last = max(line.top for line in names)
        aligned = sorted(
            (
                line
                for line in column
                if first - 9 * height <= line.top <= last + 4 * height
            ),
            key=lambda line: line.top,
        )
        entries: list[tuple[str, str]] = []
        previous = None
        for line in aligned:
            if line in pairs:
                entries.append((line.text, pairs[line].text.lstrip("#")))
            elif line.height > 1.35 * height or line.text.endswith(":"):
                entries.append((line.text.rstrip(":") + ":", ""))
            elif (
                entries
                and previous
                and entries[-1][1]
                and line.top - previous.top <= 2.1 * height
            ):
                name, price = entries[-1]
                entries[-1] = (name + " " + line.text, price)
            else:
                entries.append((line.text, ""))
            previous = line
        sections.append(
            "\n".join(
                (f"{name} | {price}" if price else name) for name, price in entries
            )
        )
    return "\n\n".join(sections) or "\n".join(line.text for line in lines)
