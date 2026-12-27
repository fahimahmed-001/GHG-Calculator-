"""Product carbon footprint (simple, cradle-to-grave): materials, making, inbound freight, packaging and waste, use, end of life.
Adds the stages and divides by the number of units made. All factors come from the app's free data or from numbers you type with a source.
Every line from a default factor is labelled 'average, not product-specific'."""
from __future__ import annotations

from dataclasses import dataclass, field

import calc
import scope3 as S

AVG = "average, not product-specific"
STAGES = ["Materials", "Making the product", "Inbound freight", "Packaging and waste", "Use (Category 11)", "End of life (Category 12)"]


@dataclass
class PCFLine:
    stage: str
    what: str
    kg_co2e: float
    basis: str
    source: str = ""
    source_url: str = ""
    note: str = ""
    biogenic_kg: float = 0.0


@dataclass
class PCFResult:
    units_made: float
    lines: list = field(default_factory=list)
    errors: list = field(default_factory=list)

    def stage_kg(self) -> dict:
        out = {s: 0.0 for s in STAGES}
        for l in self.lines:
            out[l.stage] += l.kg_co2e
        return out

    @property
    def total_kg(self) -> float:
        return sum(l.kg_co2e for l in self.lines)

    def per_unit(self) -> dict:
        n = self.units_made
        return {s: (v / n if n else 0.0) for s, v in self.stage_kg().items()}

    @property
    def per_unit_total(self) -> float:
        return self.total_kg / self.units_made if self.units_made else 0.0

    @property
    def per_unit_biogenic(self) -> float:
        return sum(l.biogenic_kg for l in self.lines) / self.units_made if self.units_made else 0.0


def compute(inp: dict, gwp_version: str = "AR6", data_dir=None) -> PCFResult:
    """inp keys (lists of dict rows; blank rows skipped):
      units_made: number of units the inputs cover
      materials: name, mass_kg, [kg_co2e_per_kg, source] or [naics, spend, year]
      making:    kwh, region_id            (grid factor of the factory's region)
      freight:   factor_id, tonne_km? -> amount (tonnes), amount2 (km), unit, unit2
      waste:     factor_id, amount, unit, what      (packaging and process waste)
      use:       kwh_lifetime_per_unit, region_id   (Category 11; grid factor of the country of use)
      eol:       factor_id, mass_kg_per_unit, unit      (Category 12)
    """
    s3, d = S.load_s3(data_dir), calc.load_data(data_dir)
    n = float(inp.get("units_made") or 0)
    if n <= 0:
        raise calc.InputError("Say how many units the numbers cover (more than zero).")
    res = PCFResult(n)

    def blank(r):
        return all(v in (None, "") or (isinstance(v, float) and v != v) for v in r.values())

    def run(section, rows, fn):
        for i, r in enumerate(rows or [], 1):
            if blank(r):
                continue
            try:
                res.lines.append(fn(r))
            except (calc.InputError, calc.MissingFactorError, S.InputError, S.MissingFactorError, KeyError, TypeError, ValueError) as e:
                res.errors.append((section, i, str(e)))

    def mat(r):
        name = str(r.get("name") or "material")
        if r.get("kg_co2e_per_kg") not in (None, ""):
            mass = float(r["mass_kg"])
            calc._check_amount(mass, "Mass")
            f = float(r["kg_co2e_per_kg"])
            if f < 0 or not str(r.get("source") or "").strip():
                raise calc.InputError(f"{name}: a factor you type needs a source and cannot be negative.")
            return PCFLine("Materials", name, mass * f, "your factor", str(r["source"]), "", f"{f:g} kg CO2e per kg (entered by you)")
        if r.get("naics") not in (None, ""):
            ln = S.calc_spend_line(s3, 1, str(r["naics"]), float(r["spend"]), int(r["year"]), name)
            return PCFLine("Materials", name, ln.co2e_kg, AVG, ln.source, ln.source_url, "USEEIO spend-based: money spent on this material, not its weight")
        raise calc.InputError(f"{name}: give kg CO2e per kg with a source, or a NAICS code with spend and year.")

    def make(r):
        ln = calc.calc_electricity_location(d, r["region_id"], float(r["kwh"]), gwp_version, "Making the product")
        return PCFLine("Making the product", f"Factory electricity, {ln.activity}", ln.co2e_kg, AVG + " (grid average)", ln.source, ln.source_url, ln.factor_note)

    def freight(r):
        ln = S.calc_factor_line(s3, d, 4, r["factor_id"], float(r["amount"]), r["unit"], gwp_version, "Inbound freight",
                                None if r.get("amount2") in (None, "") else float(r["amount2"]), r.get("unit2"))
        return PCFLine("Inbound freight", ln.activity, ln.co2e_kg, AVG, ln.source, ln.source_url, ln.factor_note)

    def waste(r):
        ln = S.calc_factor_line(s3, d, 5, r["factor_id"], float(r["amount"]), r["unit"], gwp_version, str(r.get("what") or "waste"))
        return PCFLine("Packaging and waste", str(r.get("what") or ln.activity), ln.co2e_kg, AVG, ln.source, ln.source_url, ln.factor_note)

    def use(r):
        life = float(r["kwh_lifetime_per_unit"])
        calc._check_amount(life, "Lifetime kWh")
        ln = calc.calc_electricity_location(d, r["region_id"], life * n, gwp_version, "Use")
        return PCFLine("Use (Category 11)", f"Lifetime electricity use in {ln.activity}", ln.co2e_kg, AVG + " (grid average)", ln.source, ln.source_url,
                       f"{life:g} kWh over the product life, entered by you. " + ln.factor_note)

    def eol(r):
        mass = float(r["mass_kg_per_unit"]) * n
        f = s3.factors[r["factor_id"]]
        amt = mass / 1000.0 if f["unit"] in ("tonne",) else mass * 0.00110231
        ln = S.calc_factor_line(s3, d, int(f["category"]), r["factor_id"], amt, f["unit"], gwp_version, "End of life")
        return PCFLine("End of life (Category 12)", ln.activity, ln.co2e_kg, AVG, ln.source, ln.source_url, ln.factor_note)

    run("materials", inp.get("materials"), mat)
    run("making", inp.get("making"), make)
    run("freight", inp.get("freight"), freight)
    run("waste", inp.get("waste"), waste)
    run("use", inp.get("use"), use)
    run("eol", inp.get("eol"), eol)
    return res


def category_rows(res: PCFResult, units_sold: float, source_note: str) -> list:
    """Scope 3 user rows for Cat 11 and 12: footprint per unit x units sold in the year."""
    pu = res.per_unit()
    rows = []
    for stage, cat in (("Use (Category 11)", 11), ("End of life (Category 12)", 12)):
        if pu[stage] > 0 and units_sold > 0:
            rows.append({"category": cat, "label": "Product footprint", "activity": stage, "amount": units_sold, "unit": "unit sold",
                         "kg_co2e_per_unit": pu[stage], "source_note": source_note, "method": "user-data", "dq": 3})
    return rows
