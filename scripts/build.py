"""Build every SVG in assets/ and README.md from profile.json + data/stats.json.

Run:  python scripts/build.py
Nothing here needs a network connection; scripts/fetch_stats.py refreshes data/stats.json.
"""
import json
import math
import random
from datetime import date
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
P = json.loads((ROOT / "profile.json").read_text())
ICONS = json.loads((ROOT / "scripts" / "icons.json").read_text())
STATS_FILE = ROOT / "data" / "stats.json"
S = json.loads(STATS_FILE.read_text()) if STATS_FILE.exists() else {}

THEMES = {
    "dark": dict(card="#0f151c", border="#222c37", fg="#e6edf3", mute="#8d99a6", faint="#5a6774",
                 grid="#18212b", acc="#3ddc97", acc2="#f2b84b", glow="#3ddc9722",
                 pal=["#3ddc97", "#f2b84b", "#6cb6ff", "#b083f0", "#f47067", "#768390"]),
    "light": dict(card="#f8fafb", border="#d5dce3", fg="#111a22", mute="#57636f", faint="#8a96a3",
                  grid="#e9eef2", acc="#0f9d63", acc2="#b7791f", glow="#0f9d6318",
                  pal=["#0f9d63", "#c4861d", "#2f81f7", "#8250df", "#cf222e", "#6e7781"]),
}

SANS = '-apple-system,BlinkMacSystemFont,&quot;Segoe UI&quot;,&quot;Noto Sans&quot;,Helvetica,Arial,sans-serif'
MONO = 'ui-monospace,SFMono-Regular,&quot;SF Mono&quot;,Menlo,Consolas,&quot;Liberation Mono&quot;,monospace'


def tw(text, size, mono=False):
    """Rough text width; good enough to place pills and badges."""
    return len(text) * size * (0.61 if mono else 0.56)


def svg(w, h, t, body):
    css = f"""
.sans{{font-family:{SANS}}} .mono{{font-family:{MONO}}}
.fg{{fill:{t['fg']}}} .mute{{fill:{t['mute']}}} .faint{{fill:{t['faint']}}} .acc{{fill:{t['acc']}}} .acc2{{fill:{t['acc2']}}}
.card{{fill:{t['card']};stroke:{t['border']}}}
@keyframes up{{from{{opacity:0;transform:translateY(6px)}}to{{opacity:1;transform:none}}}}
.up{{opacity:0;animation:up .7s cubic-bezier(.2,.7,.2,1) forwards}}
@keyframes draw{{to{{stroke-dashoffset:0}}}}
.draw{{stroke-dasharray:1;stroke-dashoffset:1;animation:draw 1.8s cubic-bezier(.6,0,.2,1) forwards}}
@keyframes pop{{from{{opacity:0;transform:scale(.2)}}to{{opacity:1;transform:scale(1)}}}}
.pop{{opacity:0;transform-box:fill-box;transform-origin:center;animation:pop .45s ease-out forwards}}
@keyframes fade{{to{{opacity:1}}}}
.fade{{opacity:0;animation:fade .8s ease forwards}}
@keyframes growx{{from{{transform:scaleX(0)}}to{{transform:scaleX(1)}}}}
.growx{{transform-box:fill-box;transform-origin:left;animation:growx 1.4s cubic-bezier(.6,0,.2,1) both}}
@keyframes pulse{{0%,100%{{opacity:1}}50%{{opacity:.25}}}}
.pulse{{animation:pulse 2.4s ease-in-out infinite}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important;opacity:1!important;stroke-dashoffset:0!important;transform:none!important}}}}
"""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none">'
            f'<style>{css}</style>{body}</svg>\n')


def d(sec):
    return f'style="animation-delay:{sec:.2f}s"'


def write(name, theme, content):
    path = ASSETS / f"{name}-{theme}.svg"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


# ---------------------------------------------------------------- data helpers
def fmt(n):
    return "—" if n is None else f"{n:,}"


def panel_value(v):
    langs = S.get("languages") or []
    return (v.replace("{latest}", (S.get("latest_repo") or "veritas").lower())
             .replace("{streak}", f"{S['current_streak']}d" if "current_streak" in S else "—")
             .replace("{toplang}", short_lang(langs[0][0]) if langs else "python"))


def short_lang(name):
    return {"Jupyter Notebook": "jupyter", "Google Apps Script": "apps script"}.get(name, name).lower()[:12]


# ---------------------------------------------------------------- header
def header(t):
    w, h = 840, 210
    b = []
    b.append(f'<text x="4" y="54" class="sans mute up" font-size="19" {d(.05)}>{escape(P["hello"])}</text>')
    b.append(f'<text x="0" y="112" class="sans fg up" font-size="56" font-weight="700" letter-spacing="-1.8" {d(.15)}>{escape(P["name"])}</text>')
    b.append(f'<text x="4" y="144" class="mono mute up" font-size="13" {d(.3)}>{escape(P["role"])}</text>')
    a, bb = P["tagline"]
    b.append(f'<text x="4" y="178" class="sans fg up" font-size="16" {d(.45)}>{escape(a)}<tspan class="acc">{escape(bb)}</tspan></text>')
    b.append(f'<path d="M4 190 H64" stroke="{t["acc"]}" stroke-width="2" stroke-linecap="round" pathLength="1" class="draw" {d(.9)}/>')

    # right panel: a regression fitting itself to the data, plus a few facts
    px, py, pw, ph = 486, 14, 350, 184
    b.append(f'<rect x="{px+.5}" y="{py+.5}" width="{pw-1}" height="{ph-1}" rx="12" class="card"/>')
    b.append(f'<text x="{px+20}" y="{py+27}" class="mono faint" font-size="11">{escape(P["panel_title"])}</text>')
    b.append(f'<circle cx="{px+pw-22}" cy="{py+23}" r="3.2" fill="{t["acc"]}" class="pulse"/>')
    b.append(f'<text x="{px+pw-32}" y="{py+27}" text-anchor="end" class="mono faint" font-size="10">live</text>')
    b.append(f'<path d="M{px+20} {py+40} H{px+pw-20}" stroke="{t["border"]}"/>')

    cx0, cy0, cw, ch = px + 22, py + 54, 128, 96          # chart box
    b.append(f'<path d="M{cx0} {cy0} V{cy0+ch} H{cx0+cw}" stroke="{t["faint"]}" stroke-opacity=".6"/>')
    rnd = random.Random(7)
    for i in range(14):
        x = 0.06 + 0.88 * i / 13 + rnd.uniform(-0.03, 0.03)
        y = 0.12 + 0.72 * x + rnd.gauss(0, 0.08)
        X, Y = cx0 + x * cw, cy0 + ch - y * ch
        col = t["acc2"] if i in (4, 10) else t["mute"]
        b.append(f'<circle cx="{X:.1f}" cy="{Y:.1f}" r="2.6" fill="{col}" class="pop" {d(.4 + i * .06)}/>')
    b.append(f'<path d="M{cx0+4} {cy0+ch-14} L{cx0+cw-2} {cy0+10}" stroke="{t["acc"]}" stroke-width="2" stroke-linecap="round" pathLength="1" class="draw" {d(1.4)}/>')
    b.append(f'<text x="{cx0}" y="{cy0+ch+18}" class="mono faint fade" font-size="9.5" {d(2.6)}>evidence → decision</text>')

    rx, ry = px + 172, py + 64
    for i, (k, v) in enumerate(P["panel_rows"]):
        y = ry + i * 25
        b.append(f'<text x="{rx}" y="{y}" class="mono mute up" font-size="12" {d(.6 + i * .1)}>{escape(k)}</text>')
        b.append(f'<text x="{px+pw-20}" y="{y}" text-anchor="end" class="mono fg up" font-size="12" {d(.65 + i * .1)}>{escape(panel_value(v))}</text>')
    return svg(w, h, t, "".join(b))


# ---------------------------------------------------------------- link pills
def icon_glyph(kind, t, x, y):
    c = t["fg"]
    if kind == "linkedin":
        return (f'<rect x="{x}" y="{y}" width="16" height="16" rx="3.5" fill="{c}"/>'
                f'<text x="{x+8}" y="{y+12.3}" text-anchor="middle" class="sans" font-size="10.5" font-weight="700" fill="{t["card"]}">in</text>')
    if kind == "mail":
        return (f'<rect x="{x}" y="{y+2}" width="16" height="12" rx="2.5" stroke="{c}" stroke-width="1.5"/>'
                f'<path d="M{x+1} {y+3.5} L{x+8} {y+9} L{x+15} {y+3.5}" stroke="{c}" stroke-width="1.5" stroke-linejoin="round"/>')
    if kind == "star":
        pts = []
        for i in range(10):
            r = 8 if i % 2 == 0 else 3.6
            a = -math.pi / 2 + i * math.pi / 5
            pts.append(f"{x+8+r*math.cos(a):.2f},{y+8.6+r*math.sin(a):.2f}")
        return f'<polygon points="{" ".join(pts)}" fill="{t["acc2"]}"/>'
    return ""


def link_pill(link, t):
    label = link["label"]
    w = int(tw(label, 13) + 54)
    h = 34
    b = [f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="{h/2-.5}" class="card"/>',
         icon_glyph(link["icon"], t, 14, 9),
         f'<text x="40" y="21.5" class="sans fg" font-size="13">{escape(label)}</text>']
    return svg(w, h, t, "".join(b))


# ---------------------------------------------------------------- project motifs (box: x 282..392, y 46..100)
def motif(kind, t, base):
    acc, acc2, mute, faint, grid = t["acc"], t["acc2"], t["mute"], t["faint"], t["grid"]
    x0, y0, x1, y1 = 284, 46, 390, 100
    b = []
    if kind == "roc":
        b.append(f'<path d="M{x0} {y0} V{y1} H{x1}" stroke="{faint}" stroke-opacity=".6"/>')
        b.append(f'<path d="M{x0} {y1} L{x1} {y0}" stroke="{faint}" stroke-dasharray="3 3" stroke-opacity=".7"/>')
        b.append(f'<path d="M{x0} {y1} C{x0+3} {y0+16} {x0+18} {y0+4} {x1} {y0}" stroke="{acc}" stroke-width="2" stroke-linecap="round" pathLength="1" class="draw" {d(base+.3)}/>')
        b.append(f'<path d="M{x0} {y1} C{x0+3} {y0+16} {x0+18} {y0+4} {x1} {y0} V{y1} Z" fill="{acc}" fill-opacity=".09" class="fade" {d(base+1.6)}/>')
    elif kind == "harmonize":
        mid = (x0 + x1) / 2
        lvl = y1 - 12
        early = f"M{x0} {lvl} L{x0+12} {lvl-3} L{x0+24} {lvl+1} L{x0+36} {lvl-2} L{mid} {lvl}"
        raw = early + f" L{mid} {y0+4} L{mid+12} {y0+1} L{mid+26} {y0+6} L{mid+40} {y0+2} L{x1} {y0+4}"
        b.append(f'<path d="{raw}" stroke="{faint}" stroke-width="1.5" stroke-linejoin="round" pathLength="1" class="draw" {d(base+.2)}/>')
        good = early + f" L{mid+12} {lvl-2} L{mid+26} {lvl+1} L{mid+40} {lvl-3} L{x1} {lvl-1}"
        b.append(f'<path d="{good}" stroke="{acc}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" pathLength="1" class="draw" {d(base+1.3)}/>')
        b.append(f'<text x="{x1}" y="{y0+16}" text-anchor="end" class="mono faint fade" font-size="8.5" {d(base+1)}>raw</text>')
        b.append(f'<text x="{x0}" y="{lvl-8}" class="mono acc fade" font-size="8" {d(base+2.4)}>harmonized</text>')
        b.append(f'<path d="M{mid} {y0+2} V{y1+2}" stroke="{acc2}" stroke-dasharray="2 3" class="fade" {d(base+.8)}/>')
    elif kind == "doc":
        b.append(f'<rect x="322" y="{y0-2}" width="44" height="56" rx="4" stroke="{faint}" stroke-opacity=".5"/>')
        b.append(f'<rect x="314.5" y="{y0+2.5}" width="44" height="56" rx="4" fill="{t["card"]}" stroke="{faint}"/>')
        for i, ww in enumerate([28, 20, 30, 16, 24]):
            b.append(f'<rect x="321" y="{y0+11+i*8}" width="{ww}" height="2.6" rx="1.3" fill="{faint}" fill-opacity=".8"/>')
        b.append(f'<rect x="318" y="{y0+31}" width="26" height="9" rx="2" stroke="{acc2}" stroke-width="1.5" fill="{acc2}" fill-opacity=".14" class="fade" {d(base+1.9)}/>')
        b.append(f'<g><rect x="312" y="{y0+3}" width="49" height="2" fill="{acc}" opacity=".85">'
                 f'<animate attributeName="y" values="{y0+3};{y0+56};{y0+3};{y0+35}" keyTimes="0;.45;.8;1" dur="2.4s" begin="{base+.2:.2f}s" fill="freeze"/>'
                 f'<animate attributeName="opacity" values=".85;.85;0" keyTimes="0;.9;1" dur="2.6s" begin="{base+.2:.2f}s" fill="freeze"/></rect></g>')
    elif kind == "matrix":
        cw, chh = 30, 22
        gx, gy = 322, y0 + 4
        vals = [["3,3", "0,5"], ["5,0", "1,1"]]
        for r in range(2):
            for c in range(2):
                x, y = gx + c * cw, gy + r * chh
                hit = (r, c) == (1, 1)
                b.append(f'<rect x="{x+.5}" y="{y+.5}" width="{cw-1}" height="{chh-1}" rx="3" stroke="{t["border"]}" fill="{grid}"/>')
                if hit:
                    b.append(f'<rect x="{x+.5}" y="{y+.5}" width="{cw-1}" height="{chh-1}" rx="3" stroke="{acc}" stroke-width="1.5" fill="{acc}" fill-opacity=".16" class="fade" {d(base+1.4)}/>')
                cls = "fg" if hit else "faint"
                b.append(f'<text x="{x+cw/2}" y="{y+14.5}" text-anchor="middle" class="mono {cls} up" font-size="9.5" {d(base+.3+(r*2+c)*.18)}>{v if (v:=vals[r][c]) else ""}</text>')
        b.append(f'<text x="{gx-6}" y="{gy+14.5}" text-anchor="end" class="mono faint" font-size="8.5">a</text>')
        b.append(f'<text x="{gx-6}" y="{gy+chh+14.5}" text-anchor="end" class="mono faint" font-size="8.5">b</text>')
    elif kind == "bars":
        thr = y0 + 12
        for i, (hs, hf) in enumerate([(46, 38), (18, 33), (40, 37), (22, 34)]):
            x = 306 + i * 18 + (6 if i > 1 else 0)
            col = acc if i % 2 == 0 else acc2
            b.append(f'<rect x="{x}" y="{y1-hf}" width="11" height="{hf}" rx="2" fill="{col}" fill-opacity=".85">'
                     f'<animate attributeName="height" values="{hs};{hf}" dur="1.4s" begin="{base+.4:.2f}s" fill="freeze" calcMode="spline" keySplines=".6 0 .2 1"/>'
                     f'<animate attributeName="y" values="{y1-hs};{y1-hf}" dur="1.4s" begin="{base+.4:.2f}s" fill="freeze" calcMode="spline" keySplines=".6 0 .2 1"/></rect>')
        b.append(f'<path d="M298 {y1+.5} H384" stroke="{faint}" stroke-opacity=".6"/>')
        b.append(f'<path d="M298 {y1-28} H384" stroke="{faint}" stroke-dasharray="3 3" class="fade" {d(base+1.6)}/>')
    return "".join(b)


def project_card(c, t):
    w, h = 410, 150
    base = 0.1
    b = [f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="12" class="card"/>']
    b.append(f'<text x="22" y="36" class="sans fg up" font-size="17" font-weight="600" {d(base)}>{escape(c["title"])}</text>')
    if c.get("badge"):
        bx = 22 + tw(c["title"], 17) + 12
        bw = tw(c["badge"], 10, mono=True) + 16
        b.append(f'<g class="fade" {d(base+.5)}><rect x="{bx:.1f}" y="22" width="{bw:.1f}" height="18" rx="9" fill="{t["acc2"]}" fill-opacity=".12" stroke="{t["acc2"]}" stroke-opacity=".45"/>'
                 f'<text x="{bx+8:.1f}" y="34.5" class="mono acc2" font-size="10">{escape(c["badge"])}</text></g>')
    b.append(f'<path d="M376 30 H392 M386 24 L392 30 L386 36" stroke="{t["mute"]}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>')
    for i, line in enumerate(c["desc"]):
        b.append(f'<text x="22" y="{62+i*18}" class="sans mute up" font-size="13" {d(base+.15+i*.07)}>{escape(line)}</text>')
    x = 22
    for tag in c["tags"]:
        tw_ = tw(tag, 10.5, mono=True) + 16
        b.append(f'<rect x="{x+.5}" y="117.5" width="{tw_-1:.1f}" height="19" rx="9.5" stroke="{t["border"]}"/>'
                 f'<text x="{x+8}" y="130.5" class="mono faint" font-size="10.5">{escape(tag)}</text>')
        x += tw_ + 6
    b.append(motif(c["motif"], t, base))
    val, lab = c["metric"]
    b.append(f'<text x="390" y="117" text-anchor="end" class="mono faint up" font-size="10" {d(base+.9)}>{escape(lab)}</text>')
    b.append(f'<text x="390" y="134" text-anchor="end" class="mono fg up" font-size="13.5" font-weight="600" {d(base+1)}>{escape(val)}</text>')
    return svg(w, h, t, "".join(b))


def elsewhere_strip(t):
    w, h = 840, 132
    E = P["elsewhere"]["items"]
    b = [f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="12" class="card"/>']
    colw = (w - 2) / len(E)
    for i, it in enumerate(E):
        x0 = 1 + i * colw
        if i:
            b.append(f'<path d="M{x0:.1f} 22 V{h-22}" stroke="{t["border"]}"/>')
        mx, my, base = x0 + 24, 24, .2 + i * .25
        if it["motif"] == "elo":
            pts = [(0, 30), (8, 26), (16, 28), (24, 19), (32, 21), (40, 11), (48, 4)]
            dd = "M" + " L".join(f"{mx+a} {my+c}" for a, c in pts)
            b.append(f'<path d="M{mx} {my+34} H{mx+50}" stroke="{t["faint"]}" stroke-opacity=".6"/>')
            b.append(f'<path d="{dd}" stroke="{t["acc"]}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" pathLength="1" class="draw" {d(base)}/>')
            b.append(f'<circle cx="{mx+48}" cy="{my+4}" r="3" fill="{t["acc2"]}" class="pop" {d(base+1.7)}/>')
        elif it["motif"] == "knight":
            sq = 11
            for r in range(3):
                for c in range(4):
                    if (r + c) % 2 == 0:
                        b.append(f'<rect x="{mx+c*sq}" y="{my+r*sq}" width="{sq}" height="{sq}" fill="{t["grid"]}"/>')
            b.append(f'<rect x="{mx+.5}" y="{my+.5}" width="{4*sq-1}" height="{3*sq-1}" stroke="{t["border"]}"/>')
            b.append(f'<circle cx="{mx+sq/2}" cy="{my+2.5*sq}" r="3.4" fill="{t["mute"]}"/>')
            b.append(f'<path d="M{mx+sq/2} {my+2.5*sq} V{my+sq/2} H{mx+1.5*sq}" stroke="{t["acc"]}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" pathLength="1" class="draw" {d(base)}/>')
            b.append(f'<rect x="{mx+sq+1.5}" y="{my+1.5}" width="{sq-3}" height="{sq-3}" rx="1.5" stroke="{t["acc2"]}" stroke-width="1.5" fill="{t["acc2"]}" fill-opacity=".2" class="fade" {d(base+1.5)}/>')
        else:
            for k, (ind, ww) in enumerate([(0, 26), (8, 30), (8, 18), (0, 12)]):
                b.append(f'<rect x="{mx+ind}" y="{my+3+k*8}" width="{ww}" height="3" rx="1.5" fill="{t["acc"] if k == 1 else t["faint"]}" class="growx" {d(base+k*.15)}/>')
            b.append(f'<rect x="{mx+15}" y="{my+25}" width="2" height="8" fill="{t["acc2"]}" class="pulse"/>')
        tx = x0 + 24
        b.append(f'<text x="{tx}" y="{my+56}" class="mono faint up" font-size="10" {d(base+.1)}>{escape(it["kicker"])}</text>')
        b.append(f'<text x="{tx}" y="{my+77}" class="sans fg up" font-size="15.5" font-weight="600" {d(base+.2)}>{escape(it["title"])}</text>')
        b.append(f'<text x="{tx}" y="{my+96}" class="sans mute up" font-size="12" {d(base+.3)}>{escape(it["detail"])}</text>')
    return svg(w, h, t, "".join(b))


# ---------------------------------------------------------------- activity
def levels(cal):
    counts = sorted(c for _, c in cal if c > 0)
    if not counts:
        return lambda c: 0
    q = [counts[int(len(counts) * f) - 1 if int(len(counts) * f) else 0] for f in (.25, .5, .75)]
    return lambda c: 0 if c == 0 else 1 if c <= q[0] else 2 if c <= q[1] else 3 if c <= q[2] else 4


def stats_card(t):
    w, h = 840, 236
    b = [f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="12" class="card"/>']
    nums = [(fmt(S.get("contributions")), "contributions, past year"), (fmt(S.get("public_repos")), "public repos"),
            (fmt(S.get("stars")), "stars earned"), (fmt(S.get("followers")), "followers"),
            (f'{S["longest_streak"]}d' if "longest_streak" in S else "—", "longest streak")]
    for i, (v, lab) in enumerate(nums):
        x = 26 + i * 160
        b.append(f'<text x="{x}" y="56" class="mono fg up" font-size="27" font-weight="700" {d(.1+i*.08)}>{v}</text>')
        b.append(f'<text x="{x}" y="78" class="sans mute up" font-size="12" {d(.15+i*.08)}>{lab}</text>')
    b.append(f'<path d="M26 98 H{w-26}" stroke="{t["border"]}"/>')

    cal = S.get("calendar") or []
    lv = levels(cal)
    fills = [t["grid"]] + [t["acc"]] * 4
    ops = [1, .28, .5, .75, 1]
    cell, gap, ox, oy = 10, 3, 26, 114
    if cal:
        first = date.fromisoformat(cal[0][0])
        pad = (first.weekday() + 1) % 7          # GitHub weeks start on Sunday
        cells = [None] * pad + cal
    else:
        cells = [None] * (53 * 7)
    for i, cday in enumerate(cells):
        col, row = divmod(i, 7)
        if col > 52:
            break
        L = lv(cday[1]) if cday else 0
        tip = f'<title>{cday[0]}: {cday[1]}</title>' if cday else ""
        b.append(f'<rect x="{ox+col*(cell+gap)}" y="{oy+row*(cell+gap)}" width="{cell}" height="{cell}" rx="2.5" '
                 f'fill="{fills[L]}" fill-opacity="{ops[L]}" class="fade" {d(.3+col*.018)}>{tip}</rect>')
    lx = 724
    b.append(f'<text x="{lx}" y="128" class="mono faint" font-size="10">past 12 months</text>')
    b.append(f'<text x="{lx}" y="146" class="mono mute" font-size="10">now {S["current_streak"]}d streak</text>' if "current_streak" in S else "")
    b.append(f'<text x="{lx}" y="203" class="mono faint" font-size="9.5">less</text>')
    for k in range(5):
        b.append(f'<rect x="{lx+26+k*12}" y="195" width="9" height="9" rx="2" fill="{fills[k]}" fill-opacity="{ops[k]}"/>')
    b.append(f'<text x="{lx+87}" y="203" class="mono faint" font-size="9">more</text>')
    if not cal:
        b.append(f'<text x="{ox}" y="225" class="mono faint" font-size="10">refreshes daily via github actions</text>')
    return svg(w, h, t, "".join(b))


def langs_card(t):
    w, h = 840, 92
    langs = S.get("languages") or [["Python", 1]]
    total = sum(v for _, v in langs) or 1
    top = langs[:5]
    rest = total - sum(v for _, v in top)
    if rest > 0:
        top = top + [["other", rest]]
    b = [f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="12" class="card"/>',
         f'<clipPath id="bar"><rect x="26" y="24" width="{w-52}" height="10" rx="5"/></clipPath>',
         f'<g clip-path="url(#bar)"><g class="growx" {d(.2)}>']
    x, full = 26.0, w - 52
    for i, (name, v) in enumerate(top):
        ww = full * v / total
        b.append(f'<rect x="{x:.2f}" y="24" width="{ww+.6:.2f}" height="10" fill="{t["pal"][i % 6]}"/>')
        x += ww
    b.append('</g></g>')
    x = 26
    for i, (name, v) in enumerate(top):
        pct = f"{100*v/total:.1f}%"
        b.append(f'<g class="up" {d(.8+i*.08)}><circle cx="{x+4}" cy="62" r="4" fill="{t["pal"][i % 6]}"/>'
                 f'<text x="{x+14}" y="66" class="sans fg" font-size="12">{escape(short_lang(name))}</text>'
                 f'<text x="{x+20+tw(short_lang(name),12.6)}" y="66" class="mono faint" font-size="11">{pct}</text></g>')
        x += 20 + tw(short_lang(name), 12.6) + tw(pct, 11, True) + 30
    return svg(w, h, t, "".join(b))


def stack_tile(key, t):
    ic = ICONS[key]
    s = 20 / 24
    b = [f'<title>{escape(ic["title"])}</title>',
         f'<rect x=".5" y=".5" width="39" height="39" rx="10" class="card"/>',
         f'<path transform="translate(10 10) scale({s:.4f})" d="{ic["path"]}" fill="{t["mute"]}"/>']
    return svg(40, 40, t, "".join(b))


# ---------------------------------------------------------------- README
def pic(name, alt, attrs=""):
    return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="assets/{name}-dark.svg">'
            f'<img alt="{escape(alt)}" src="assets/{name}-light.svg"{attrs}></picture>')


def readme():
    L = [pic("header", f'{P["hello"]} {P["name"]}', ' width="100%"'), ""]
    L.append("&nbsp;\n".join(f'<a href="{l["url"]}">{pic("link-" + l["id"], l["label"])}</a>' for l in P["links"]))
    for sec in P["sections"]:
        L += ["", "<br>", "", f'### {sec["title"]}', ""]
        cards = sec["cards"]
        for i in range(0, len(cards), 2):
            row = [f'<a href="{c["url"]}">{pic("card-" + c["id"], c["title"], " width=\"49%\"")}</a>' for c in cards[i:i + 2]]
            L += ["&nbsp;".join(row), ""]
    if P.get("elsewhere"):
        L += ["<br>", "", f'### {P["elsewhere"]["title"]}', "", pic("elsewhere", "matiks grandmaster, arena fide master, code in place section leader", ' width="100%"'), ""]
    L += ["<br>", "", "### activity", "",
          pic("stats", "github activity", ' width="100%"'), "", pic("langs", "languages", ' width="100%"'), "",
          "<br>", "", "### stack", ""]
    L.append("&nbsp;\n".join(pic(f"stack/{k}", ICONS[k]["title"], f' title="{escape(ICONS[k]["title"])}" height="40"') for k in P["stack"]))
    L += ["", "<br>", "",
          '<sub>this page redraws itself every day from my github activity · <a href="scripts/build.py">scripts/build.py</a></sub>', ""]
    (ROOT / "README.md").write_text("\n".join(L))


def main():
    for name, t in THEMES.items():
        write("header", name, header(t))
        for l in P["links"]:
            write("link-" + l["id"], name, link_pill(l, t))
        for sec in P["sections"]:
            for c in sec["cards"]:
                write("card-" + c["id"], name, project_card(c, t))
        if P.get("elsewhere"):
            write("elsewhere", name, elsewhere_strip(t))
        write("stats", name, stats_card(t))
        write("langs", name, langs_card(t))
        for k in P["stack"]:
            write(f"stack/{k}", name, stack_tile(k, t))
    readme()
    print("built", sum(1 for _ in ASSETS.rglob("*.svg")), "svgs")


if __name__ == "__main__":
    main()
