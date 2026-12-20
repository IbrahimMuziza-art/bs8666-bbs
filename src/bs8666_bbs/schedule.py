"""Bar schedule model: CSV parsing, weights and validation.

CSV format (header row required, column order flexible)::

    mark,diameter,shape_code,quantity,A,B,C,D
    B01,16,00,12,5800,,
    B02,12,11,24,2400,600,,

``diameter`` is in mm, ``quantity`` is the number of bars, and
``A``/``B``/``C``/``D`` are scheduled dimensions in mm (blank when the
shape code does not need them).
"""

from __future__ import annotations

import csv
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from .shapes import cutting_length, normalise_shape_code
from .standards import (
    DEFAULT_MAX_STOCK_LENGTH_MM,
    is_standard_diameter,
    mass_per_metre,
)


@dataclass
class BarItem:
    """One bar mark on a schedule."""

    mark: str
    diameter_mm: float
    shape_code: str
    quantity: int
    dimensions: dict[str, float] = field(default_factory=dict)
    line_number: int | None = None

    def cutting_length_mm(self, *, round_up: bool = True) -> float:
        return cutting_length(
            self.shape_code,
            self.diameter_mm,
            self.dimensions,
            round_up=round_up,
        )

    @property
    def total_length_m(self) -> float:
        return self.cutting_length_mm() * self.quantity / 1000

    @property
    def weight_kg(self) -> float:
        return self.total_length_m * mass_per_metre(self.diameter_mm)


@dataclass
class ValidationIssue:
    line_number: int | None
    mark: str
    severity: str  # "error" or "warning"
    message: str

    def __str__(self) -> str:
        where = f"line {self.line_number}" if self.line_number else "schedule"
        return f"{where} [{self.mark}] {self.severity.upper()}: {self.message}"


class BarSchedule:
    """A list of :class:`BarItem` with totals and validation."""

    def __init__(self, items: list[BarItem] | None = None) -> None:
        self.items: list[BarItem] = items or []

    # -- construction -------------------------------------------------
    @classmethod
    def from_csv(cls, path: str | Path) -> "BarSchedule":
        """Parse a CSV schedule. Raises ValueError on malformed rows."""
        items: list[BarItem] = []
        with open(path, newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            if reader.fieldnames is None:
                raise ValueError("CSV file is empty (no header row)")
            fields = {name.strip().lower(): name for name in reader.fieldnames}
            required = ("mark", "diameter", "shape_code", "quantity")
            missing = [c for c in required if c not in fields]
            if missing:
                raise ValueError(
                    f"CSV is missing required column(s): {', '.join(missing)}"
                )

            def cell(row: dict, column: str) -> str:
                raw = row.get(fields[column]) if column in fields else None
                return (raw or "").strip()

            for line_number, row in enumerate(reader, start=2):
                if not any((v or "").strip() for v in row.values()):
                    continue  # skip blank lines
                mark = cell(row, "mark") or f"line{line_number}"
                try:
                    diameter = float(cell(row, "diameter"))
                    quantity = int(float(cell(row, "quantity")))
                except ValueError:
                    raise ValueError(
                        f"line {line_number} [{mark}]: diameter and "
                        "quantity must be numbers"
                    ) from None
                dimensions: dict[str, float] = {}
                for letter in ("A", "B", "C", "D"):
                    raw = cell(row, letter.lower())
                    if raw:
                        try:
                            dimensions[letter] = float(raw)
                        except ValueError:
                            raise ValueError(
                                f"line {line_number} [{mark}]: dimension "
                                f"{letter} must be a number, got {raw!r}"
                            ) from None
                items.append(
                    BarItem(
                        mark=mark,
                        diameter_mm=diameter,
                        shape_code=cell(row, "shape_code"),
                        quantity=quantity,
                        dimensions=dimensions,
                        line_number=line_number,
                    )
                )
        return cls(items)

    # -- validation ---------------------------------------------------
    def validate(
        self, max_stock_length_mm: float = DEFAULT_MAX_STOCK_LENGTH_MM
    ) -> list[ValidationIssue]:
        """Return line-by-line errors and warnings (empty = clean)."""
        issues: list[ValidationIssue] = []
        for item in self.items:
            def add(severity: str, message: str) -> None:
                issues.append(
                    ValidationIssue(item.line_number, item.mark, severity, message)
                )

            if item.quantity <= 0:
                add("error", f"quantity must be positive, got {item.quantity}")
            if not is_standard_diameter(item.diameter_mm):
                add(
                    "error",
                    f"non-standard bar diameter {item.diameter_mm:g} mm",
                )
            try:
                normalise_shape_code(item.shape_code)
            except ValueError as exc:
                add("error", str(exc))
                continue
            try:
                length = item.cutting_length_mm()
            except ValueError as exc:
                add("error", str(exc))
                continue
            if length > max_stock_length_mm:
                add(
                    "warning",
                    f"cutting length {length:g} mm exceeds max stock "
                    f"length {max_stock_length_mm:g} mm (lap/splice or "
                    "special order required)",
                )
        return issues

    # -- totals -------------------------------------------------------
    def summary_by_diameter(self) -> list[dict]:
        """Steel summary grouped by diameter, sorted ascending."""
        grouped: dict[float, dict] = defaultdict(
            lambda: {"bars": 0, "total_length_m": 0.0, "weight_kg": 0.0}
        )
        for item in self.items:
            row = grouped[item.diameter_mm]
            row["bars"] += item.quantity
            row["total_length_m"] += item.total_length_m
            row["weight_kg"] += item.weight_kg
        return [
            {
                "diameter_mm": diameter,
                "bars": row["bars"],
                "total_length_m": round(row["total_length_m"], 3),
                "weight_kg": round(row["weight_kg"], 3),
                "weight_tonnes": round(row["weight_kg"] / 1000, 6),
            }
            for diameter, row in sorted(grouped.items())
        ]

    @property
    def total_weight_kg(self) -> float:
        return sum(item.weight_kg for item in self.items)

    @property
    def total_weight_tonnes(self) -> float:
        return self.total_weight_kg / 1000
