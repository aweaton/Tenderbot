import os
import re
import json
import openai
from typing import Tuple, List, Dict

# Load OpenAI API key
openai.api_key = os.getenv("OPENAI_API_KEY")
if not openai.api_key:
    raise RuntimeError("OPENAI_API_KEY environment variable not set")

# System prompt describing your company’s capabilities
SYSTEM_PROMPT = (
    "You are an email triage assistant for RPM Aerial Services.\n"
    "RPM Aerial Services specializes in:\n"
    "- UAV-based photogrammetry and aerial imagery processing\n"
    "- Helicopter-based photogrammetry and aerial imagery processing\n"
    "- Drone-, helicopter-, and truck-mounted LiDAR data collection, classification, and analysis\n"
    "- Drone- and helicopter-based magnetometry surveys\n"
    "- Aerial water-leak detection\n"
    "- Volumetric scans (stockpiles, mine pits, etc.)\n"
    "- Backpack-mounted SLAM systems\n"
    "- Tripod-mounted terrestrial LiDAR scanning\n"
    "- GIS and remote-sensing deliverables for infrastructure, environmental, and construction clients\n"
    "- 3D modeling, topographic mapping, and asset-management support"
)

# User prompt with calibration examples and clear fit-focused confidence instruction
USER_PROMPT_TEMPLATE = (
    "Examples of match quality:\n"
    "- A specific UAV photogrammetry tender → confidence: 0.95\n"
    "- A generic password-reset notification → confidence: 0.05\n\n"
    "Here is the tender email text (headers + body):\n"
    "\"{email_text}\"\n\n"
    "Based on RPM Aerial Services’ capabilities, determine:\n"
    "1. Should we pursue this tender? (yes or no)\n"
    "2. Provide 2–3 concise bullet-point reasons for your decision.\n"
    "3. Rate **how well this tender matches RPM Aerial Services** on a scale from 0.0 (no fit) to 1.0 (perfect fit), "
    "e.g. 0.2, 0.5, 0.75, or 0.95.\n\n"
    "Respond with valid JSON matching exactly this schema:\n"
    "{{\n"
    "  \"decision\": \"yes\" | \"no\",\n"
    "  \"reasons\": [\"reason 1\", \"reason 2\"],\n"
    "  \"confidence\": 0.0–1.0\n"
    "}}"
)

def classify_tender(email_text: str, model: str = "gpt-4o") -> Tuple[str, List[str], float]:
    """
    Calls OpenAI to classify a tender email and returns (decision, reasons, confidence).
    If confidence < threshold, decision is overridden to "no".
    """
    response = openai.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user",   "content": USER_PROMPT_TEMPLATE.format(email_text=email_text)}
        ],
        temperature=0.5
    )
    content = response.choices[0].message.content
    if content is None:
        raise RuntimeError("OpenAI API response content is None")
    raw = content.strip()

    # === 1) Clean up any markdown fences ===
    cleaned = re.sub(r"```(?:json)?", "", raw).strip()

    # === 2) Try a direct JSON parse first ===
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        # === 3) Fallback: grab between the first '{' and the last '}' ===
        start = cleaned.find("{")
        end   = cleaned.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise RuntimeError(f"No JSON object found in model response:\n{cleaned}")
        snippet = cleaned[start:end+1]
        try:
            data = json.loads(snippet)
        except json.JSONDecodeError as e:
            raise RuntimeError(f"Failed to parse JSON:\n{e.msg}\nSnippet was:\n{snippet}")

    # === 4) Pull out and validate ===
    decision   = data.get("decision")
    reasons    = data.get("reasons", [])
    confidence = data.get("confidence")
    if decision not in ("yes", "no"):
        raise RuntimeError(f"Invalid decision: {decision!r}")
    if not isinstance(reasons, list) or not all(isinstance(r, str) for r in reasons):
        raise RuntimeError(f"Invalid reasons list: {reasons!r}")
    if not isinstance(confidence, (float, int)):
        raise RuntimeError(f"Invalid confidence value: {confidence!r}")
    confidence = float(confidence)

    # === 5) Enforce a confidence threshold ===
    THRESHOLD = 0.50
    if confidence < THRESHOLD:
        # prepend a reason so you can see the override
        reasons.insert(0, f"Overriding to no because confidence {confidence:.2f} < {THRESHOLD:.2f}")
        decision = "no"

    return decision, reasons, confidence

def classify_email_record(email_record: Dict, db) -> None:
    """
    Classify a parsed email_record and update the database.
    """
    body = email_record.get("body_text", "")
    if not body:
        raise ValueError("Email record has no body to classify.")
    decision, reasons, confidence = classify_tender(body)
    db.update_classification(email_record["message_id"], decision, reasons, confidence)
