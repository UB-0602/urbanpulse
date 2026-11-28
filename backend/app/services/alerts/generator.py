"""Alert generator and flood-aware safer route computation."""

import logging
from typing import Optional

import networkx as nx

from app.services.alerts.templates_hi import (
    format_english_flood_alert,
    format_hindi_flood_alert,
)
from app.services.traffic.graph import load_road_graph

logger = logging.getLogger(__name__)


def compute_safer_route(
    blocked_segment_ids: Optional[set[str]] = None,
    graph: Optional[nx.DiGraph] = None,
) -> str:
    """Compute a flood-aware safer route description on the road graph."""
    G = graph or load_road_graph()
    blocked = blocked_segment_ids or set()

    g_safe = G.copy()
    to_remove = [
        (u, v)
        for u, v, d in g_safe.edges(data=True)
        if d.get("segment_id") in blocked or d.get("is_underpass")
    ]
    for u, v in to_remove:
        g_safe.remove_edge(u, v)

    nodes = list(g_safe.nodes())
    if len(nodes) >= 2:
        try:
            path = nx.shortest_path(g_safe, nodes[0], nodes[-1], weight="travel_time_min")
            names = []
            for u, v in zip(path[:-1], path[1:]):
                n = g_safe[u][v].get("name")
                if n and n not in names:
                    names.append(n)
            if names:
                return " → ".join(names[:3])
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            pass

    return "AB Road Bypass → Ring Road"


def generate_citizen_alerts(
    ward: str = "Vijay Nagar",
    language: str = "hi",
    rain_mm_per_hr: float = 60.0,
    blocked_segment_ids: Optional[list[str]] = None,
) -> dict:
    """Generate Hindi/English citizen alerts and a flood-aware safer route."""
    blocked = set(blocked_segment_ids or [])
    safer_route = compute_safer_route(blocked)
    depth_cm = round(min(75.0, max(12.0, rain_mm_per_hr * 0.75)), 1)
    severity = "Critical" if depth_cm > 30 else ("High" if depth_cm >= 20 else "Medium")

    if language == "en":
        primary_msg = format_english_flood_alert(ward, depth_cm, severity, safer_route)
    else:
        primary_msg = format_hindi_flood_alert(ward, depth_cm, severity, safer_route)

    return {
        "ward": ward,
        "language": language,
        "severity": severity,
        "depth_cm": depth_cm,
        "safer_route": safer_route,
        "message": primary_msg,
        "message_hi": format_hindi_flood_alert(ward, depth_cm, severity, safer_route),
        "message_en": format_english_flood_alert(ward, depth_cm, severity, safer_route),
    }
