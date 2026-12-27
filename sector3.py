"""Industry starter packs: which Scope 3 categories CDP lists as relevant for a sector. A starting point only; the user decides."""
from __future__ import annotations

import csv
from pathlib import Path


def load_packs(data_dir=None) -> list:
    p = Path(data_dir or Path(__file__).parent / "data") / "scope3_sector_relevance.csv"
    out = []
    with open(p, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            cats = sorted({int(x) for x in r["categories"].split(",") if x.strip()})
            label = r["sector"] + (f" ({r['activity']})" if r["activity"] else "")
            out.append({"label": label, "sector": r["sector"], "cats": cats, "section": r["note_section"], "source": r["source"], "url": r["source_url"], "verification": r["verification"]})
    return out
