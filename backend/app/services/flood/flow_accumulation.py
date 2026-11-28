"""D8 flow direction and flow accumulation on a Digital Elevation Model (DEM)."""

import numpy as np

# 8-neighbor offsets: (d_row, d_col, distance_factor)
_NEIGHBORS = [
    (-1, 0, 1.0),
    (-1, 1, 1.41421356),
    (0, 1, 1.0),
    (1, 1, 1.41421356),
    (1, 0, 1.0),
    (1, -1, 1.41421356),
    (0, -1, 1.0),
    (-1, -1, 1.41421356),
]


def compute_d8_flow(dem: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Compute D8 flow direction, flow accumulation, and local sink mask on a DEM.

    Each cell drains to the steepest downslope neighbor. Cells with no lower
    neighbor are marked as sinks (where water ponds).

    Args:
        dem: 2D elevation array in meters.

    Returns:
        Tuple of:
            flow_dir: 2D int8 array (0-7 neighbor index, or -1 for sink/pit)
            flow_acc: 2D float64 array (number of upstream cells draining into each cell, >= 1)
            is_sink: 2D bool array (True where cell is a local depression/sink)
    """
    rows, cols = dem.shape
    flow_dir = np.full((rows, cols), -1, dtype=np.int8)
    best_slope = np.zeros((rows, cols), dtype=np.float64)

    for idx, (dr, dc, dist) in enumerate(_NEIGHBORS):
        r_start = max(0, -dr)
        r_end = rows - max(0, dr)
        c_start = max(0, -dc)
        c_end = cols - max(0, dc)

        center = dem[r_start:r_end, c_start:c_end]
        nbr = dem[r_start + dr : r_end + dr, c_start + dc : c_end + dc]
        slope = (center - nbr) / dist

        mask = slope > best_slope[r_start:r_end, c_start:c_end]
        best_slope[r_start:r_end, c_start:c_end][mask] = slope[mask]
        flow_dir[r_start:r_end, c_start:c_end][mask] = idx

    is_sink = flow_dir == -1

    # Topological accumulation: process cells from highest elevation to lowest
    flow_acc = np.ones((rows, cols), dtype=np.float64)
    flat_order = np.argsort(dem, axis=None)[::-1]

    for flat_idx in flat_order:
        r, c = divmod(int(flat_idx), cols)
        d = int(flow_dir[r, c])
        if d >= 0:
            dr, dc, _ = _NEIGHBORS[d]
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols:
                flow_acc[nr, nc] += flow_acc[r, c]

    return flow_dir, flow_acc, is_sink
