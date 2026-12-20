"""Reference data from BS 4449 (bar sizes/mass) and BS 8666 (bending).

Mass per metre values are the standard nominal values for ribbed
reinforcing bar. The minimum mandrel (former) radius ``r`` follows the
BS 8666 convention used for cutting-length deductions.
"""

from __future__ import annotations

# Nominal mass per metre (kg/m) by bar diameter (mm), BS 4449 sizes.
BAR_MASS_KG_PER_M: dict[int, float] = {
    8: 0.395,
    10: 0.617,
    12: 0.888,
    16: 1.579,
    20: 2.466,
    25: 3.854,
    32: 6.313,
    40: 9.865,
}

STANDARD_DIAMETERS: tuple[int, ...] = tuple(BAR_MASS_KG_PER_M)

DEFAULT_MAX_STOCK_LENGTH_MM = 12000


def is_standard_diameter(diameter_mm: float) -> bool:
    """Return True if ``diameter_mm`` is a standard BS 4449 bar size."""
    return diameter_mm in BAR_MASS_KG_PER_M


def mass_per_metre(diameter_mm: float) -> float:
    """Nominal mass per metre (kg/m) for a standard bar diameter."""
    try:
        return BAR_MASS_KG_PER_M[diameter_mm]  # type: ignore[index]
    except KeyError:
        raise ValueError(
            f"Non-standard bar diameter: {diameter_mm} mm "
            f"(standard sizes: {', '.join(str(d) for d in STANDARD_DIAMETERS)})"
        ) from None


def mandrel_radius(diameter_mm: float) -> float:
    """Minimum mandrel radius ``r`` (mm) for a bar of diameter ``d``.

    BS 8666: ``r = 2*d`` for ``d <= 16`` mm, ``r = 3.5*d`` for
    ``d >= 20`` mm.
    """
    if diameter_mm <= 0:
        raise ValueError(f"Bar diameter must be positive, got {diameter_mm}")
    if diameter_mm <= 16:
        return 2 * diameter_mm
    return 3.5 * diameter_mm
