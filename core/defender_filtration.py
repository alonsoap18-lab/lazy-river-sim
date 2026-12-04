"""Published Defender standard-height capacities; filtration only, not river propulsion."""

from __future__ import annotations

from dataclasses import dataclass
from math import ceil, isfinite


DATASHEET_URL = "https://www.evoqua.com/siteassets/documents/products/filtration/aq-defender-ds.pdf"
MANUAL_URL = "https://amp.xylem.com/asset/c4ff4242-be55-4c3d-b830-31d040547c18/Defender-O-M-Manual-2025.pdf"


@dataclass(frozen=True)
class DefenderModel:
    name: str
    area_m2: float
    minimum_m3_h: float
    maximum_m3_h: float


# Manufacturer's 2023 standard-height sheet, recommended operating range.
# Do not substitute the higher NSF listing limit for the recommended maximum.
STANDARD_MODELS = (
    DefenderModel("SP-27-48-487", 35.6, 43.4, 121.8),
    DefenderModel("SP-33-48-732", 53.1, 64.8, 181.6),
    DefenderModel("SP-41-48-1038", 75.4, 92.0, 258.0),
    DefenderModel("SP-49-48-1548", 112.5, 137.3, 384.8),
    DefenderModel("SP-55-48-2076", 151.0, 184.2, 516.4),
)


@dataclass(frozen=True)
class DefenderScreen:
    required_active: int
    installed_with_one_spare: int
    per_active_m3_h: float
    within_recommended_range: bool
    one_out_capacity_m3_h: float


def screen_defender(required_m3_h: float, model: DefenderModel,
                    installed: int | None = None) -> DefenderScreen:
    """Screen capacity by published flow; pump TDH and distribution remain separate."""
    if not isfinite(required_m3_h) or required_m3_h <= 0:
        raise ValueError("El caudal de filtración debe ser positivo.")
    active = ceil(required_m3_h / model.maximum_m3_h)
    if installed is None:
        installed = active + 1
    if installed < 0:
        raise ValueError("La cantidad de filtros no puede ser negativa.")
    per_active = required_m3_h / active
    return DefenderScreen(
        active, active + 1, per_active,
        model.minimum_m3_h <= per_active <= model.maximum_m3_h,
        max(installed - 1, 0) * model.maximum_m3_h,
    )
