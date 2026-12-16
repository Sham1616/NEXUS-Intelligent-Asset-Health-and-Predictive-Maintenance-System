from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.core.config import get_settings
from app.models.asset import Asset
from app.models.work_order import MaintenanceRecord

# Asset-specific engineering maintenance actions keyed by dominant anomalous sensor
DOMAIN_ACTIONS: Dict[str, Dict[str, str]] = {
    "Pump": {
        "vibration": "Inspect motor bearings, verify pump-to-motor shaft alignment, and check impeller balance.",
        "temperature": "Check bearing lubrication levels, mechanical seal cooling flow, and suction cavitation.",
        "pressure": "Inspect discharge check valve, impeller wear rings, and check for suction line blockage.",
        "power_consumption": "Verify motor winding insulation resistance, check for shaft binding or excessive head load.",
    },
    "Chiller": {
        "temperature": "Clean evaporator/condenser tubes, verify refrigerant charge, and check expansion valve operation.",
        "vibration": "Inspect compressor mounts, check screw/centrifugal rotor balance, and verify condenser fan alignment.",
        "pressure": "Check condenser head pressure, inspect cooling tower water flow, and test pressure relief valves.",
        "power_consumption": "Check compressor amp draw, verify VFD calibration, and inspect fouled heat exchanger surfaces.",
    },
    "Generator": {
        "temperature": "Inspect radiator airflow, coolant pump flow, thermostat valve, and engine oil cooler.",
        "vibration": "Check engine vibration isolators, alternator coupling alignment, and flywheel fasteners.",
        "pressure": "Inspect oil pressure pump, fuel rail pressure regulator, and turbocharger boost lines.",
        "power_consumption": "Verify AVR voltage regulation, phase load balance, and alternator stator winding health.",
    },
    "AHU": {
        "vibration": "Check supply/return fan belt tension, blower wheel balance, and motor shaft bearings.",
        "temperature": "Inspect heating/cooling coil valves, verify mixed air damper actuators, and check filter differential pressure.",
        "pressure": "Replace clogged HEPA/pre-filters and inspect static duct pressure dampers for sticking.",
        "power_consumption": "Check VFD drive harmonics, inspect fan motor bearings, and verify damper linkage friction.",
    },
    "Elevator": {
        "vibration": "Inspect guide rail alignment, roller guide shoes, and traction sheave groove wear.",
        "temperature": "Check traction motor cooling blower, hydraulic fluid temperature, and brake coil release clearance.",
        "pressure": "Inspect hydraulic power unit seals, control valve assembly, and accumulator pre-charge.",
        "power_consumption": "Check counterweight balance, hoist brake drag, and regenerative drive bus capacitors.",
    },
}


def _rule_based_recommendation(
    asset: Asset,
    latest_values: Dict[str, float],
    health_score: float,
    failure_probability: float,
    contributing_factors: List[Dict[str, Any]],
    recent_maintenance: Optional[MaintenanceRecord],
) -> str:
    asset_actions = DOMAIN_ACTIONS.get(asset.asset_type, DOMAIN_ACTIONS["Pump"])
    anomalous_sensors = [
        f["sensor_type"]
        for f in contributing_factors
        if f.get("sensor_type") in asset_actions and f.get("direction") == "risk_increasing"
    ]
    # Deduplicate preserving order
    anomalous_sensors = list(dict.fromkeys(anomalous_sensors))

    if health_score >= 80.0 and failure_probability < 0.25:
        maint_note = (
            f" Last maintenance was recorded on {recent_maintenance.performed_at.date()}."
            if recent_maintenance
            else ""
        )
        return (
            f"{asset.asset_code} ({asset.asset_type}) is operating within healthy baselines "
            f"(Health Score {health_score:.0f}/100, Failure Risk {failure_probability * 100:.0f}%). "
            f"Continue routine condition monitoring and scheduled preventive inspections.{maint_note}"
        )

    specific_steps = [asset_actions[s] for s in anomalous_sensors[:2]]
    if not specific_steps:
        specific_steps = [next(iter(asset_actions.values()))]

    if health_score < 50.0 or failure_probability >= 0.70:
        urgency = "Immediate corrective intervention is recommended; schedule downtime and dispatch a technician right away."
    else:
        urgency = "Schedule an inspection at the earliest available maintenance window to prevent further degradation."

    drivers = ", ".join(s.replace("_", " ") for s in anomalous_sensors[:3]) or "combined operating stress"
    maint_context = (
        f" Note: prior maintenance ({recent_maintenance.maintenance_type}) occurred on {recent_maintenance.performed_at.date()}."
        if recent_maintenance
        else ""
    )

    return (
        f"{asset.asset_code} shows elevated {drivers} "
        f"(Health Score {health_score:.0f}/100, Failure Probability {failure_probability * 100:.0f}%). "
        f"{' '.join(specific_steps)} {urgency}{maint_context}"
    )


def generate_recommendation(
    asset: Asset,
    latest_values: Dict[str, float],
    health_score: float,
    failure_probability: float,
    contributing_factors: List[Dict[str, Any]],
    recent_maintenance: Optional[MaintenanceRecord] = None,
) -> Tuple[str, str]:
    """
    Generate a natural-language maintenance recommendation.
    Uses external OpenAI-compatible LLM if LLM_API_KEY is configured and reachable;
    always falls back reliably to the deterministic rule-based engine.
    Returns (recommendation_text, source) where source is 'llm' or 'rule_based'.
    """
    settings = get_settings()
    if settings.LLM_API_KEY and settings.LLM_API_KEY.strip():
        try:
            factor_summary = "; ".join(f.get("description", "") for f in contributing_factors[:3])
            maint_info = (
                f"Last maintenance: {recent_maintenance.maintenance_type} on {recent_maintenance.performed_at.date()} ({recent_maintenance.summary})"
                if recent_maintenance
                else "No prior maintenance recorded."
            )
            prompt = (
                f"Asset: {asset.asset_code} ({asset.asset_type} - {asset.name})\n"
                f"Health Score: {health_score:.1f}/100, Failure Probability: {failure_probability * 100:.1f}%\n"
                f"Latest Sensors: {latest_values}\n"
                f"Key Factors: {factor_summary}\n"
                f"{maint_info}\n\n"
                "Provide a concise 2-3 sentence industrial maintenance recommendation for a maintenance engineer. "
                "Do not invent numerical scores."
            )
            headers = {
                "Authorization": f"Bearer {settings.LLM_API_KEY.strip()}",
                "Content-Type": "application/json",
            }
            payload = {
                "model": settings.LLM_MODEL,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are an industrial reliability engineer writing concise predictive maintenance recommendations.",
                    },
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.2,
                "max_tokens": 180,
            }
            url = f"{settings.LLM_API_BASE.rstrip('/')}/chat/completions"
            with httpx.Client(timeout=6.0) as client:
                resp = client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
                content = data["choices"][0]["message"]["content"].strip()
                if content:
                    return content, "llm"
        except Exception:
            # Graceful fallback on any API/network/parse error
            pass

    text = _rule_based_recommendation(
        asset=asset,
        latest_values=latest_values,
        health_score=health_score,
        failure_probability=failure_probability,
        contributing_factors=contributing_factors,
        recent_maintenance=recent_maintenance,
    )
    return text, "rule_based"
