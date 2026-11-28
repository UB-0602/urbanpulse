"""Rumor and scam checker comparing messages against scam heuristics, official sources, and twin state."""

import json
import re
from pathlib import Path
from typing import Optional

OTP_SCAM_KEYWORDS = (
    "otp",
    "upi pin",
    "mpin",
    "aadhaar",
    "aadhar",
    "cvv",
    "pin share",
    "bank details",
    "kyc update",
    "verify kyc",
    "prize",
    "lottery",
    "ओटीपी",
    "आधार",
)

URGENCY_KEYWORDS = (
    "urgent",
    "immediately",
    "act now",
    "last chance",
    "account blocked",
    "suspended",
    "forward to 10",
    "share immediately",
    "तुरंत",
    "अभी भेजें",
    "बंद हो जाएगा",
)

URL_SHORTENERS = ("bit.ly", "tinyurl.com", "t.co/", "goo.gl", "is.gd", "rb.gy", "cutt.ly")

OFFICIAL_CLAIMS = ("imc", "municipal", "imd", "ndma", "collector", "govt", "government", "relief fund", "सरकार", "नगर निगम")

DISASTER_EVENT_CLAIMS = (
    ("bridge collapse", "bridge_collapse"),
    ("bridge collapsed", "bridge_collapse"),
    ("पुल टूट", "bridge_collapse"),
    ("dam gates opened", "dam_gates"),
    ("dam burst", "dam_gates"),
    ("बांध टूट", "dam_gates"),
    ("road closed", "road_closed"),
    ("underpass flooded", "underpass_flooded"),
    ("waterlogged", "underpass_flooded"),
)

UPI_OR_PAYMENT_RE = re.compile(r"\b[\w.\-]+@(ybl|okaxis|okicici|oksbi|paytm|ibl|axl)\b", re.IGNORECASE)
URL_RE = re.compile(r"https?://([a-zA-Z0-9.\-]+)", re.IGNORECASE)
DOMAIN_RE = re.compile(r"\b([a-zA-Z0-9\-]+(?:\.[a-zA-Z0-9\-]+)+)\b")


def load_official_domains() -> set[str]:
    """Load official domains from data/official_sources.json."""
    for p in (
        Path("/app/data/official_sources.json"),
        Path(__file__).resolve().parents[4] / "data" / "official_sources.json",
    ):
        if p.exists():
            data = json.loads(p.read_text(encoding="utf-8"))
            return {s["domain"].lower() for s in data.get("sources", []) if "domain" in s}
    return {"imcindore.mp.gov.in", "mausam.imd.gov.in", "cwc.gov.in", "ndma.gov.in", "mpsdma.mp.gov.in"}


def verify_message(
    text: str,
    twin_state: Optional[dict] = None,
) -> dict:
    """
    Analyze a citizen-forwarded message for scams, look-alike domains, and unverified disaster claims.

    Verdict policy:
        - Any scam/OTP/personal-UPI/look-alike indicator -> LIKELY_FALSE (never LOOKS_GENUINE)
        - Conflicting disaster claim not supported by twin_state -> LIKELY_FALSE or SUSPICIOUS
        - Prefer SUSPICIOUS over a wrong LOOKS_GENUINE.
    """
    lower = text.lower().strip()
    reasons: list[str] = []
    scam_score = 0
    suspicion_score = 0

    # 1. OTP / UPI PIN / Aadhaar requests
    matched_otp = [kw for kw in OTP_SCAM_KEYWORDS if kw in lower]
    if matched_otp:
        scam_score += 3
        reasons.append(f"Requests sensitive credentials/ID ({', '.join(matched_otp[:2])})")

    # 2. Personal payment / UPI IDs
    upi_matches = UPI_OR_PAYMENT_RE.findall(text)
    if upi_matches or ("pay " in lower and "₹" in text) or ("send rs" in lower):
        scam_score += 3
        reasons.append("Contains personal UPI/payment solicitation")

    # 3. URL shorteners
    shorteners = [s for s in URL_SHORTENERS if s in lower]
    if shorteners:
        scam_score += 2
        reasons.append(f"Uses URL shortener ({shorteners[0]}) hiding destination")

    # 4. Urgency language
    urgency = [u for u in URGENCY_KEYWORDS if u in lower]
    if urgency:
        suspicion_score += 2
        reasons.append(f"Uses high-urgency/forwarding pressure ('{urgency[0]}')")

    # 5. Domain / look-alike check
    official_domains = load_official_domains()
    domains = set(URL_RE.findall(lower)) | set(DOMAIN_RE.findall(lower))
    # Filter out common file extensions or numbers
    domains = {d for d in domains if any(c.isalpha() for c in d.split(".")[-1]) and len(d.split(".")[-1]) >= 2}

    has_official_domain = False
    for d in domains:
        if d.endswith(".gov.in") or d.endswith(".nic.in") or d in official_domains:
            has_official_domain = True
        elif any(claim in lower for claim in OFFICIAL_CLAIMS):
            scam_score += 3
            reasons.append(f"Look-alike domain '{d}' claiming official status (not .gov.in/.nic.in)")

    # 6. Disaster claim matching against twin state
    state = twin_state or {"blocked_roads": 0, "bridge_collapsed": False, "dam_gates_opened": False}
    for phrase, event_key in DISASTER_EVENT_CLAIMS:
        if phrase in lower:
            if event_key == "bridge_collapse" and not state.get("bridge_collapsed", False):
                suspicion_score += 3
                reasons.append("Claims bridge collapse, which is NOT observed in UrbanPulse twin state")
            elif event_key == "dam_gates" and not state.get("dam_gates_opened", False):
                suspicion_score += 3
                reasons.append("Claims dam gates opened, unverified against CWC/official sources")
            elif event_key in ("road_closed", "underpass_flooded"):
                if state.get("blocked_roads", 0) > 0 and has_official_domain:
                    reasons.append("Matches active flood/road status in UrbanPulse twin and cites official domain")
                elif state.get("blocked_roads", 0) == 0 and not has_official_domain:
                    suspicion_score += 2
                    reasons.append("No active road blockage in twin state and no official .gov.in source cited")
                elif not has_official_domain:
                    suspicion_score += 1
                    reasons.append("Partially matches twin state, but lacks official .gov.in/.nic.in citation")

    # Determine verdict (strict: never label scam/unverified as LOOKS_GENUINE)
    if scam_score >= 3 or suspicion_score >= 4:
        verdict = "LIKELY_FALSE"
        confidence = round(min(0.97, 0.72 + 0.05 * (scam_score + suspicion_score)), 2)
    elif scam_score > 0 or suspicion_score >= 1:
        verdict = "SUSPICIOUS"
        confidence = round(min(0.88, 0.60 + 0.05 * (scam_score + suspicion_score)), 2)
    elif has_official_domain:
        verdict = "LOOKS_GENUINE"
        confidence = 0.85
        if not reasons:
            reasons.append("Cites verified official .gov.in/.nic.in source with no scam indicators")
    else:
        # Prefer SUSPICIOUS over a wrong LOOKS_GENUINE when no official source is present
        verdict = "SUSPICIOUS"
        confidence = 0.62
        reasons.append("No official .gov.in/.nic.in source cited — treat unverified forwards with caution")

    return {
        "verdict": verdict,
        "confidence": confidence,
        "reasons": reasons,
    }
