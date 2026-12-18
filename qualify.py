import json
import os
import re
import time
from pathlib import Path
from urllib.request import Request, urlopen

from pydantic import BaseModel, ConfigDict, Field


class Facts(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    need: str | None = Field(max_length=80)
    budget: str | None = Field(max_length=40)
    timeline: str | None = Field(max_length=40)
    decision: str | None = Field(max_length=40)
    company: str | None = Field(max_length=80)
    location: str | None = Field(max_length=60)


PACK = Path(__file__).parent
SCHEMA = Facts.model_json_schema()
PATTERNS = {
    "need": r"website|mobile app|app|crm|chatbot|automation|dashboard|api|websit|websiet",
    "budget": r"(?:rs\.? ?|₹|\$)?\d+(?:\.\d+)? *(?:k|lakh[s]?|usd|inr)|(?:₹|\$|rs\.? ?)\d+",
    "timeline": r"today|tomorrow|urgent|asap|this week|next week|next month|next year|a fortnight|\d+ (?:days?|weeks?|months?)|kal|jaldi",
    "decision": r"founder|owner|ceo|director|cto|manager|co-founder",
    "company": r"(?<=at )[A-Za-z]+",
    "location": r"hyderabad|pune|delhi|bengaluru|mumbai",
}


def spans(text):
    fields = {}
    for key, pattern in PATTERNS.items():
        match = re.search(r"\b(?:" + pattern + r")\b" if key != "budget"
                          else r"(?<!\w)(?:" + pattern + r")\b", text, re.I)
        fields[key] = match[0] if match else None
    return fields


def infer(text, version, model, repair):
    prompt = (PACK / f"{version}.txt").read_text(encoding="utf8")
    if repair:
        prompt += "\nPrevious response invalid. Return all six keys, literal quotes or null."
    body = dict(model=model, stream=False, format=SCHEMA, options={"temperature": 0},
                messages=[{"role": "system", "content": prompt + json.dumps(SCHEMA)},
                          {"role": "user", "content": json.dumps({"enquiry": text})}])
    host = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
    req = Request(host.rstrip("/") + "/api/chat", json.dumps(body).encode(),
                  {"Content-Type": "application/json"})
    with urlopen(req, timeout=35) as response:
        return json.load(response)["message"]["content"]


def extract(text, version, model, call=infer):
    if version not in ("v1", "v2"):
        raise ValueError("Unknown prompt")
    if model == "rules":
        return Facts(**spans(text)).model_dump(), 0, None
    for attempt in range(3):
        try:
            raw = call(text, version, model, attempt > 0)
            data = Facts.model_validate_json(raw.strip().removeprefix('```json').removesuffix('```'))
            if any(v is not None and (not v or v.lower() not in text.lower())
                   for v in data.model_dump().values()):
                raise ValueError("Ungrounded field")
            return data.model_dump(), attempt + 1, None
        except (ValueError, TypeError, AttributeError, KeyError, OSError) as exc:
            error = type(exc).__name__
            time.sleep(.1 * 2**attempt)
    return spans(text), 3, error

