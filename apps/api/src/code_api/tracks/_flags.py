"""What a reviewer is warned of in a connecting text: one rule, for model text and a person's."""

import json
import re
from typing import Any


def flags(text: str, context: dict[str, Any]) -> list[str]:
    findings = []
    if "http" in text.lower():
        findings.append("Contains an external link")
    numbers = set(re.findall(r"\b\d+(?:\.\d+)?\b", text))
    if numbers - set(re.findall(r"\b\d+(?:\.\d+)?\b", json.dumps(context))):
        findings.append("Contains numbers absent from the permitted claims")
    if len(text.split()) < 5:
        findings.append("Very short connecting text")
    return findings
