"""Scope 3 target tracker: SBTi 40% and 67% tests, base-year like-for-like comparison, and a straight-line path.
Targets and thresholds the user sets are the user's own. The two SBTi numbers (40% and 67%) are from the SBTi near-term criteria (V1 net-zero standard C4/C6);
a Corporate Net-Zero Standard V2 is in consultation and may change them."""
from __future__ import annotations

SBTI_SHARE_TEST = 40.0     # Scope 3 target needed if Scope 3 is at least this % of Scope 1+2+3
SBTI_COVERAGE = 67.0       # near-term Scope 3 targets must cover at least this % of Scope 3


def sbti_tests(s1_t: float, s2_t: float, s3_t: float, by_cat_t: dict, boundary_cats: list, uncalculated_cats: list | None = None) -> dict:
    total = s1_t + s2_t + s3_t
    share = 100 * s3_t / total if total > 0 else None
    covered_t = sum(by_cat_t.get(c, 0.0) for c in boundary_cats)
    coverage = 100 * covered_t / s3_t if s3_t > 0 else None
    need = share is not None and share >= SBTI_SHARE_TEST
    out = {"share_pct": share, "target_needed": need, "coverage_pct": coverage, "coverage_ok": (coverage is not None and coverage >= SBTI_COVERAGE),
           "covered_t": covered_t, "notes": []}
    if share is None:
        out["notes"].append("No emissions yet.")
    elif not need:
        out["notes"].append(f"Scope 3 is {share:.0f}% of the total, below {SBTI_SHARE_TEST:.0f}%: a Scope 3 target is not required (it is still encouraged).")
    else:
        out["notes"].append(f"Scope 3 is {share:.0f}% of the total, at or above {SBTI_SHARE_TEST:.0f}%: a Scope 3 target is needed.")
        if coverage is not None:
            out["notes"].append(f"Your chosen categories cover {coverage:.0f}% of Scope 3 (needs {SBTI_COVERAGE:.0f}% or more): " + ("met." if coverage >= SBTI_COVERAGE else "not met."))
    if uncalculated_cats:
        out["notes"].append("Categories " + ", ".join(str(c) for c in uncalculated_cats) + " are not calculated, so the coverage % may look better than it is.")
    return out


def like_for_like(by_cat_now: dict, base_cats: list) -> dict:
    """Current total restricted to the categories that were in the base year, and what lies outside."""
    inside = sum(by_cat_now.get(c, 0.0) for c in base_cats)
    outside = sum(v for c, v in by_cat_now.items() if c not in base_cats)
    total = inside + outside
    return {"like_for_like_t": inside, "new_categories_t": outside, "new_share_pct": 100 * outside / total if total > 0 else 0.0,
            "new_cats": sorted(c for c, v in by_cat_now.items() if c not in base_cats and v > 0)}


def recalc_flag(base_total: float, new_cats_t: float, threshold_pct: float, other_trigger: bool) -> tuple:
    """Return (needs_recalc, reason). The threshold is the user's own policy."""
    if other_trigger:
        return True, "You marked a method, factor or boundary change. Recalculate the base year on the same basis."
    if base_total > 0 and 100 * new_cats_t / base_total >= threshold_pct:
        return True, f"Categories added since the base year are {100 * new_cats_t / base_total:.1f}% of the base-year total, at or above your {threshold_pct:g}% threshold."
    return False, "No recalculation trigger found."


def linear_path(base_year: int, base_t: float, target_year: int, cut_pct: float, years: list) -> list:
    """Straight line from the base year to the target year (target = base x (1 - cut%))."""
    tgt = base_t * (1 - cut_pct / 100.0)
    out = []
    for y in years:
        if target_year == base_year:
            v = tgt
        else:
            v = base_t + (tgt - base_t) * (y - base_year) / (target_year - base_year)
        out.append({"year": y, "path_t": v})
    return out
