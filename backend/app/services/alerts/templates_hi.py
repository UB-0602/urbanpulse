"""Plain-language Hindi alert templates (< 280 chars) with emoji severity prefixes."""

SEVERITY_EMOJI: dict[str, str] = {
    "Low": "🟢",
    "Medium": "🟡",
    "High": "🟠",
    "Critical": "🔴",
}


def format_hindi_flood_alert(
    area: str,
    depth_cm: float,
    severity: str,
    safer_route: str,
) -> str:
    """Format a plain-language Hindi flood + safer-route alert under 280 characters."""
    emoji = SEVERITY_EMOJI.get(severity, "🟠")
    msg = (
        f"{emoji} {area} में जलभराव ({depth_cm:.0f} सेमी)। "
        f"अंडरपास से बचें। सुरक्षित मार्ग: {safer_route}। "
        f"- UrbanPulse इंदौर"
    )
    return msg[:279]


def format_hindi_asset_alert(asset_name: str, severity: str, action_hi: str) -> str:
    """Format a plain-language Hindi infrastructure alert under 280 characters."""
    emoji = SEVERITY_EMOJI.get(severity, "🔴")
    msg = f"{emoji} चेतावनी: {asset_name} पर भारी दबाव। {action_hi}। - UrbanPulse"
    return msg[:279]


def format_english_flood_alert(
    area: str,
    depth_cm: float,
    severity: str,
    safer_route: str,
) -> str:
    """Format an English flood + safer-route alert under 280 characters."""
    emoji = SEVERITY_EMOJI.get(severity, "🟠")
    msg = (
        f"{emoji} Waterlogging at {area} ({depth_cm:.0f} cm). "
        f"Avoid underpass. Safer route: {safer_route}. - UrbanPulse"
    )
    return msg[:279]
