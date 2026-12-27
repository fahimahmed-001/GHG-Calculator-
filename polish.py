"""Visual extras: story card PNG, empty state, progress badges, results table, hero variants.
No calculation logic here. Everything shown is built from numbers the engine already produced."""
from __future__ import annotations

import html
import io

from PIL import Image, ImageDraw, ImageFont

_REG = ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "Arial.ttf"]
_BOLD = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "DejaVuSans-Bold.ttf",
         "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", "Arial Bold.ttf"]


def _font(size: int, bold: bool = False):
    for p in (_BOLD if bold else _REG):
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size)
    except TypeError:
        return ImageFont.load_default()


def _fit(draw, text, size, max_w, bold=False):
    """Shrink the font until the text fits the width."""
    while size > 16:
        f = _font(size, bold)
        if draw.textlength(text, font=f) <= max_w:
            return f
        size -= 2
    return _font(16, bold)


def story_card_png(name: str, year: int, country: str, gwp: str, s1_t: float, s2_t: float, cars: float) -> bytes:
    """1200 x 630 shareable card (LinkedIn size). Total = Scope 1 + Scope 2 location-based."""
    W, H = 1200, 630
    total = s1_t + s2_t
    base = Image.new("RGBA", (W, H), "#0f2b24")
    d = ImageDraw.Draw(base)
    d.rectangle([0, 0, 14, H], fill="#39ff9a")
    d.text((70, 60), f"MY CARBON FOOTPRINT  {year}", font=_font(26, True), fill="#7fd8b0")
    big = f"{total:,.1f} t CO2e" if total >= 1 else f"{total:,.3f} t CO2e"
    d.text((70, 120), big, font=_fit(d, big, 104, 640, True), fill="#ffffff")
    if cars > 0:
        eq = f"= about {cars:,.0f} car{'s' if round(cars) != 1 else ''} driven for a year"
        d.text((70, 262), eq, font=_fit(d, eq, 36, 640), fill="#d6f5e6")
    nm = name.strip() or "My organisation"
    d.text((70, 380), nm, font=_fit(d, nm, 48, 640, True), fill="#ffffff")
    sub = f"{country}  |  Scope 1 and 2  |  GHG Protocol  |  {gwp}"
    d.text((70, 448), sub, font=_fit(d, sub, 26, 640), fill="#7fd8b0")
    d.text((70, 540), "Estimate. Not assured or verified.", font=_font(22), fill="#5DCAA5")
    d.text((70, 574), "calculate-ghg.streamlit.app", font=_font(22, True), fill="#39ff9a")

    # donut drawn 4x larger, then shrunk for smooth edges
    S, R, r = 4, 170, 105
    layer = Image.new("RGBA", (2 * R * S, 2 * R * S), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    box = [0, 0, 2 * R * S - 1, 2 * R * S - 1]
    if total > 0:
        p1 = s1_t / total
        if p1 >= 0.9999:
            ld.ellipse(box, fill="#E24B4A")
        elif p1 <= 0.0001:
            ld.ellipse(box, fill="#39ff9a")
        else:
            ld.pieslice(box, -90, -90 + 360 * p1, fill="#E24B4A")
            ld.pieslice(box, -90 + 360 * p1, 270, fill="#39ff9a")
    else:
        ld.ellipse(box, fill="#16463a")
    c = R * S
    ld.ellipse([c - r * S, c - r * S, c + r * S, c + r * S], fill=(0, 0, 0, 0))
    layer = layer.resize((2 * R, 2 * R), Image.LANCZOS)
    cx, cy = 900, 270
    base.alpha_composite(layer, (cx - R, cy - R))
    d = ImageDraw.Draw(base)
    f = _font(30, True)
    t = f"{total:,.1f} t" if total >= 1 else f"{total:,.2f} t"
    d.text((cx, cy), t, font=f, fill="#ffffff", anchor="mm")
    for i, (lab, val, col) in enumerate((("Scope 1", s1_t, "#E24B4A"), ("Scope 2", s2_t, "#39ff9a"))):
        y = 500 + i * 44
        d.ellipse([740, y + 4, 762, y + 26], fill=col)
        d.text((776, y), f"{lab}: {val:,.1f} t" if val >= 1 else f"{lab}: {val:,.3f} t", font=_font(28), fill="#d6f5e6")
    out = io.BytesIO()
    base.convert("RGB").save(out, format="PNG")
    return out.getvalue()


# ----------------------------------------------------------------- empty state
SEEDLING = ('<svg width="150" height="96" viewBox="0 0 140 90" role="img" aria-label="A small seedling">'
            '<ellipse cx="70" cy="80" rx="40" ry="6" fill="#b3b3b3" opacity=".35"/>'
            '<rect x="52" y="58" width="36" height="22" rx="4" fill="#d85a30"/>'
            '<path d="M70 58 V30" stroke="#3b6d11" stroke-width="3" fill="none"/>'
            '<path d="M70 40 C50 40 46 24 46 24 C64 22 70 34 70 40Z" fill="#639922"/>'
            '<path d="M70 32 C90 32 96 14 96 14 C76 12 70 26 70 32Z" fill="#97c459"/></svg>')


def empty_state_html(title: str, text: str) -> str:
    return (f'<div class="empty">{SEEDLING}<div class="et">{html.escape(title)}</div>'
            f'<div class="ex">{html.escape(text)}</div></div>')


# ----------------------------------------------------------------- badges
def badges(inv, has_target: bool, has_sites: bool) -> list[tuple[str, str, bool]]:
    """(label, material icon, earned). Earned only from what the user really entered or did."""
    types = {l.line_type for l in inv.lines}
    return [
        ("First calculation", "rocket_launch", bool(inv.lines)),
        ("Fuel added", "local_fire_department", "scope1_stationary" in types),
        ("Vehicles added", "directions_car", "scope1_mobile" in types),
        ("Leaks added", "ac_unit", "scope1_fugitive" in types),
        ("Electricity added", "bolt", "scope2_location" in types),
        ("Heat or steam added", "whatshot", "scope2_steam" in types),
        ("Target tracked", "flag", has_target),
        ("Many sites", "factory", has_sites),
    ]


def badges_html(items) -> str:
    cells = []
    for label, icon, on in items:
        cls = "bd on" if on else "bd off"
        cells.append(f'<div class="{cls}"><span class="material-symbols-rounded bi">{icon if on else "lock"}</span>'
                     f'<div>{html.escape(label)}</div></div>')
    n = sum(1 for _, _, on in items if on)
    return f'<div class="bdrow">{"".join(cells)}</div><div class="bdn">{n} of {len(items)} badges earned</div>'


# ----------------------------------------------------------------- results table
_UNIT_GROUPS = [
    ("en", ("kwh", "mwh", "gwh", "gj", "mj", "mmbtu", "therm", "btu")),
    ("vol", ("l", "litre", "liter", "gal", "m3", "scf", "ccf", "bbl", "kl", "ft3")),
    ("mass", ("kg", "t", "tonne", "lb", "short ton", "g")),
    ("dist", ("mile", "km", "miles")),
]


def unit_class(unit: str) -> str:
    u = (unit or "").strip().lower()
    for cls, keys in _UNIT_GROUPS:
        if u in keys or any(u.startswith(k + " ") for k in keys):
            return cls
    return "oth"


def results_table_html(rows: list[dict]) -> str:
    """rows: scope, activity, label, amount, unit, co2e_t, factor, source, standards. Sticky header, share bars, unit pills."""
    tot = sum(max(r["co2e_t"], 0) for r in rows if r["scope"] != "Scope 2 market-based") or 1.0
    out = ['<div class="rtwrap"><table class="rt"><thead><tr><th>Scope</th><th>Activity</th><th>Amount</th><th>t CO2e</th>'
           '<th>Share</th><th>Factor and source</th></tr></thead><tbody>']
    for r in rows:
        share = 0.0 if r["scope"] == "Scope 2 market-based" else max(r["co2e_t"], 0) / tot * 100
        sc = "s1" if r["scope"] == "Scope 1" else ("s2" if r["scope"].startswith("Scope 2") else "so")
        name = html.escape(str(r["activity"])) + (f'<br><span class="sm">{html.escape(str(r["label"]))}</span>' if r["label"] else "")
        amt = "" if r["amount"] is None else f'{r["amount"]:,.2f} '
        bar = f'<div class="pb"><div class="{sc}" style="width:{min(share, 100):.0f}%"></div></div><span class="sm">{share:.0f}%</span>' \
            if r["scope"] != "Scope 2 market-based" else '<span class="sm">market-based</span>'
        out.append(f'<tr><td><span class="sp {sc}">{html.escape(r["scope"])}</span></td><td>{name}</td>'
                   f'<td>{amt}<span class="up {unit_class(r["unit"])}">{html.escape(str(r["unit"] or ""))}</span></td>'
                   f'<td class="num">{r["co2e_t"]:,.4f}</td><td class="shr">{bar}</td>'
                   f'<td class="sm">{html.escape(str(r["factor"]))}<br>{html.escape(str(r["source"]))}</td></tr>')
    out.append("</tbody></table></div>")
    return "".join(out)


# ----------------------------------------------------------------- hero variants
def hero_variant(hero: str, night: bool) -> str:
    """Add motion classes (sun pulse, twinkling stars) and an optional night look to the banner."""
    h = hero.replace('<circle cx="1110" cy="68" r="66" fill="#ffe27a" opacity=".22"/>',
                     '<circle class="sunp" cx="1110" cy="68" r="66" fill="#ffe27a" opacity=".22"/>')
    if not night:
        return h
    h = (h.replace('stop-color="#0b4a2d"', 'stop-color="#070d24"').replace('stop-color="#2aa876"', 'stop-color="#1a5c4a"')
          .replace('stop-color="#fff6b0"', 'stop-color="#ffffff"').replace('stop-color="#ffd54a"', 'stop-color="#cfd8f0"')
          .replace('fill="#ffe27a" opacity=".22"', 'fill="#cfd8f0" opacity=".16"')
          .replace('<g class="cloud" fill="#ffffff" opacity=".3">', '<g class="cloud" fill="#9fb0d8" opacity=".25">')
          .replace('<g class="cloud" fill="#ffffff" opacity=".22">', '<g class="cloud" fill="#9fb0d8" opacity=".18">'))
    stars = "".join(f'<circle class="star" style="animation-delay:{(i * 0.37) % 2.4:.2f}s" cx="{x}" cy="{y}" r="{r}" fill="#ffffff"/>'
                    for i, (x, y, r) in enumerate([(60, 40, 1.6), (150, 90, 1.2), (260, 30, 1.8), (380, 70, 1.2), (480, 25, 1.5),
                                                   (600, 60, 1.3), (700, 30, 1.7), (900, 40, 1.4), (1010, 100, 1.2), (1170, 150, 1.5),
                                                   (330, 130, 1.2), (560, 120, 1.4)]))
    return h.replace('<path d="M0 215 Q220', stars + '<path d="M0 215 Q220', 1)


def sankey_svg(items, total_label="Scope 3") -> str:
    """Flow picture: one block on the left splits into one band per category on the right.
    items: list of (label, value) with value > 0, already sorted. Drawn as SVG with simple curves."""
    from html import escape
    items = [(str(a), float(b)) for a, b in items if b and b > 0]
    if not items:
        return ""
    total = sum(v for _, v in items)
    W, H, pad, gap = 760, max(260, 34 * len(items) + 40), 20, 8
    inner = H - 2 * pad - gap * (len(items) - 1)
    colors = ["#1f9d55", "#2fb36b", "#46c37d", "#0f7a45", "#5fd08f", "#14804a", "#7bdba2", "#0b6a3b", "#8fe3b0", "#198a52"]
    x0, x1, bw = 150, 360, 16
    parts = [f'<svg viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="Scope 3 flow by category" xmlns="http://www.w3.org/2000/svg">']
    left_h = H - 2 * pad
    y_left, y_right = pad, pad
    parts.append(f'<rect x="{x0 - bw}" y="{pad}" width="{bw}" height="{left_h}" rx="3" fill="#0b4a2d"/>')
    parts.append(f'<text x="{x0 - bw - 8}" y="{H / 2}" text-anchor="end" font-size="13" fill="#0b4a2d" font-weight="600">{escape(total_label)}</text>')
    for i, (lab, v) in enumerate(items):
        hl = left_h * v / total
        hr = inner * v / total
        c = colors[i % len(colors)]
        a, b = y_left, y_right
        mx = (x0 + x1) / 2
        d = (f"M{x0},{a:.1f} C{mx},{a:.1f} {mx},{b:.1f} {x1},{b:.1f} L{x1},{b + hr:.1f} "
             f"C{mx},{b + hr:.1f} {mx},{a + hl:.1f} {x0},{a + hl:.1f} Z")
        parts.append(f'<path d="{d}" fill="{c}" opacity="0.55"/>')
        parts.append(f'<rect x="{x1}" y="{b:.1f}" width="{bw}" height="{max(hr, 1):.1f}" fill="{c}"/>')
        parts.append(f'<text x="{x1 + bw + 8}" y="{b + hr / 2 + 4:.1f}" font-size="12" fill="#1b2a22">{escape(lab)} ({v / total:.0%})</text>')
        y_left += hl
        y_right += hr + gap
    parts.append("</svg>")
    return "".join(parts)
