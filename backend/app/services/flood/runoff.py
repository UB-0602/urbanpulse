"""SCS Curve Number (SCS-CN) runoff calculation."""

import numpy as np

# Default Curve Numbers by land cover
CN_BUILT_UP = 90.0
CN_GREEN = 70.0
CN_DEFAULT = 85.0


def scs_runoff_depth_mm(precip_mm: float, cn: float = CN_DEFAULT) -> float:
    """
    Compute cumulative direct runoff depth (mm) using the SCS Curve Number method.

    Formula:
        S = (25400 / CN) - 254
        Ia = 0.2 * S
        Q = ((P - Ia)^2) / (P - Ia + S)   if P > Ia else 0

    Args:
        precip_mm: Cumulative precipitation in mm (>= 0).
        cn: Curve Number in (0, 100].

    Returns:
        Cumulative runoff depth in mm.
    """
    if precip_mm <= 0.0:
        return 0.0
    cn_clamped = max(1.0, min(100.0, float(cn)))
    if cn_clamped >= 100.0:
        return float(precip_mm)

    s = (25400.0 / cn_clamped) - 254.0
    ia = 0.2 * s
    if precip_mm <= ia:
        return 0.0
    return float(((precip_mm - ia) ** 2) / (precip_mm - ia + s))


def compute_hourly_runoff_grid(
    rain_mm_per_hr: list[float],
    cn_grid: np.ndarray,
) -> list[np.ndarray]:
    """
    Compute incremental runoff depth (mm) per grid cell for each hour.

    Args:
        rain_mm_per_hr: Hourly rainfall intensities (mm/hr).
        cn_grid: 2D array of Curve Numbers matching the DEM grid.

    Returns:
        List of 2D numpy arrays (one per hour) with runoff depth in mm.
    """
    cn_clamped = np.clip(cn_grid.astype(np.float64), 1.0, 99.9)
    s_grid = (25400.0 / cn_clamped) - 254.0
    ia_grid = 0.2 * s_grid

    hourly_runoff: list[np.ndarray] = []
    cum_precip = 0.0
    prev_cum_q = np.zeros_like(cn_clamped, dtype=np.float64)

    for r in rain_mm_per_hr:
        cum_precip += max(0.0, float(r))
        excess = np.maximum(0.0, cum_precip - ia_grid)
        cum_q = np.where(
            cum_precip > ia_grid,
            (excess ** 2) / (excess + s_grid),
            0.0,
        )
        inc_q = np.maximum(0.0, cum_q - prev_cum_q)
        hourly_runoff.append(inc_q)
        prev_cum_q = cum_q

    return hourly_runoff


def build_default_cn_grid(shape: tuple[int, int]) -> np.ndarray:
    """
    Build a Curve Number grid for the urban district (mostly built-up 90, parks 70, default 85).
    """
    cn = np.full(shape, CN_DEFAULT, dtype=np.float64)
    n_rows, n_cols = shape
    # Urban core (Rajwada / Vijay Nagar): built-up CN=90
    cn[int(n_rows * 0.15) : int(n_rows * 0.85), int(n_cols * 0.15) : int(n_cols * 0.85)] = CN_BUILT_UP
    # Green park pockets (e.g., Nehru Park / Meghdoot Garden): CN=70
    cn[int(n_rows * 0.45) : int(n_rows * 0.55), int(n_cols * 0.42) : int(n_cols * 0.52)] = CN_GREEN
    cn[int(n_rows * 0.72) : int(n_rows * 0.82), int(n_cols * 0.65) : int(n_cols * 0.75)] = CN_GREEN
    return cn
