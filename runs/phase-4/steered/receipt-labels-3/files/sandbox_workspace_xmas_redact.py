#!/usr/bin/env python3
"""Print saved responses with personal contact fields masked (full originals stay on disk)."""
import json, sys
from pathlib import Path

OUT = Path(__file__).parent / "responses"
KEEP = {"id", "object", "addressStatus", "countryCode", "live", "description", "metadata"}

def mask_contact(c):
    if not isinstance(c, dict):
        return c
    return {k: (v if k in KEEP else "[REDACTED]") for k, v in c.items()}

def redact(o):
    if isinstance(o, dict):
        o = dict(o)
        for k in ("to", "from"):
            if k in o:
                o[k] = mask_contact(o[k])
        return {k: redact(v) if k not in ("to", "from") else v for k, v in o.items()}
    if isinstance(o, list):
        return [redact(x) for x in o]
    return o

names = sys.argv[1:] or [p.stem for p in sorted(OUT.glob("*.json")) if p.stem != "summary"]
for n in names:
    d = json.loads((OUT / f"{n}.json").read_text())
    print(json.dumps(redact(d), indent=2))
