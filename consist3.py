"""Cross-check Scope 1/2 energy use against Scope 3 Category 3 (fuel- and energy-related activities), to avoid gaps and double counting.
Category 3 should hold only the UPSTREAM part (extraction, refining, transport of fuels; generation losses and T&D losses of electricity).
The burning of fuel is Scope 1; the electricity itself is Scope 2. These checks give notes, not verdicts."""
from __future__ import annotations

TOL = 0.05


def check(s12_lines: list, s3_lines: list, screening: dict | None = None, tdloss_kwh: float = 0.0) -> list:
    """Return [{'level': 'warn'|'note', 'text': str}]."""
    out = []
    excluded3 = bool((screening or {}).get(3, {}).get("excluded"))
    c3 = [l for l in s3_lines if l.category == 3]
    fuel_s1 = [l for l in s12_lines if l.line_type in ("scope1_stationary", "scope1_mobile")]
    elec_s2 = [l for l in s12_lines if l.line_type == "scope2_location"]
    heat_s2 = [l for l in s12_lines if l.line_type == "scope2_steam"]
    def is_elec(l):
        a = (l.activity or "").lower()
        return l.factor_id.startswith("WDI-LOSS") or "transmission and distribution" in a or "electricity" in a
    s3_fuel = [l for l in c3 if l.method == "average-data" and not is_elec(l) and (l.unit or "").lower() != "kwh"]

    if (fuel_s1 or elec_s2 or heat_s2) and not c3 and not excluded3:
        out.append({"level": "warn", "text": "You have Scope 1 or 2 energy use but nothing in Category 3. Category 3 normally holds the upstream emissions of those fuels and the grid losses. "
                                             "Add them, or exclude Category 3 on the Screen page with a reason."})
    if fuel_s1 and c3 and not s3_fuel and not any(l.method != "average-data" for l in c3):
        out.append({"level": "note", "text": "Category 3 has no fuel upstream lines although you burn fuel in Scope 1."})

    s2_kwh = sum(l.amount for l in elec_s2 if l.unit.lower() == "kwh")
    td_kwh = tdloss_kwh + sum(l.amount for l in c3 if "transmission and distribution" in (l.activity or "").lower() and (l.unit or "").lower() == "kwh")
    if td_kwh and s2_kwh and abs(td_kwh - s2_kwh) > TOL * s2_kwh:
        out.append({"level": "warn", "text": f"Grid losses (Category 3) cover {td_kwh:,.0f} kWh but Scope 2 shows {s2_kwh:,.0f} kWh. They should normally match, because the losses relate to the electricity you bought."})
    elif s2_kwh and not td_kwh and not any(is_elec(l) for l in c3) and c3 and not excluded3:
        out.append({"level": "note", "text": "Scope 2 electricity is present but there is no grid-loss line in Category 3."})

    for unit in ("litre", "kg", "tonne", "GJ", "cubic metre", "m3"):
        s1u = sum(l.amount for l in fuel_s1 if (l.unit or "").lower() == unit)
        c3u = sum(l.amount for l in s3_fuel if (l.unit or "").lower() == unit)
        if c3u and s1u and c3u > s1u * (1 + TOL):
            out.append({"level": "warn", "text": f"Category 3 fuel upstream covers {c3u:,.0f} {unit}, more than the {s1u:,.0f} {unit} burnt in Scope 1. "
                                                 "Fuel that you do not burn (for example fuel in leased vehicles or contractors) belongs in other categories. Check for double counting."})
        elif c3u and not s1u and fuel_s1:
            pass
    own = [l for l in c3 if l.method == "user-data"]
    if own:
        out.append({"level": "note", "text": f"{len(own)} Category 3 line(s) use your own factor. Confirm each is the UPSTREAM part only (not the burning of the fuel, which is Scope 1, "
                                             "and not the electricity itself, which is Scope 2)."})
    if not out:
        out.append({"level": "note", "text": "No inconsistency found between Scope 1 and 2 energy and Category 3. This is a check of totals, not a full review."})
    return out
