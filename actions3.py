"""Scope 3: which lines to improve first (data quality) and where to act (hotspots).
No saving percentage is invented: savings come from numbers the user types, or from factors already in the data files."""
from __future__ import annotations

import scope3 as S

# Plain next step by how the line was calculated. These are suggestions, not findings.
NEXT_STEP = {
    "spend-based": "Replace money with physical quantities (kg, km, tonne-km) or ask the supplier for a product footprint.",
    "average-data": "Check the factor is for your country or material. Ask the supplier for a measured value.",
    "user-data": "Keep the source note, and get the figure verified or replaced by supplier-specific data.",
    "supplier-specific": "Already the best level. Check the supplier's report is recent and covers your product.",
}
# Qualitative ideas by category (no numbers). From the GHG Protocol's list of what drives each category.
CAT_IDEAS = {
    1: "Ask top suppliers for footprints; shift spend to lower-carbon materials; set supplier targets.",
    2: "Choose longer-lasting equipment; ask for product footprints on big purchases.",
    3: "Cut fuel and electricity use; buy lower-loss or cleaner supply where you can.",
    4: "Fewer, fuller loads; shift mode (for example road to rail or sea) where the route allows; shorten supply routes.",
    5: "Cut waste at source; recycle or compost instead of landfill; separate high-impact materials.",
    6: "Replace trips with calls; choose rail over short flights; set a travel policy and a budget.",
    7: "Hybrid working days; transit and bike support; EV charging.",
    8: "Check leases for energy data; ask landlords for green tariffs.",
    9: "Optimise delivery routes and packaging weight; work with carriers on cleaner fleets.",
    10: "Work with customers on lower-energy processing of your products.",
    11: "Design products to use less energy in use; offer efficiency upgrades.",
    12: "Design for recycling and take-back; reduce mixed materials.",
    13: "Ask tenants for energy data; improve building efficiency.",
    14: "Support franchisees with efficiency and reporting.",
    15: "Engage investees; screen high-carbon holdings.",
}


def weak_lines(lines: list, total_t: float | None = None) -> list:
    """Lines ranked by how much their weak data could matter: tonnes x (data-quality score - 2)."""
    total_t = total_t if total_t is not None else sum(l.co2e_t for l in lines)
    out = []
    for l in lines:
        gap = max(l.dq - 2, 0)
        if gap == 0 or l.co2e_t <= 0:
            continue
        note = NEXT_STEP.get(l.method, "")
        if l.factor_basis.startswith("international"):
            note = "A stand-in factor is used. Find an official factor for your country. " + note
        out.append({"Category": l.category, "Line": l.label or l.activity, "Method": l.method, "Quality": l.dq, "t CO2e": l.co2e_t,
                    "Share %": 100 * l.co2e_t / total_t if total_t else 0.0, "Priority": l.co2e_t * gap, "Next step": note})
    return sorted(out, key=lambda r: -r["Priority"])


def uplift_scenario(lines: list, n: int, target_dq: int = 2) -> dict:
    """Emission-weighted data quality now, and after the first n priority lines reach target_dq."""
    ranked = weak_lines(lines)
    chosen = {(r["Category"], r["Line"], round(r["t CO2e"], 9)) for r in ranked[:n]}
    tot = sum(l.co2e_kg for l in lines)
    if tot <= 0:
        return {"now": None, "after": None, "upgraded": 0}
    now = sum(l.dq * l.co2e_kg for l in lines) / tot
    after = 0.0
    k = 0
    for l in lines:
        key = (l.category, l.label or l.activity, round(l.co2e_t, 9))
        dq = min(l.dq, target_dq) if key in chosen else l.dq
        k += dq != l.dq
        after += dq * l.co2e_kg
    return {"now": now, "after": after / tot, "upgraded": k}


def hotspots(lines: list, n: int = 10) -> list:
    """Biggest lines with running share (Pareto)."""
    tot = sum(l.co2e_t for l in lines)
    out, run = [], 0.0
    for i, l in enumerate(sorted(lines, key=lambda x: -x.co2e_t)[:n], 1):
        run += l.co2e_t
        out.append({"Rank": i, "Category": l.category, "Line": l.label or l.activity, "Method": l.method, "Quality": l.dq,
                    "t CO2e": l.co2e_t, "Share %": 100 * l.co2e_t / tot if tot else 0.0, "Running %": 100 * run / tot if tot else 0.0})
    return out


def what_if(hot: list, cuts_pct: dict, total_t: float) -> dict:
    """cuts_pct: {rank: percent the user thinks they can cut}. Saved tonnes = line tonnes x percent."""
    saved = sum(r["t CO2e"] * min(max(cuts_pct.get(r["Rank"], 0.0), 0.0), 100.0) / 100.0 for r in hot)
    return {"saved_t": saved, "after_t": total_t - saved, "saved_pct": 100 * saved / total_t if total_t else 0.0}


def alternatives(line, s3: S.S3Data, country: str = "", country_name: str = "", limit: int = 3, min_gain_pct: float = 5.0) -> list:
    """Other loaded factors in the same family (same group, unit and name prefix) with a lower factor. Only for physical lines."""
    f = s3.factors.get(line.factor_id)
    if not f or f["co2e_kg"] is None:
        return []
    prefix = f["name"].split(" - ")[0]
    cur = f["co2e_kg"]
    out = []
    for g in S.factors_for(s3, int(f["category"])):
        if g["factor_id"] == f["factor_id"] or g["co2e_kg"] is None:
            continue
        if g["group"] != f["group"] or g["unit"] != f["unit"] or g["unit2"] != f["unit2"] or g["name"].split(" - ")[0] != prefix:
            continue
        if g["region"] != f["region"]:
            continue
        gain = 100 * (cur - g["co2e_kg"]) / cur if cur else 0
        if gain >= min_gain_pct:
            out.append({"Alternative": g["name"], "Factor ID": g["factor_id"], "This line would be (t)": line.co2e_t * g["co2e_kg"] / cur,
                        "Change %": -gain})
    return sorted(out, key=lambda r: r["Change %"])[:limit]
