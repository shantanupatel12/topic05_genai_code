"""Deterministic lexical support check (used by the offline judge and critic)."""
from __future__ import annotations

import re

STOP = set("a an and the of to in on for is are be by with can now it its this that "
           "as at or from has have will when their your than".split())


def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP]


def label_claim(claim: str, evidence: str) -> str:
    claim_t, ev_t = set(tokens(claim)), set(tokens(evidence))
    if not claim_t:
        return "unsupported"
    overlap = len(claim_t & ev_t) / len(claim_t)
    numbers = {t for t in claim_t if t.isdigit()}
    if numbers - ev_t and overlap >= 0.6:
        return "contradicted"
    return "supported" if overlap >= 0.75 else "unsupported"
