#!/usr/bin/env python3
"""Score the exact normalization/hash behavior visible in pipeline.go."""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).parent


def content_hash(text):
    normalized = " ".join(text.lower().split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def main():
    canonical = (
        "Northstar Civic Works announced an independent review of three bridge "
        "tenders after directors found gaps in bid records."
    )
    cases = [
        ("exact copy", canonical, True),
        ("capitalization change", canonical.upper(), True),
        ("extra whitespace", "  " + canonical.replace(" ", "   ") + "  ", True),
        ("line breaks and tabs", canonical.replace(" ", "\n\t"), True),
        ("minor punctuation change", canonical.replace("gaps in bid records.", "gaps in bid records!"), True),
        ("slight rewrite", canonical.replace("announced", "commissioned"), True),
        ("different report, same event", "Northstar directors released the review schedule for bridge maintenance tenders.", False),
        ("distinct text with lexical overlap", "Northstar Civic Works opened a new visitor office beside its bridge maintenance depot.", False),
    ]
    counts = {"tp": 0, "fp": 0, "tn": 0, "fn": 0}
    details = []
    for name, candidate, same_underlying_article in cases:
        predicted_duplicate = content_hash(canonical) == content_hash(candidate)
        if predicted_duplicate and same_underlying_article:
            counts["tp"] += 1
        elif predicted_duplicate:
            counts["fp"] += 1
        elif same_underlying_article:
            counts["fn"] += 1
        else:
            counts["tn"] += 1
        details.append({
            "case": name, "expected_same_article": same_underlying_article,
            "hash_duplicate": predicted_duplicate,
        })
    p = counts["tp"] / (counts["tp"] + counts["fp"]) if counts["tp"] + counts["fp"] else 0
    r = counts["tp"] / (counts["tp"] + counts["fn"]) if counts["tp"] + counts["fn"] else 0
    counts["precision"] = p
    counts["recall"] = r
    counts["f1"] = 2 * p * r / (p + r) if p + r else 0
    counts["normalization"] = "lowercase + collapse all whitespace, then SHA-256"
    counts["scope"] = "logic-level behavior check; MongoDB query integration not exercised"
    counts["cases"] = details
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "deduplication.json").write_text(json.dumps(counts, indent=2) + "\n")
    print(json.dumps(counts, indent=2))


if __name__ == "__main__":
    main()
