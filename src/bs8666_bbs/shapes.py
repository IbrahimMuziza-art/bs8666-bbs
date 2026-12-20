"""BS 8666 shape codes and cutting-length formulas.

Dimensions A, B, C are the scheduled (out-to-out) dimensions in mm,
``d`` is the bar diameter in mm and ``r`` is the minimum mandrel
radius (see :mod:`bs8666_bbs.standards`).

Supported shape codes and cutting-length formulas:

=====  ================================  ==========================
Code   Shape                             Cutting length
=====  ================================  ==========================
00     Straight bar                      ``A``
11     90-degree L-bar                   ``A + B - 0.5*r - d``
21     U-bar                             ``A + B + C - r - 2*d``
51     Closed rectangular link/stirrup   ``2*(A + B) + 12*d``
63     Closed link, 135-degree hooks     ``2*(A + B) + 14*d``
12     90-degree L-bar with hook         ``A + B - 0.5*r + 9*d``
26     Z-bar / offset bar                ``A + B + C - r - 2*d``
31     Double-bend / cranked bar         ``A + B + C + D - 1.5*r - 3*d``
75     Circular link / ring              ``pi*(A - d) + 12*d``
=====  ================================  ==========================

Shape 12 adds a simplified 10*d hook allowance to the shape 11
bend deduction (net ``-0.5*r - d + 10*d = -0.5*r + 9*d``).
Shape 26 has two bends, hence the ``r + 2*d`` deduction.
Shape 31 has three bends; the formula assumes three 90-degree
bends with scheduled dimensions A-D (assumption documented here).
Shape 75: A is the outside diameter of the ring; ``pi*(A - d)``
is the centreline circumference and ``12*d`` is a simplified
hook/lap allowance closing the ring.

For shape 51 the ``12*d`` term is the standard hook/bob allowance for
the two 90-degree hooks closing the link. For shape 63 the ``14*d``
term is the corresponding allowance for the two 135-degree hooks.
These allowances are the BS 8666 scheduled-length convention for
closed links, where A and B are the out-to-out link dimensions.

Cutting lengths are rounded up to the nearest 25 mm by default,
following BS 8666 scheduling convention.
"""

from __future__ import annotations

import math
from collections.abc import Mapping

from .standards import mandrel_radius

# Required dimension letters per shape code.
SHAPE_DIMENSIONS: dict[str, tuple[str, ...]] = {
    "00": ("A",),
    "11": ("A", "B"),
    "21": ("A", "B", "C"),
    "51": ("A", "B"),
    "63": ("A", "B"),
    "12": ("A", "B"),
    "26": ("A", "B", "C"),
    "31": ("A", "B", "C", "D"),
    "75": ("A",),
}

SHAPE_NAMES: dict[str, str] = {
    "00": "Straight bar",
    "11": "90-degree L-bar",
    "21": "U-bar",
    "51": "Closed rectangular link/stirrup",
    "63": "Closed link with 135-degree hooks",
    "12": "90-degree L-bar with hook",
    "26": "Z-bar / offset bar",
    "31": "Double-bend / cranked bar",
    "75": "Circular link / ring",
}

SUPPORTED_SHAPE_CODES: tuple[str, ...] = tuple(SHAPE_DIMENSIONS)


def normalise_shape_code(shape_code: str | int) -> str:
    """Normalise a shape code to its two-character string form."""
    code = str(shape_code).strip().zfill(2)
    if code not in SHAPE_DIMENSIONS:
        raise ValueError(
            f"Invalid shape code: {shape_code!r} "
            f"(supported: {', '.join(SUPPORTED_SHAPE_CODES)})"
        )
    return code


def _validate_dimensions(
    code: str, dimensions: Mapping[str, float]
) -> dict[str, float]:
    dims: dict[str, float] = {}
    for letter in SHAPE_DIMENSIONS[code]:
        value = dimensions.get(letter)
        if value is None:
            raise ValueError(f"Shape {code} requires dimension {letter}")
        value = float(value)
        if value <= 0:
            raise ValueError(
                f"Dimension {letter} must be positive, got {value}"
            )
        dims[letter] = value
    return dims


def round_up_25(length_mm: float) -> float:
    """Round a length up to the nearest 25 mm."""
    return math.ceil(length_mm / 25) * 25


def cutting_length(
    shape_code: str | int,
    diameter_mm: float,
    dimensions: Mapping[str, float],
    *,
    round_up: bool = True,
) -> float:
    """Cutting length (mm) for one bar.

    ``dimensions`` maps dimension letters (``"A"``, ``"B"``, ``"C"``)
    to scheduled dimensions in mm. With ``round_up=True`` (default)
    the result is rounded up to the nearest 25 mm.
    """
    code = normalise_shape_code(shape_code)
    d = float(diameter_mm)
    if d <= 0:
        raise ValueError(f"Bar diameter must be positive, got {diameter_mm}")
    dims = _validate_dimensions(code, dimensions)
    r = mandrel_radius(d)
    a = dims["A"]
    b = dims.get("B", 0.0)
    c = dims.get("C", 0.0)
    dd = dims.get("D", 0.0)

    if code == "00":
        length = a
    elif code == "11":
        length = a + b - 0.5 * r - d
    elif code == "21":
        length = a + b + c - r - 2 * d
    elif code == "51":
        length = 2 * (a + b) + 12 * d
    elif code == "63":
        length = 2 * (a + b) + 14 * d
    elif code == "12":
        length = a + b - 0.5 * r + 9 * d
    elif code == "26":
        length = a + b + c - r - 2 * d
    elif code == "31":
        length = a + b + c + dd - 1.5 * r - 3 * d
    elif code == "75":
        if a <= d:
            raise ValueError("Shape 75 outside diameter A must exceed bar diameter d")
        length = math.pi * (a - d) + 12 * d
    else:  # pragma: no cover - normalise_shape_code guards this
        raise ValueError(f"Invalid shape code: {shape_code!r}")

    if length <= 0:
        raise ValueError(
            f"Computed cutting length is not positive ({length} mm); "
            "check dimensions against bar diameter"
        )
    return round_up_25(length) if round_up else length
