"""Build every SVG in assets/ and README.md from profile.json + data/stats.json.

Run:  python scripts/build.py      (needs: pip install fonttools brotli)
Fonts are subset to the characters each SVG uses and embedded, so GitHub shows them exactly.
"""
import base64
import io
import json
import math
import re
from datetime import date
from html import escape, unescape
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
P = json.loads((ROOT / "profile.json").read_text())
ICONS = json.loads((ROOT / "scripts" / "icons.json").read_text())
STATS_FILE = ROOT / "data" / "stats.json"
S = json.loads(STATS_FILE.read_text()) if STATS_FILE.exists() else {}

# Newspaper graphics desk: white or deep slate, ink, one red leading, slate supporting.
THEMES = {
    "light": dict(panel="#e3ecf0", ground="#ffffff", ink="#121212", mute="#4b5a63", rule="#c3d1d8",
                  red="#e3120b", slate="#2e6f8e", slate2="#8fb3c5", empty="#d3e0e6"),
    "dark": dict(panel="#14222a", ground="#10191e", ink="#e9eef1", mute="#9eb0ba", rule="#2b3c46",
                 red="#ff5244", slate="#6fb2d2", slate2="#3f6b80", empty="#1e3039"),
}

FONTS = {
    "serif": [("Source Serif 4", 600, "source-serif-4-latin-600-normal.woff2")],
    "sans": [("Inter", 400, "inter-latin-400-normal.woff2"), ("Inter", 600, "inter-latin-600-normal.woff2")],
}
STACK = {"serif": "'Source Serif 4',Georgia,'Times New Roman',serif",
         "sans": "Inter,-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"}
_cache = {}


def font_face(fam, weight, file, chars):
    key = (file, chars)
    if key not in _cache:
        f = TTFont(ROOT / "fonts" / file)
        opts = subset.Options()
        opts.flavor = "woff2"
        opts.layout_features = ["kern", "liga", "tnum"]
        sub = subset.Subsetter(opts)
        sub.populate(text=chars)
        sub.subset(f)
        buf = io.BytesIO()
        f.flavor = "woff2"
        f.save(buf)
        _cache[key] = base64.b64encode(buf.getvalue()).decode()
    return f"@font-face{{font-family:'{fam}';font-weight:{weight};src:url(data:font/woff2;base64,{_cache[key]}) format('woff2')}}"


def used_chars(body, cls):
    out = set()
    for m in re.finditer(r'<text[^>]*class="[^"]*\b' + cls + r'\b[^"]*"[^>]*>(.*?)</text>', body, re.S):
        out |= set(unescape(re.sub(r"<[^>]+>", "", m.group(1))))
    return "".join(sorted(out | set(" ")))


def tw(text, size, serif=False):
    """Approximate rendered width for Inter / Source Serif 4."""
    narrow, wide = set("iljtf.,:;'!|()[] "), set("mwMW@%")
    caps = sum(1 for ch in text if ch.isupper() or ch.isdigit())
    n = sum(1 for ch in text if ch in narrow)
    w = sum(1 for ch in text if ch in wide)
    base = len(text) - n - w - caps
    return size * (base * .55 + caps * .66 + n * .3 + w * .85) * (.97 if serif else 1)


def svg(w, h, t, body):
    faces = "".join(font_face(fam, wt, f, used_chars(body, cls))
                    for cls, lst in FONTS.items() if re.search(r'class="[^"]*\b' + cls + r'\b', body)
                    for fam, wt, f in lst)
    css = f"""{faces}
.serif{{font-family:{STACK['serif']};font-weight:600}} .sans{{font-family:{STACK['sans']}}}
.ink{{fill:{t['ink']}}} .mute{{fill:{t['mute']}}} .red{{fill:{t['red']}}} .slate{{fill:{t['slate']}}}
.b{{font-weight:600}} .num{{font-variant-numeric:tabular-nums}}
@keyframes draw{{to{{stroke-dashoffset:0}}}}
.draw{{stroke-dasharray:1;stroke-dashoffset:1;animation:draw 1.8s cubic-bezier(.6,0,.2,1) forwards}}
@keyframes fade{{to{{opacity:1}}}}
.fade{{opacity:0;animation:fade .8s ease forwards}}
@keyframes growx{{from{{transform:scaleX(0)}}to{{transform:scaleX(1)}}}}
.growx{{transform-box:fill-box;transform-origin:left;animation:growx 1.4s cubic-bezier(.6,0,.2,1) both}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important;opacity:1!important;stroke-dashoffset:0!important;transform:none!important}}}}"""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none">'
            f'<style>{css}</style>{body}</svg>\n')


def d(sec):
    return f'style="animation-delay:{sec:.2f}s"'


def text(x, y, s, size, cls, anchor=None, extra=""):
    a = f' text-anchor="{anchor}"' if anchor else ""
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" class="{cls}"{a}{extra}>{escape(s)}</text>'


def write(name, theme, content):
    path = ASSETS / f"{name}-{theme}.svg"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def fmt(n):
    return "–" if n is None else f"{n:,}"


def days(n):
    return "–" if n is None else f"{n} day" + ("" if n == 1 else "s")


def short_lang(name):
    return {"Jupyter Notebook": "Jupyter"}.get(name, name)


# ---------------------------------------------------------------- header
def header(t):
    w, h = 840, 214
    b = [f'<rect x="0" y="0" width="34" height="9" fill="{t["red"]}"/>',
         text(0, 92, P["name"], 58, "serif ink", extra=' letter-spacing="-1.2"')]
    for i, line in enumerate(P["standfirst"]):
        b.append(text(1, 136 + i * 26, line, 18, "sans " + ("ink" if i else "mute")))

    # key figures sidebar, set like a newspaper fact box
    x0, x1 = 520, 840
    b.append(f'<path d="M{x0} 1 H{x1}" stroke="{t["ink"]}" stroke-width="2"/>')
    b.append(text(x0, 26, P["key_title"], 13, "sans ink b"))
    for i, (num, l1, l2) in enumerate(P["key_figures"]):
        y = 44 + i * 56
        b.append(f'<path d="M{x0} {y:.1f} H{x1}" stroke="{t["rule"]}"/>')
        b.append(text(x0, y + 37, num, 30, "serif ink num"))
        b.append(text(x0 + 128, y + 23, l1, 13, "sans mute"))
        b.append(text(x0 + 128, y + 41, l2, 13, "sans mute"))
    return svg(w, h, t, "".join(b))


# ---------------------------------------------------------------- link pills
def icon_glyph(kind, t, x, y):
    c = t["ink"]
    if kind == "linkedin":
        return (f'<rect x="{x}" y="{y}" width="16" height="16" rx="3" fill="{c}"/>'
                f'<path d="M{x+4} {y+7} V{y+12.5} M{x+7.5} {y+12.5} V{y+7} M{x+7.5} {y+9.3} Q{x+8.5} {y+6.8} {x+10.3} {y+6.8} Q{x+12.3} {y+6.8} {x+12.3} {y+9.3} V{y+12.5}" '
                f'stroke="{t["ground"]}" stroke-width="1.7" stroke-linecap="round"/><circle cx="{x+4}" cy="{y+4.3}" r="1.15" fill="{t["ground"]}"/>')
    if kind == "mail":
        return (f'<rect x="{x}" y="{y+2}" width="16" height="12" rx="2" stroke="{c}" stroke-width="1.5"/>'
                f'<path d="M{x+1} {y+3.5} L{x+8} {y+9} L{x+15} {y+3.5}" stroke="{c}" stroke-width="1.5" stroke-linejoin="round"/>')
    pts = []
    for i in range(10):
        r = 8 if i % 2 == 0 else 3.6
        a = -math.pi / 2 + i * math.pi / 5
        pts.append(f"{x+8+r*math.cos(a):.2f},{y+8.6+r*math.sin(a):.2f}")
    return f'<polygon points="{" ".join(pts)}" fill="{t["red"]}"/>'


def link_pill(link, t):
    label = link["label"]
    w, h = int(tw(label, 13.5) + 56), 36
    b = [f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="4" fill="{t["panel"]}"/>',
         icon_glyph(link["icon"], t, 15, 10), text(41, 23, label, 13.5, "sans ink")]
    return svg(w, h, t, "".join(b))


# ---------------------------------------------------------------- card charts (box x 262..388, y 22..98)
def chart(kind, t, x0=262, y0=24, x1=388, y1=98):
    red, sl, mute, rule = t["red"], t["slate"], t["mute"], t["rule"]
    axis = f'<path d="M{x0} {y0} V{y1} H{x1}" stroke="{mute}" stroke-opacity=".55"/>'
    b = []
    if kind == "roc":
        b.append(axis)
        b.append(f'<path d="M{x0} {y1} L{x1} {y0}" stroke="{mute}" stroke-dasharray="3 3" stroke-opacity=".7"/>')
        curve = f"M{x0} {y1} C{x0+3} {y0+20} {x0+22} {y0+5} {x1} {y0}"
        b.append(f'<path d="{curve} V{y1} Z" fill="{red}" fill-opacity=".1" class="fade" {d(1.6)}/>')
        b.append(f'<path d="{curve}" stroke="{red}" stroke-width="2.2" stroke-linecap="round" pathLength="1" class="draw" {d(.3)}/>')
        b.append(text(x1, y1 - 8, "chance", 11, "sans mute", "end"))
    elif kind == "harmonize":
        mid = x0 + (x1 - x0) * .52
        lvl = y1 - 14
        early = f"M{x0} {lvl} L{x0+14} {lvl-3} L{x0+28} {lvl+1} L{x0+44} {lvl-2} L{mid:.1f} {lvl}"
        b.append(f'<path d="M{x0} {y1} H{x1}" stroke="{mute}" stroke-opacity=".55"/>')
        b.append(f'<path d="M{mid:.1f} {y0} V{y1}" stroke="{mute}" stroke-dasharray="2 3"/>')
        raw = early + f" L{mid:.1f} {y0+8} L{mid+14:.1f} {y0+5} L{mid+30:.1f} {y0+10} L{mid+46:.1f} {y0+6} L{x1} {y0+8}"
        b.append(f'<path d="{raw}" stroke="{sl}" stroke-width="1.6" stroke-linejoin="round" pathLength="1" class="draw" {d(.2)}/>')
        good = early + f" L{mid+14:.1f} {lvl-2} L{mid+30:.1f} {lvl+1} L{mid+46:.1f} {lvl-3} L{x1} {lvl-1}"
        b.append(f'<path d="{good}" stroke="{red}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round" pathLength="1" class="draw" {d(1.2)}/>')
        b.append(text(x1, y0 + 24, "raw", 11, "sans slate", "end"))
        b.append(text(x0, lvl - 9, "harmonized", 11, "sans red"))
        b.append(text(mid, y1 + 13, "2012", 11, "sans mute", "middle"))
    elif kind == "doc":
        px, py = 300, y0 - 2
        b.append(f'<rect x="{px+8}" y="{py}" width="54" height="70" rx="3" stroke="{mute}" stroke-opacity=".45"/>')
        b.append(f'<rect x="{px+.5}" y="{py+6.5}" width="54" height="70" rx="3" fill="{t["ground"]}" stroke="{mute}" stroke-opacity=".8"/>')
        for i, ww in enumerate([34, 24, 38, 20, 30, 26]):
            b.append(f'<rect x="{px+8}" y="{py+16+i*9}" width="{ww}" height="3" rx="1.5" fill="{mute}" fill-opacity=".6"/>')
        b.append(f'<rect x="{px+4}" y="{py+39}" width="34" height="11" rx="1.5" stroke="{red}" stroke-width="1.6" fill="{red}" fill-opacity=".12" class="fade" {d(2.1)}/>')
        b.append(f'<rect x="{px-2}" y="{py+8}" width="59" height="2" fill="{sl}">'
                 f'<animate attributeName="y" values="{py+8};{py+72};{py+8};{py+44}" keyTimes="0;.45;.8;1" dur="2.4s" begin=".3s" fill="freeze"/>'
                 f'<animate attributeName="opacity" values="1;1;0" keyTimes="0;.9;1" dur="2.6s" begin=".3s" fill="freeze"/></rect>')
    elif kind == "matrix":
        cw, chh, gx, gy = 40, 28, 300, y0 + 8
        vals = [["3, 3", "0, 5"], ["5, 0", "1, 1"]]
        for r in range(2):
            for c in range(2):
                x, y = gx + c * cw, gy + r * chh
                hit = (r, c) == (1, 1)
                b.append(f'<rect x="{x+.5}" y="{y+.5}" width="{cw-1}" height="{chh-1}" fill="{t["ground"]}" stroke="{rule}"/>')
                if hit:
                    b.append(f'<rect x="{x+1}" y="{y+1}" width="{cw-2}" height="{chh-2}" stroke="{red}" stroke-width="2" fill="{red}" fill-opacity=".12" class="fade" {d(1)}/>')
                b.append(text(x + cw / 2, y + 18.5, vals[r][c], 12, "sans num " + ("ink b" if hit else "mute"), "middle"))
        b.append(text(gx - 8, gy + 18.5, "A", 11, "sans mute", "end"))
        b.append(text(gx - 8, gy + chh + 18.5, "B", 11, "sans mute", "end"))
    elif kind == "bars":
        base = y1
        for i, (hs, hf) in enumerate([(56, 46), (20, 40), (50, 44), (24, 41)]):
            x = 290 + i * 22 + (12 if i > 1 else 0)
            col = sl if i % 2 == 0 else red
            b.append(f'<rect x="{x}" y="{base-hf}" width="16" height="{hf}" fill="{col}">'
                     f'<animate attributeName="height" values="{hs};{hf}" dur="1.4s" begin=".4s" fill="freeze" calcMode="spline" keySplines=".6 0 .2 1"/>'
                     f'<animate attributeName="y" values="{base-hs};{base-hf}" dur="1.4s" begin=".4s" fill="freeze" calcMode="spline" keySplines=".6 0 .2 1"/></rect>')
        b.append(f'<path d="M282 {base+.5} H{x1}" stroke="{mute}" stroke-opacity=".6"/>')
        b.append(f'<path d="M282 {base-37} H{x1}" stroke="{t["ink"]}" stroke-dasharray="3 3" class="fade" {d(1.6)}/>')
        b.append(text(282, base - 33.5, "80%", 11, "sans ink", "end"))
    return "".join(b)


def project_card(c, t, w=410):
    h = 168
    dx = w - 410
    b = [f'<rect width="{w}" height="{h}" rx="4" fill="{t["panel"]}"/>',
         text(22, 42, c["title"], 22, "serif ink")]
    y = 64
    if c.get("badge"):
        b.append(text(22, y, c["badge"], 12.5, "sans red b"))
        y += 22
    for i, line in enumerate(c["desc"]):
        b.append(text(22, y + i * 19, line, 13.5, "sans ink"))
    b.append(text(22, 150, c["tags"], 12, "sans mute"))
    b.append(f'<g transform="translate({dx} 0)">' + chart(c["motif"], t) + '</g>')
    val, lab = c["metric"]
    b.append(text(388 + dx, 133, val, 22, "serif ink num", "end"))
    b.append(text(388 + dx, 150, lab, 11.5, "sans mute", "end"))
    return svg(w, h, t, "".join(b))


# ---------------------------------------------------------------- elsewhere
def elsewhere_strip(t):
    w, h = 840, 150
    E = P["elsewhere"]["items"]
    b = [f'<rect width="{w}" height="{h}" rx="4" fill="{t["panel"]}"/>']
    colw = w / len(E)
    for i, it in enumerate(E):
        x0 = i * colw
        if i:
            b.append(f'<path d="M{x0:.1f} 22 V{h-22}" stroke="{t["rule"]}"/>')
        mx, my = x0 + 24, 22
        if it["motif"] == "elo":
            pts = [(0, 30), (9, 26), (18, 28), (27, 18), (36, 21), (45, 10), (54, 3)]
            dd = "M" + " L".join(f"{mx+a} {my+c}" for a, c in pts)
            b.append(f'<path d="M{mx} {my+34.5} H{mx+56}" stroke="{t["mute"]}" stroke-opacity=".6"/>')
            b.append(f'<path d="{dd}" stroke="{t["red"]}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round" pathLength="1" class="draw" {d(.2)}/>')
        elif it["motif"] == "knight":
            sq = 11.5
            for r in range(3):
                for c in range(4):
                    fill = t["slate2"] if (r + c) % 2 == 0 else t["ground"]
                    b.append(f'<rect x="{mx+c*sq}" y="{my+r*sq}" width="{sq}" height="{sq}" fill="{fill}"/>')
            b.append(f'<circle cx="{mx+sq/2}" cy="{my+2.5*sq}" r="3.6" fill="{t["ink"]}"/>')
            b.append(f'<path d="M{mx+sq/2} {my+2.5*sq} V{my+sq/2} H{mx+1.5*sq}" stroke="{t["red"]}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round" pathLength="1" class="draw" {d(.4)}/>')
            b.append(f'<rect x="{mx+sq+1.5}" y="{my+1.5}" width="{sq-3}" height="{sq-3}" stroke="{t["red"]}" stroke-width="1.8" class="fade" {d(1.9)}/>')
        else:
            for k, (ind, ww) in enumerate([(0, 30), (10, 34), (10, 22), (0, 14)]):
                col = t["red"] if k == 1 else t["mute"]
                b.append(f'<rect x="{mx+ind}" y="{my+3+k*9}" width="{ww}" height="3.4" rx="1.7" fill="{col}" fill-opacity="{1 if k == 1 else .6}" class="growx" {d(.6+k*.15)}/>')
        tx = x0 + 24
        b.append(text(tx, my + 70, it["title"], 18, "serif ink"))
        for k, line in enumerate(it["detail"]):
            b.append(text(tx, my + 92 + k * 18, line, 13, "sans mute"))
    return svg(w, h, t, "".join(b))


# ---------------------------------------------------------------- activity
def levels(cal):
    counts = sorted(c for _, c in cal if c > 0)
    if not counts:
        return lambda c: 0
    q = [counts[max(int(len(counts) * f) - 1, 0)] for f in (.25, .5, .75)]
    return lambda c: 0 if c == 0 else 1 if c <= q[0] else 2 if c <= q[1] else 3 if c <= q[2] else 4


def stats_card(t):
    w, h = 840, 268
    b = [f'<rect width="{w}" height="{h}" rx="4" fill="{t["panel"]}"/>']
    total = S.get("contributions")
    title = f"{total:,} contributions in the past year" if total is not None else "Contributions in the past year"
    b.append(text(26, 44, title, 22, "serif ink"))
    figs = [(fmt(S.get("public_repos")), "public repositories"), (fmt(S.get("stars")), "stars earned"),
            (fmt(S.get("followers")), "followers"),
            (days(S.get("longest_streak")), "longest streak"), (days(S.get("current_streak")), "current streak")]
    for i, (v, lab) in enumerate(figs):
        x = 26 + i * 160
        b.append(text(x, 88, v, 22, "serif ink num"))
        b.append(text(x, 106, lab, 12.5, "sans mute"))

    cal = S.get("calendar") or []
    lv = levels(cal)
    fills = [t["empty"], t["red"], t["red"], t["red"], t["red"]]
    ops = [1, .3, .55, .8, 1]
    cell, gap, ox, oy = 11, 3, 26, 150
    if cal:
        first = date.fromisoformat(cal[0][0])
        cells = [None] * ((first.weekday() + 1) % 7) + cal
    else:
        cells = [None] * (53 * 7)
    seen, last_col = set(), -9
    for i, cday in enumerate(cells):
        col, row = divmod(i, 7)
        if col > 52:
            break
        if cday and int(cday[0][8:]) <= 7 and cday[0][:7] not in seen and col < 52 and col - last_col >= 3:
            seen.add(cday[0][:7])
            last_col = col
            b.append(text(ox + col * (cell + gap), oy - 9, date.fromisoformat(cday[0]).strftime("%b"), 11, "sans mute"))
        L = lv(cday[1]) if cday else 0
        tip = f'<title>{cday[0]}: {cday[1]}</title>' if cday else ""
        b.append(f'<rect x="{ox+col*(cell+gap)}" y="{oy+row*(cell+gap)}" width="{cell}" height="{cell}" rx="2" '
                 f'fill="{fills[L]}" fill-opacity="{ops[L]}">{tip}</rect>')
    lx = w - 26
    b.append(text(lx - 112, 44, "Less", 11, "sans mute", "end"))
    for k in range(5):
        b.append(f'<rect x="{lx-105+k*14}" y="35" width="11" height="11" rx="2" fill="{fills[k]}" fill-opacity="{ops[k]}"/>')
    b.append(text(lx, 44, "More", 11, "sans mute", "end"))
    return svg(w, h, t, "".join(b))


def langs_card(t):
    w, h = 840, 112
    langs = S.get("languages") or [["Python", 1]]
    total = sum(v for _, v in langs) or 1
    top = [l for l in langs[:5] if l[1] / total >= .01]
    rest = total - sum(v for _, v in top)
    if rest > 0:
        top = top + [["Other", rest]]
    pal = [t["red"], t["slate"], t["slate2"], t["mute"], t["rule"], t["empty"]]
    b = [f'<rect width="{w}" height="{h}" rx="4" fill="{t["panel"]}"/>',
         text(26, 36, "Languages by code size, public repositories", 13, "sans ink b"),
         f'<g class="growx" {d(.2)}>']
    x, full = 26.0, w - 52
    for i, (name, v) in enumerate(top):
        ww = full * v / total
        b.append(f'<rect x="{x:.2f}" y="50" width="{max(ww-2,1):.2f}" height="12" fill="{pal[i]}"/>')
        x += ww
    b.append('</g>')
    x = 26
    for i, (name, v) in enumerate(top):
        pct = f"{100*v/total:.0f}%" if v / total >= .01 else "<1%"
        nm = short_lang(name)
        b.append(f'<rect x="{x}" y="81" width="10" height="10" fill="{pal[i]}"/>')
        b.append(text(x + 16, 90, nm, 12.5, "sans ink"))
        b.append(text(x + 21 + tw(nm, 12.5), 90, pct, 12.5, "sans mute num"))
        x += 21 + tw(nm, 12.5) + tw(pct, 12.5) + 30
    return svg(w, h, t, "".join(b))


def stack_tile(key, t):
    ic = ICONS[key]
    s = 20 / 24
    b = [f'<title>{escape(ic["title"])}</title>',
         f'<rect width="40" height="40" rx="4" fill="{t["panel"]}"/>',
         f'<path transform="translate(10 10) scale({s:.4f})" d="{ic["path"]}" fill="{t["ink"]}"/>']
    return svg(40, 40, t, "".join(b))


# ---------------------------------------------------------------- README
def pic(name, alt, attrs=""):
    return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="assets/{name}-dark.svg">'
            f'<img alt="{escape(alt)}" src="assets/{name}-light.svg"{attrs}></picture>')


def readme():
    L = [pic("header", P["name"] + ". " + " ".join(P["standfirst"]), ' width="100%"'), ""]
    L.append("&nbsp;\n".join(f'<a href="{l["url"]}">{pic("link-" + l["id"], l["label"])}</a>' for l in P["links"]))
    for sec in P["sections"]:
        L += ["", "<br>", "", f'### {sec["title"]}', ""]
        cards = sec["cards"]
        for i in range(0, len(cards), 2):
            wid = "49%" if len(cards[i:i + 2]) == 2 else "100%"
            row = [f'<a href="{c["url"]}">{pic("card-" + c["id"], c["title"] + ": " + " ".join(c["desc"]), f" width=\"{wid}\"")}</a>' for c in cards[i:i + 2]]
            L += ["&nbsp;".join(row), ""]
    if P.get("elsewhere"):
        alt = "; ".join(it["title"] + ", " + " ".join(it["detail"]) for it in P["elsewhere"]["items"])
        L += ["<br>", "", f'### {P["elsewhere"]["title"]}', "", pic("elsewhere", alt, ' width="100%"'), ""]
    L += ["<br>", "", "### Activity", "",
          pic("stats", "GitHub activity", ' width="100%"'), "", pic("langs", "Languages", ' width="100%"'), "",
          "<br>", "", "### Stack", ""]
    L.append("&nbsp;\n".join(pic(f"stack/{k}", ICONS[k]["title"], f' title="{escape(ICONS[k]["title"])}" height="40"') for k in P["stack"]))
    L += ["", "<br>", "",
          '<sub>Redrawn every morning from my GitHub activity by <a href="scripts/build.py">scripts/build.py</a>.</sub>', ""]
    (ROOT / "README.md").write_text("\n".join(L))


def main():
    for name, t in THEMES.items():
        write("header", name, header(t))
        for l in P["links"]:
            write("link-" + l["id"], name, link_pill(l, t))
        for sec in P["sections"]:
            for i, c in enumerate(sec["cards"]):
                lone = i == len(sec["cards"]) - 1 and len(sec["cards"]) % 2
                write("card-" + c["id"], name, project_card({**c, "desc": c.get("desc_wide", c["desc"])} if lone else c, t, 840 if lone else 410))
        if P.get("elsewhere"):
            write("elsewhere", name, elsewhere_strip(t))
        write("stats", name, stats_card(t))
        write("langs", name, langs_card(t))
        for k in P["stack"]:
            write(f"stack/{k}", name, stack_tile(k, t))
    readme()
    print("built", sum(1 for _ in ASSETS.rglob("*.svg")), "svgs,",
          sum(p.stat().st_size for p in ASSETS.rglob("*.svg")) // 1024, "KB")


if __name__ == "__main__":
    main()
