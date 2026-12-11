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
P = json.loads((ROOT / "profile.json").read_text())
ICONS = json.loads((ROOT / "scripts" / "icons.json").read_text())
STATS_FILE = ROOT / "data" / "stats.json"
S = json.loads(STATS_FILE.read_text()) if STATS_FILE.exists() else {}

import os

STYLE = os.environ.get("STYLE") or P.get("style", "newspaper")
OUT = Path(os.environ.get("OUT") or ROOT)
ASSETS = OUT / "assets"
FONTDIR = Path(os.environ.get("FONTDIR") or ROOT / "fonts")

PLEX = [('IBM Plex Sans', 400, 'ibm-plex-sans-latin-400-normal.woff2'), ('IBM Plex Sans', 600, 'ibm-plex-sans-latin-600-normal.woff2')]
DMS = [('DM Sans', 400, 'dm-sans-latin-400-normal.woff2'), ('DM Sans', 600, 'dm-sans-latin-600-normal.woff2')]
INTER = [("Inter", 400, "inter-latin-400-normal.woff2"), ("Inter", 600, "inter-latin-600-normal.woff2")]
STYLES = {
    # financial newspaper graphics desk
    "newspaper": dict(
        display=("Source Serif 4", 600, "source-serif-4-latin-600-normal.woff2", "Georgia,serif"), text=INTER,
        header="tab", card="panel", radius=4, track=-1.2,
        light=dict(panel="#e3ecf0", ground="#ffffff", ink="#121212", mute="#4b5a63", rule="#c3d1d8",
                   red="#e3120b", slate="#2e6f8e", slate2="#8fb3c5", empty="#d3e0e6"),
        dark=dict(panel="#14222a", ground="#10191e", ink="#e9eef1", mute="#9eb0ba", rule="#2b3c46",
                  red="#ff5244", slate="#6fb2d2", slate2="#3f6b80", empty="#1e3039")),
    # scientific conference poster
    "poster": dict(
        display=("Red Hat Display", 700, "red-hat-display-latin-700-normal.woff2", "Arial,sans-serif"),
        text=[("Red Hat Text", 400, "red-hat-text-latin-400-normal.woff2"), ("Red Hat Text", 600, "red-hat-text-latin-600-normal.woff2")],
        header="band", card="outline", radius=2, track=-1.5,
        light=dict(panel="#ffffff", ground="#ffffff", ink="#0b1f4b", mute="#4a5878", rule="#c9d1e3", stroke="#c9d1e3",
                   red="#e0115f", slate="#0b1f4b", slate2="#9fb0d6", empty="#e6eaf3", band="#0b1f4b", bandink="#ffffff", bandmute="#b8c4e6"),
        dark=dict(panel="#0d1838", ground="#070f26", ink="#eef1fa", mute="#9aa6c8", rule="#22305c", stroke="#22305c",
                  red="#ff3d84", slate="#8fa8ff", slate2="#34477f", empty="#16224a", band="#13285e", bandink="#ffffff", bandmute="#b8c4e6")),
    # medicine box: flat blocks of colour, hard black edges
    "label": dict(
        display=("Schibsted Grotesk", 800, "schibsted-grotesk-latin-800-normal.woff2", "Arial,sans-serif"),
        text=[("Schibsted Grotesk", 400, "schibsted-grotesk-latin-400-normal.woff2"), ("Schibsted Grotesk", 600, "schibsted-grotesk-latin-600-normal.woff2")],
        header="blocks", card="outline", radius=0, track=-1.6, sw=1.5,
        light=dict(panel="#ffffff", ground="#ffffff", ink="#121212", mute="#4d4d4d", rule="#121212", stroke="#121212",
                   red="#00a86b", slate="#121212", slate2="#ffd6e0", empty="#eeeeee", band="#00a86b", bandink="#ffffff", block2="#ffd6e0", block2ink="#121212"),
        dark=dict(panel="#04140d", ground="#04140d", ink="#f2fbf6", mute="#a9c4b6", rule="#2c4a3b", stroke="#d8efe4",
                  red="#19c98a", slate="#f2fbf6", slate2="#f4b8c8", empty="#12261c", band="#00a86b", bandink="#ffffff", block2="#f4b8c8", block2ink="#121212")),
    # swiss grid: white, black, one cobalt field
    "cobalt": dict(
        display=("Space Grotesk", 700, "space-grotesk-latin-700-normal.woff2", "Arial,sans-serif"), text=INTER,
        header="band", card="outline", radius=0, track=-2,
        light=dict(panel="#ffffff", ground="#ffffff", ink="#0a0a0a", mute="#555555", rule="#d0d0d0", stroke="#0a0a0a",
                   red="#1f3fd1", slate="#0a0a0a", slate2="#a9b6f0", empty="#eceef5", band="#1f3fd1", bandink="#ffffff", bandmute="#c9d2ff"),
        dark=dict(panel="#0a0f2e", ground="#0a0f2e", ink="#f3f5ff", mute="#a3abd1", rule="#262e5a", stroke="#3a4475",
                  red="#6f86ff", slate="#f3f5ff", slate2="#33408a", empty="#161d48", band="#1f3fd1", bandink="#ffffff", bandmute="#c9d2ff")),
    # maths notebook by day, chalkboard by night
    "notebook": dict(
        display=("Fraunces", 600, "fraunces-latin-600-normal.woff2", "Georgia,serif"), text=INTER,
        header="grid", card="grid", radius=3, track=-1,
        light=dict(panel="#ffffff", ground="#ffffff", ink="#0b2a6f", mute="#4c5f86", rule="#b9c9e2", stroke="#b9c9e2",
                   red="#d7263d", slate="#0b2a6f", slate2="#9fb3d9", empty="#e6edf7", grid="#e3ebf6"),
        dark=dict(panel="#1f3a33", ground="#1f3a33", ink="#f1f5f2", mute="#b5c7c0", rule="#3c5d55", stroke="#3c5d55",
                  red="#ff6b6b", slate="#cfe3ff", slate2="#4d6f66", empty="#2a4740", grid="#2a4a42")),
    # asteroid hunting: a night sky, a moving object, a telescope reticle
    "observatory": dict(
        display=("Space Grotesk", 700, "space-grotesk-latin-700-normal.woff2", "Arial,sans-serif"), text=PLEX,
        header="stars", card="panel", radius=6, track=-1.8,
        light=dict(panel="#f1f4fb", ground="#ffffff", ink="#0b1026", mute="#4d5674", rule="#cdd3e6",
                   red="#e2553f", slate="#2c5fb3", slate2="#a8bde6", empty="#e1e6f2", band="#0b1026", bandink="#ffffff", bandmute="#aab4d6"),
        dark=dict(panel="#0f1530", ground="#070a18", ink="#edf0fb", mute="#9aa3c4", rule="#252d52",
                  red="#ff7a5c", slate="#8fb5ff", slate2="#33437a", empty="#1a2142", band="#0b1026", bandink="#ffffff", bandmute="#aab4d6")),
    # economics: green accounting paper, red and black ink
    "ledger": dict(
        display=("Instrument Serif", 400, "instrument-serif-latin-400-normal.woff2", "Georgia,serif"), text=PLEX,
        header="ledger", card="ruled", radius=0, track=-1,
        light=dict(panel="#eef5e8", ground="#eef5e8", ink="#1b2a1b", mute="#4f6450", rule="#9fbf8f", stroke="#9fbf8f", grid="#cfe2c4",
                   red="#c8102e", slate="#2f6b3a", slate2="#9fc49a", empty="#d8e8cf"),
        dark=dict(panel="#13261c", ground="#0f1f17", ink="#eaf3e6", mute="#a7bfa9", rule="#2c4d3a", stroke="#2c4d3a", grid="#1d3829",
                  red="#ff5a6a", slate="#8fd19e", slate2="#2f5a3d", empty="#1b3326")),
    # chess book: classic serif, a board, a knight's move
    "chessbook": dict(
        display=("DM Serif Display", 400, "dm-serif-display-latin-400-normal.woff2", "Georgia,serif"), text=DMS,
        header="board", card="panel", radius=2, track=-1.2,
        light=dict(panel="#f1efe8", ground="#ffffff", ink="#141414", mute="#57534a", rule="#d9d4c6",
                   red="#c2410c", slate="#3f5a3a", slate2="#a9b89a", empty="#e5e1d5", sq1="#ece6d3", sq2="#7c936a"),
        dark=dict(panel="#1b1e18", ground="#121410", ink="#f1efe8", mute="#aaa597", rule="#33372c",
                  red="#ff7a3d", slate="#a9c495", slate2="#435238", empty="#262a22", sq1="#c9c1a6", sq2="#5c7350")),
    # two-ink risograph print, slightly out of register
    "riso": dict(
        display=("Archivo", 800, "archivo-latin-800-normal.woff2", "Arial,sans-serif"), text=PLEX,
        header="riso", card="riso", radius=0, track=-2.4,
        light=dict(panel="#ffffff", ground="#ffffff", ink="#0057a0", mute="#4a6283", rule="#9cc3e6", stroke="#0078bf",
                   red="#ff48b0", slate="#0078bf", slate2="#9cc9ea", empty="#e8f1fa", pink="#ff48b0", blue="#0078bf"),
        dark=dict(panel="#161a22", ground="#121212", ink="#eef4ff", mute="#a9b7cc", rule="#2b3a55", stroke="#4aa8ff",
                  red="#ff6cc4", slate="#4aa8ff", slate2="#26476e", empty="#1f2633", pink="#ff6cc4", blue="#4aa8ff")),
    # cubesat mission: an orbit, a satellite on it, international orange
    "mission": dict(
        display=("Sora", 700, "sora-latin-700-normal.woff2", "Arial,sans-serif"), text=PLEX,
        header="orbit", card="outline", radius=8, track=-1.6,
        light=dict(panel="#ffffff", ground="#ffffff", ink="#0d1b2a", mute="#4f5d6e", rule="#d3dae3", stroke="#d3dae3",
                   red="#ff5a1f", slate="#1d4ed8", slate2="#a9bdf2", empty="#e9edf3", orbit="#9fb0c6"),
        dark=dict(panel="#0f1824", ground="#0a1119", ink="#eef3f8", mute="#9fb0c2", rule="#22324a", stroke="#22324a",
                  red="#ff7a45", slate="#7aa2ff", slate2="#2b4378", empty="#18243a", orbit="#3a4d68")),
}
ST = STYLES[STYLE]
THEMES = {"light": ST["light"], "dark": ST["dark"]}
FONTS = {"serif": [ST["display"][:3]], "sans": ST["text"]}
STACK = {"serif": f"'{ST['display'][0]}',{ST['display'][3]}",
         "sans": f"'{ST['text'][0][0]}',-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"}
_cache = {}


def font_face(fam, weight, file, chars):
    key = (file, chars)
    if key not in _cache:
        f = TTFont(FONTDIR / file)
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
.serif{{font-family:{STACK['serif']};font-weight:{ST['display'][1]}}} .sans{{font-family:{STACK['sans']}}}
.ink{{fill:{t['ink']}}} .mute{{fill:{t['mute']}}} .red{{fill:{t['red']}}} .slate{{fill:{t['slate']}}}
.b{{font-weight:600}} .num{{font-variant-numeric:tabular-nums}}
@keyframes draw{{0%{{stroke-dashoffset:1;opacity:1}}25%{{stroke-dashoffset:0}}86%{{stroke-dashoffset:0;opacity:1}}96%{{opacity:0}}100%{{stroke-dashoffset:1;opacity:0}}}}
.draw{{stroke-dasharray:1;stroke-dashoffset:1;animation:draw 10s cubic-bezier(.5,0,.3,1) infinite}}
@keyframes fade{{0%{{opacity:0}}10%{{opacity:1}}84%{{opacity:1}}94%{{opacity:0}}100%{{opacity:0}}}}
.fade{{opacity:0;animation:fade 10s ease infinite}}
@keyframes growx{{from{{transform:scaleX(0)}}to{{transform:scaleX(1)}}}}
.growx{{transform-box:fill-box;transform-origin:left;animation:growx 1.4s cubic-bezier(.6,0,.2,1) both}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important;opacity:1!important;stroke-dashoffset:0!important;transform:none!important}}}}"""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none">'
            f'<style>{css}</style>{body}</svg>\n')


def box(w, h, t, rx=None):
    """The surface every card sits on, in this style's manner."""
    r = ST["radius"] if rx is None else rx
    if ST["card"] == "panel":
        return f'<rect width="{w}" height="{h}" rx="{r}" fill="{t["panel"]}"/>'
    if ST["card"] == "riso":
        return (f'<rect x="5" y="5" width="{w-5}" height="{h-5}" fill="{t["pink"]}" fill-opacity=".85"/>'
                f'<rect x="1" y="1" width="{w-7}" height="{h-7}" fill="{t["panel"]}" stroke="{t["blue"]}" stroke-width="2"/>')
    if ST["card"] == "ruled" and h <= 40:
        return f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" fill="{t["panel"]}" stroke="{t["stroke"]}"/>'
    if ST["card"] == "ruled":
        return (f'<rect width="{w}" height="{h}" fill="{t["panel"]}"/>'
                f'<pattern id="r" width="8" height="19" patternUnits="userSpaceOnUse" y="7"><path d="M0 18.5H8" stroke="{t["grid"]}"/></pattern>'
                f'<rect width="{w}" height="{h}" fill="url(#r)"/>'
                f'<path d="M10 0V{h} M13 0V{h}" stroke="{t["red"]}" stroke-opacity=".7"/>'
                f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" stroke="{t["stroke"]}"/>')
    sw = ST.get("sw", 1)
    out = f'<rect x="{sw/2}" y="{sw/2}" width="{w-sw}" height="{h-sw}" rx="{r}" fill="{t["panel"]}"/>'
    if ST["card"] == "grid":
        out += (f'<pattern id="g" width="12" height="12" patternUnits="userSpaceOnUse"><path d="M12 0H0V12" stroke="{t["grid"]}" stroke-width=".8"/></pattern>'
                f'<rect x="{sw/2}" y="{sw/2}" width="{w-sw}" height="{h-sw}" rx="{r}" fill="url(#g)"/>')
    return out + f'<rect x="{sw/2}" y="{sw/2}" width="{w-sw}" height="{h-sw}" rx="{r}" stroke="{t["stroke"]}" stroke-width="{sw}"/>'


def wrap(s, size, maxw):
    lines, cur = [], ""
    for word in s.split():
        if cur and tw(cur + " " + word, size) > maxw:
            lines.append(cur)
            cur = word
        else:
            cur = (cur + " " + word).strip()
    return lines + [cur]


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
def desk_scene(t):
    """Working at a laptop: typing hands, a blinking cursor, steam off the mug."""
    ink, red, mute, rule = t["ink"], t["red"], t["mute"], t["rule"]
    fl, desk, sc = 168, 128, 1.7
    px, py = 640, 150                      # person baseline; hips sit at py - 14*sc
    st = f'stroke="{ink}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"'
    b = [f'<path d="M596 {fl+.5} H836" stroke="{rule}"/>',
         f'<path d="M622 84 V{desk} M620 {desk+1} H652 M636 {desk+1} V{fl} M624 {fl} H648" stroke="{mute}" stroke-width="2.6" stroke-linecap="round"/>',
         f'<path d="M660 {desk} H830 M672 {desk} V{fl} M818 {desk} V{fl}" {st}/>',
         f'<path d="M664 {desk-2} H708" stroke="{ink}" stroke-width="3.2" stroke-linecap="round"/>',
         f'<path d="M708 {desk-2} L716 86" {st}/>',
         f'<rect x="716" y="80" width="68" height="44" rx="3" fill="{t["ground"]}" stroke="{ink}" stroke-width="2.2"/>',
         f'<rect x="726" y="96" width="2.4" height="12" fill="{mute}">{blink("1;1;0;0", 1.1, 0, "0;.5;.5;1")}</rect>',
         f'<path d="M796 {desk-12} h12 v11 h-12 Z M808 {desk-9} h3 v5 h-3" stroke="{ink}" stroke-width="1.8" fill="{t["ground"]}"/>']
    for k in range(2):
        b.append(f'<path d="M{800+k*5} {desk-16} q-3 -4 0 -8 q3 -4 0 -8" stroke="{mute}" stroke-width="1.4" stroke-linecap="round" fill="none" opacity="0">'
                 f'{blink("0;.9;0", 3, -k * 1.5)}{move("0 2;0 -4", 3, -k * 1.5)}</path>')
    b.append(person(t, px, py, s=sc, sit=True, right=(-66, -22, "", spin("-22;-8;-22", .45)),
                    left=(-56, -30, "", spin("-30;-16;-30", .45, -.22)),
                    head=head_spin("0;0;8;8;0", 8, "0;.6;.66;.9;1")))
    b.append(f'<path d="M{px+11*sc:.1f} {py} V{fl}" {st}/>')
    return "".join(b)


def header(t):
    kind, name, sf = ST["header"], P["name"], P["standfirst"]
    tr = f' letter-spacing="{ST["track"]}"'
    if kind == "tab":
        w, h = 840, 176
        b = [f'<rect x="0" y="0" width="34" height="9" fill="{t["red"]}"/>', text(0, 92, name, 58, "serif ink", extra=tr)]
        for i, line in enumerate(sf):
            b.append(text(1, 136 + i * 26, line, 18, "sans " + ("ink" if i else "mute")))
        b.append(desk_scene(t))
    elif kind == "band":
        w, h = 840, 196
        b = [f'<rect width="{w}" height="{h}" rx="{ST["radius"]}" fill="{t["band"]}"/>',
             f'<rect x="40" y="40" width="44" height="6" fill="{t["red"]}"/>',
             text(38, 112, name, 62, "serif", extra=tr + f' fill="{t["bandink"]}"')]
        for i, line in enumerate(sf):
            b.append(text(40, 146 + i * 24, line, 17, "sans", extra=f' fill="{t["bandmute"] if i == 0 else t["bandink"]}"'))
    elif kind == "blocks":
        w, h, split = 840, 196, 590
        b = [f'<rect width="{split}" height="{h}" fill="{t["band"]}"/>',
             f'<rect x="{split}" width="{w-split}" height="{h}" fill="{t["block2"]}"/>',
             text(30, 166, name, 60, "serif", extra=tr + f' fill="{t["bandink"]}"')]
        for i, line in enumerate(wrap(" ".join(sf), 18, w - split - 64)):
            b.append(text(split + 32, 52 + i * 27, line, 18, "sans", extra=f' fill="{t["block2ink"]}"'))
    elif kind == "stars":
        import random
        w, h = 840, 196
        rnd = random.Random(11)
        b = [f'<rect width="{w}" height="{h}" rx="{ST["radius"]}" fill="{t["band"]}"/>']
        for _ in range(170):
            x, y, r = rnd.uniform(4, w - 4), rnd.uniform(4, h - 4), rnd.choice([.5, .6, .8, 1, 1.3])
            b.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="#ffffff" fill-opacity="{rnd.uniform(.25, .9):.2f}"/>')
        cx, cy = 712, 98
        b.append(f'<circle cx="{cx}" cy="{cy}" r="38" stroke="{t["red"]}" stroke-width="1.5"/>')
        b.append(f'<path d="M{cx-54} {cy} H{cx-14} M{cx+14} {cy} H{cx+54} M{cx} {cy-54} V{cy-14} M{cx} {cy+14} V{cy+54}" stroke="{t["red"]}" stroke-width="1.5"/>')
        for k in range(5):
            px, py = cx - 150 + k * 30, cy + 75 - k * 15
            b.append(f'<circle cx="{px}" cy="{py}" r="2.6" fill="#ffffff" fill-opacity="{.2 + k * .15:.2f}"/>')
        b.append(f'<circle r="3.6" fill="#ffffff"><animateMotion dur="5s" repeatCount="indefinite" keyPoints="0;1;1" keyTimes="0;.5;1" calcMode="linear" path="M{cx-150} {cy+75} L{cx} {cy}"/></circle>')
        b.append(text(cx + 46, cy + 52, "moving object", 11, "sans", extra=f' fill="{t["bandmute"]}"'))
        b.append(text(38, 104, name, 60, "serif", extra=tr + f' fill="{t["bandink"]}"'))
        for i, line in enumerate(sf):
            b.append(text(40, 140 + i * 24, line, 17, "sans", extra=f' fill="{t["bandmute"] if i == 0 else t["bandink"]}"'))
    elif kind == "ledger":
        w, h = 840, 196
        b = [f'<rect width="{w}" height="{h}" fill="{t["ground"]}"/>']
        for y in range(28, h, 24):
            b.append(f'<path d="M0 {y+.5} H{w}" stroke="{t["grid"]}"/>')
        b.append(f'<path d="M0 {4.5} H{w} M0 {8.5} H{w}" stroke="{t["rule"]}"/>')
        b.append(f'<path d="M52 0V{h} M56 0V{h}" stroke="{t["red"]}" stroke-opacity=".75"/>')
        for x in (660, 740):
            b.append(f'<path d="M{x} 12V{h}" stroke="{t["rule"]}"/>')
        b.append(text(76, 100, name, 76, "serif ink", extra=tr))
        for i, line in enumerate(sf):
            b.append(text(78, 144 + i * 24 - 4, line, 17, "sans " + ("ink" if i else "mute")))
    elif kind == "board":
        w, h, sq = 840, 196, 24.5
        bx = w - 8 * sq
        b = []
        for r in range(8):
            for c in range(8):
                b.append(f'<rect x="{bx+c*sq:.1f}" y="{r*sq:.1f}" width="{sq}" height="{sq}" fill="{t["sq1"] if (r+c) % 2 == 0 else t["sq2"]}"/>')
        k0 = (bx + 1.5 * sq, 6.5 * sq)
        b.append(f'<rect x="{bx+2*sq+2:.1f}" y="{4*sq+2:.1f}" width="{sq-4}" height="{sq-4}" fill="{t["red"]}" fill-opacity=".85" class="fade" {d(1.8)}/>')
        b.append(f'<path d="M{k0[0]:.1f} {k0[1]:.1f} V{4.5*sq:.1f} H{bx+2.5*sq:.1f}" stroke="{t["red"]}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" pathLength="1" class="draw" {d(.4)}/>')
        b.append(f'<circle cx="{k0[0]:.1f}" cy="{k0[1]:.1f}" r="7.5" fill="{t["ink"]}" stroke="{t["sq1"]}" stroke-width="2"/>')
        b.append(text(0, 100, name, 64, "serif ink", extra=tr))
        for i, line in enumerate(sf):
            b.append(text(1, 140 + i * 25, line, 17.5, "sans " + ("ink" if i else "mute")))
    elif kind == "riso":
        w, h = 840, 196
        b = [f'<pattern id="ht" width="7" height="7" patternUnits="userSpaceOnUse"><circle cx="3.5" cy="3.5" r="1.9" fill="{t["pink"]}"/></pattern>',
             f'<circle cx="720" cy="96" r="104" fill="url(#ht)"/>',
             f'<circle cx="700" cy="110" r="70" stroke="{t["blue"]}" stroke-width="2.5"/>',
             f'<g style="mix-blend-mode:multiply">' + text(4, 107, name, 66, "serif", extra=tr + f' fill="{t["pink"]}"') + '</g>',
             text(0, 103, name, 66, "serif", extra=tr + f' fill="{t["blue"]}" fill-opacity=".92"')]
        for i, line in enumerate(sf):
            b.append(text(1, 144 + i * 25, line, 17.5, "sans " + ("ink" if i else "mute")))
    elif kind == "orbit":
        w, h = 840, 196
        cx, cy = 700, 98
        b = [f'<circle cx="{cx}" cy="{cy}" r="30" fill="{t["slate"]}"/>',
             f'<path d="M{cx-30} {cy} A30 30 0 0 0 {cx+30} {cy} A30 12 0 0 1 {cx-30} {cy}" fill="{t["ground"]}" fill-opacity=".18"/>']
        orbit = f"M{cx-120} {cy} A120 44 0 1 1 {cx+120} {cy} A120 44 0 1 1 {cx-120} {cy}"
        b.append(f'<ellipse cx="{cx}" cy="{cy}" rx="120" ry="44" stroke="{t["orbit"]}" stroke-dasharray="3 4" transform="rotate(-14 {cx} {cy})"/>')
        b.append(f'<ellipse cx="{cx}" cy="{cy}" rx="82" ry="70" stroke="{t["orbit"]}" stroke-opacity=".6" transform="rotate(30 {cx} {cy})"/>')
        sat = (f'<g><rect x="-4" y="-4" width="8" height="8" fill="{t["red"]}"/><rect x="-15" y="-2.5" width="9" height="5" fill="{t["ink"]}"/>'
               f'<rect x="6" y="-2.5" width="9" height="5" fill="{t["ink"]}"/>'
               f'<animateMotion dur="14s" repeatCount="indefinite" rotate="auto" path="{orbit}"/></g>')
        b.append(f'<g transform="rotate(-14 {cx} {cy})">{sat}</g>')
        b.append(text(cx + 124, cy + 62, "1U CubeSat", 11, "sans mute", "end"))
        b.append(text(0, 100, name, 60, "serif ink", extra=tr))
        for i, line in enumerate(sf):
            b.append(text(1, 140 + i * 25, line, 17.5, "sans " + ("ink" if i else "mute")))
    else:  # grid: a page of squared paper with a red margin
        w, h = 840, 196
        b = [f'<rect width="{w}" height="{h}" rx="{ST["radius"]}" fill="{t["ground"]}"/>',
             f'<pattern id="g" width="14" height="14" patternUnits="userSpaceOnUse"><path d="M14 0H0V14" stroke="{t["grid"]}" stroke-width=".9"/></pattern>',
             f'<rect width="{w}" height="{h}" rx="{ST["radius"]}" fill="url(#g)"/>',
             f'<path d="M44 0V{h}" stroke="{t["red"]}" stroke-width="1.6"/>',
             text(64, 102, name, 60, "serif ink", extra=tr)]
        for i, line in enumerate(sf):
            b.append(text(66, 140 + i * 26, line, 18, "sans " + ("ink" if i else "mute")))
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
    b = [box(w, h, t),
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
                 f'<animate attributeName="y" values="{py+8};{py+72};{py+8};{py+44};{py+44}" keyTimes="0;.3;.55;.7;1" dur="6s" begin=".3s" repeatCount="indefinite"/>'
                 f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;.66;.72;1" dur="6s" begin=".3s" repeatCount="indefinite"/></rect>')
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
                     f'<animate attributeName="height" values="{hs};{hf};{hf};{hs}" keyTimes="0;.3;.85;1" dur="6s" begin=".4s" repeatCount="indefinite"/>'
                     f'<animate attributeName="y" values="{base-hs};{base-hf};{base-hf};{base-hs}" keyTimes="0;.3;.85;1" dur="6s" begin=".4s" repeatCount="indefinite"/></rect>')
        b.append(f'<path d="M282 {base+.5} H{x1}" stroke="{mute}" stroke-opacity=".6"/>')
        b.append(f'<path d="M282 {base-37} H{x1}" stroke="{t["ink"]}" stroke-dasharray="3 3" class="fade" {d(1.6)}/>')
        b.append(text(282, base - 33.5, "80%", 11, "sans ink", "end"))
    elif kind == "gain":
        # DonorBridge README: gain of 3-way rings over 2-way, by test pass rate p
        data = [(.6, 0), (.7, 1.1), (.8, 4.3), (.9, 7.5), (1.0, 10.7)]
        X = lambda pv: x0 + (pv - .6) / .4 * (x1 - x0)
        Y = lambda g: y1 - g / 11 * (y1 - y0)
        b.append(f'<path d="M{x0} {y1} H{x1}" stroke="{mute}" stroke-opacity=".55"/>')
        tx = X(.82)
        b.append(f'<rect x="{tx:.1f}" y="{y0}" width="{x1-tx:.1f}" height="{y1-y0}" fill="{red}" fill-opacity=".08" class="fade" {d(1.4)}/>')
        b.append(f'<path d="M{tx:.1f} {y0} V{y1}" stroke="{t["ink"]}" stroke-dasharray="3 3"/>')
        line = "M" + " L".join(f"{X(pv):.1f} {Y(g):.1f}" for pv, g in data)
        b.append(f'<path d="{line}" stroke="{red}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round" pathLength="1" class="draw" {d(.3)}/>')
        for pv, g in data:
            b.append(f'<circle cx="{X(pv):.1f}" cy="{Y(g):.1f}" r="2.4" fill="{red}" class="fade" {d(1.8)}/>')
        b.append(text(x0, y1 + 13, "p 0.6", 11, "sans mute"))
        b.append(text(x1, y1 + 13, "1.0", 11, "sans mute", "end"))
        b.append(text(tx - 6, Y(10.7) + 6, "up to +10.7%", 11, "sans ink b", "end"))
    elif kind == "chat":
        bx = 292
        msgs = [(bx, y0 + 2, 64, False), (bx + 26, y0 + 26, 70, True), (bx, y0 + 50, 52, False)]
        for k, (mx, my, mw, scam) in enumerate(msgs):
            fill = t["ground"] if scam else t["empty"]
            b.append(f'<rect x="{mx}" y="{my}" width="{mw}" height="18" rx="9" fill="{fill}" stroke="{rule}" class="fade" {d(.2+k*.35)}/>')
            b.append(f'<rect x="{mx+9}" y="{my+7.5}" width="{mw-30}" height="3" rx="1.5" fill="{mute}" fill-opacity=".6" class="fade" {d(.2+k*.35)}/>')
            if scam:
                b.append(f'<rect x="{mx+mw-26}" y="{my+4}" width="20" height="10" rx="2" fill="{red}" fill-opacity=".18" stroke="{red}" stroke-width="1.4" class="fade" {d(1.6)}/>')
                b.append(f'<path d="M{mx+mw+8} {my+3} V{my+15} M{mx+mw+8} {my+3} L{mx+mw+16} {my+6} L{mx+mw+8} {my+9}" stroke="{red}" stroke-width="1.6" stroke-linejoin="round" class="fade" {d(1.8)}/>')
    return "".join(b)


# ---------------------------------------------------------------- moving figures
# A small jointed pictogram. Arms and head rotate on loops (SMIL, which plays inside <img>).
# Angles: 0 = arm hanging down, -90 = pointing forward, -180 = straight up.
def spin(values, dur, begin=0, key_times=None):
    vals = values.split(";")
    kt = f' keyTimes="{key_times}"' if key_times else ""
    ks = ";".join([".45 0 .55 1"] * (len(vals) - 1))
    return (f'<animateTransform attributeName="transform" type="rotate" values="{values}" dur="{dur}s" '
            f'begin="{begin}s" repeatCount="indefinite" calcMode="spline" keySplines="{ks}"{kt}/>')


def arm(a_up, a_fore, anim_up="", anim_fore="", hand="", length=8):
    return (f'<g transform="rotate({a_up})">{anim_up}<path d="M0 0V{length}"/>'
            f'<g transform="translate(0 {length})"><g transform="rotate({a_fore})">{anim_fore}<path d="M0 0V{length}"/>'
            f'<g transform="translate(0 {length})">{hand}</g></g></g></g>')


HAT_BAND = "#4450b8"


def hero_parts(t, sit):
    """The recurring character: white top hat with a blue band, a monocle, and a short cape."""
    ink, gr = t["ink"], t["ground"]
    hat = (f'<g transform="rotate(10 0 -35)" stroke="{ink}" stroke-width="1.3" stroke-linejoin="round">'
           f'<path d="M-4.6 -36 V-45.5 H4.6 V-36 Z" fill="#ffffff"/>'
           f'<rect x="-4.6" y="-39" width="9.2" height="2.6" fill="{HAT_BAND}" stroke="none"/>'
           f'<ellipse cx="0" cy="-36" rx="8" ry="1.7" fill="#ffffff"/></g>')
    monocle = (f'<circle cx="2.5" cy="-32.4" r="1.9" stroke="{gr}" stroke-width=".9" fill="none"/>'
               f'<path d="M3.4 -30.6 Q4.2 -28 2.6 -26.4" stroke="{gr}" stroke-width=".6" fill="none"/>')
    cape = "" if sit else (
        f'<g stroke="{ink}" stroke-width="1.2" stroke-linejoin="round"><g>'
        f'<path d="M0 -25.5 C-4 -20 -8 -11 -10.5 -2.5 Q-6 -1 -1.5 -4.5 Z" fill="{gr}"/>'
        f'{spin("0 0 -25;7 0 -25;0 0 -25", 2.6)}</g></g>')
    return hat + monocle, cape


def person(t, x, y, facing=1, right=(-20, -10, "", "", ""), left=(14, 8, "", "", ""), head="", sit=False, s=1.0, hero=True):
    ink = t["ink"]
    legs = ('<path d="M0 -14 L-5 0 M0 -14 L5 0"/>' if not sit else '<path d="M0 -14 H11 V0"/>')
    sw = 2.3 if s == 1 else 2.3 * 1.3 / s
    top, cape = hero_parts(t, sit) if hero else ("", "")
    body = (f'{cape}<g stroke="{ink}" stroke-width="{sw:.2f}" stroke-linecap="round" stroke-linejoin="round" fill="none">'
            f'{legs}<path d="M0 -14 V-26"/>'
            f'<g transform="translate(0 -24)">{arm(*left)}</g>'
            f'<g transform="translate(0 -24)">{arm(*right)}</g></g>'
            f'<g><circle cx="0" cy="-31.5" r="4.7" fill="{ink}"/>{top}{head}</g>')
    return f'<g transform="translate({x} {y}) scale({facing*s} {s})">{body}</g>'


def head_spin(values, dur, key_times=None):
    # rotate the head about the neck
    vals = ";".join(f"{v} 0 -26" for v in values.split(";"))
    return spin(vals, dur, 0, key_times)


def magnifier(t):
    return (f'<path d="M0 0V3.5" stroke="{t["ink"]}" stroke-width="2.3"/>'
            f'<circle cx="0" cy="9" r="5.2" stroke="{t["red"]}" stroke-width="2" fill="{t["ground"]}" fill-opacity=".55"/>')


def move(values, dur, begin=0, key_times=None, attr="translate"):
    kt = f' keyTimes="{key_times}"' if key_times else ""
    return (f'<animateTransform attributeName="transform" type="{attr}" values="{values}" dur="{dur}s" '
            f'begin="{begin}s" repeatCount="indefinite"{kt}/>')


def blink(values, dur, begin=0, key_times=None):
    kt = f' keyTimes="{key_times}"' if key_times else ""
    return f'<animate attributeName="opacity" values="{values}" dur="{dur}s" begin="{begin}s" repeatCount="indefinite"{kt}/>'


F = 192  # floor line of the scene strip in a project card


def scene(kind, t):
    red, ink, mute, rule, sl = t["red"], t["ink"], t["mute"], t["rule"], t["slate"]
    b = [f'<path d="M200 {F+.5} H388" stroke="{rule}"/>']
    if kind == "roc":  # VERITAS: payments slide past a magnifier, the fraud one is lifted out
        b.append(person(t, 222, F, right=(-70, -20, spin("-70;-60;-70", 2.4), "", magnifier(t))))
        for k in range(3):
            b.append(f'<rect x="372" y="{F-9}" width="14" height="8" rx="2" fill="{mute}" fill-opacity=".55">'
                     f'{move("0 0;-126 0", 6, -2 * k)}{blink("0;1;1;0", 6, -2 * k, "0;.12;.85;1")}</rect>')
        b.append(f'<rect x="372" y="{F-9}" width="14" height="8" rx="2" fill="{red}">'
                 f'{move("0 0;-126 0;-126 0;-126 -24", 6, -1, "0;.62;.7;1")}{blink("0;1;1;1;0", 6, -1, "0;.1;.62;.9;1")}</rect>')
    elif kind == "harmonize":  # Fire Census: satellites cross, fires flicker below
        b.append(person(t, 220, F, right=(-145, -10, spin("-155;-115;-155", 7)), left=(10, 6, "", "", "")))
        for k, col in enumerate([sl, red]):
            sat = (f'<g fill="{col}"><rect x="-3.5" y="-3.5" width="7" height="7"/><rect x="-13" y="-1.8" width="8" height="3.6"/>'
                   f'<rect x="5" y="-1.8" width="8" height="3.6"/></g>')
            b.append(f'<g transform="translate(244 150)"><g>{sat}{move("0 0;140 6", 7, -3.5 * k)}'
                     f'{blink("0;1;1;0", 7, -3.5 * k, "0;.1;.85;1")}</g></g>')
        for k, fx in enumerate([300, 326, 352]):
            flame = f'<path d="M0 0 C-5 0 -5 -6 0 -12 C5 -6 5 0 0 0 Z" fill="{red}" fill-opacity=".85"/>'
            b.append(f'<g transform="translate({fx} {F})"><g>{flame}'
                     f'{move("1 1;1 1.35;1 .85;1 1.2;1 1", 1.6, -k * .5, attr="scale")}</g></g>')
    elif kind == "doc":  # SAKSHI: look from one document to the other, link the fields that disagree
        for dx_, hit_y in ((230, F - 22), (330, F - 30)):
            b.append(f'<rect x="{dx_+.5}" y="{F-44.5}" width="30" height="40" rx="2" stroke="{mute}" fill="{t["ground"]}"/>')
            for k, ww in enumerate([18, 13, 20, 11]):
                b.append(f'<rect x="{dx_+6}" y="{F-37+k*8}" width="{ww}" height="2.6" rx="1.3" fill="{mute}" fill-opacity=".6"/>')
            b.append(f'<rect x="{dx_+3}" y="{hit_y-4}" width="24" height="8" rx="1.5" stroke="{red}" stroke-width="1.5" fill="{red}" fill-opacity=".14" opacity="0">'
                     f'{blink("0;0;1;1;0", 6, 0, "0;.55;.62;.92;1")}</rect>')
        b.append(f'<path d="M257 {F-22} C280 {F-58} 310 {F-58} 333 {F-30}" stroke="{red}" stroke-width="1.5" stroke-dasharray="3 3" opacity="0">'
                 f'{blink("0;0;1;1;0", 6, 0, "0;.62;.7;.92;1")}</path>')
        b.append(person(t, 296, F, right=(-30, -20, spin("-30;-30;-70;-30", 6, 0, "0;.6;.7;1")), left=(20, 10, "", "", ""),
                        head=head_spin("-14;-14;14;14;0;0", 6, "0;.2;.32;.5;.6;1")))
    elif kind == "chat":  # DigiDojo: messages arrive, one is a scam, the figure shakes its head
        phone = f'<rect x="-3.5" y="-1" width="7" height="12" rx="1.6" fill="{ink}"/>'
        b.append(person(t, 228, F, right=(-25, -110, "", "", phone),
                        head=head_spin("0;0;-12;12;-8;0;0", 6, "0;.62;.7;.78;.86;.92;1")))
        bubbles = [(252, F - 16, 44, False, .1), (266, F - 29, 52, False, .3), (252, F - 42, 58, True, .5)]
        for bx, by, bw, scam, at in bubbles:
            kt = f"0;{at:.2f};{at+.06:.2f};.9;1"
            fill = t["ground"] if scam else t["empty"]
            stroke = red if scam else rule
            g = (f'<rect x="{bx}" y="{by}" width="{bw}" height="11" rx="5.5" fill="{fill}" stroke="{stroke}" stroke-width="{1.5 if scam else 1}"/>'
                 f'<rect x="{bx+7}" y="{by+4.2}" width="{bw-22}" height="2.6" rx="1.3" fill="{mute}" fill-opacity=".6"/>')
            if scam:
                g += f'<path d="M{bx+bw+6} {by-1} V{by+11} M{bx+bw+6} {by-1} L{bx+bw+13} {by+2} L{bx+bw+6} {by+5}" stroke="{red}" stroke-width="1.7" stroke-linejoin="round"/>'
            b.append(f'<g opacity="0">{g}{blink("0;0;1;1;0", 6, 0, kt)}</g>')
    elif kind == "matrix":  # Nexus: two sides meet in the middle and shake on the equilibrium
        shake = "-8;-78;-66;-78;-66;-78;-8"
        kt = "0;.25;.38;.5;.62;.74;1"
        b.append(person(t, 268, F, right=(-8, -12, spin(shake, 5, 0, kt))))
        b.append(person(t, 312, F, facing=-1, right=(-8, -12, spin(shake, 5, 0, kt)), hero=False))
        b.append(f'<circle cx="290" cy="{F-20}" r="7" stroke="{red}" stroke-width="1.6" opacity="0">{blink("0;0;1;0;0", 5, 0, "0;.36;.44;.72;1")}'
                 f'<animate attributeName="r" values="3;3;11;11" keyTimes="0;.36;.72;1" dur="5s" repeatCount="indefinite"/></circle>')
    elif kind == "bars":  # Sophrosyne: a weight goes on the light side and the scale levels out
        px, py = 316, F - 32
        b.append(f'<path d="M{px} {F} V{py} M{px-10} {F+.5} H{px+10}" stroke="{ink}" stroke-width="2.3" stroke-linecap="round"/>')
        pan = lambda x: f'<path d="M{x} 0 V10 M{x-8} 10 Q{x} 16 {x+8} 10 Z" stroke="{ink}" stroke-width="1.6" fill="{t["ground"]}"/>'
        weight = f'<rect x="-34" y="3" width="8" height="7" fill="{red}">{blink("0;0;1;1;0", 6, 0, "0;.3;.36;.9;1")}</rect>'
        beam = (f'<g transform="translate({px} {py})"><g>{spin("14;14;0;0;14", 6, 0, "0;.35;.5;.9;1")}'
                f'<path d="M-32 0 H32" stroke="{ink}" stroke-width="2.3" stroke-linecap="round"/>{pan(-30)}{pan(30)}'
                f'<rect x="26" y="3" width="8" height="7" fill="{sl}"/>{weight}</g></g>')
        b.append(beam)
        b.append(person(t, 252, F, right=(-60, -40, spin("-40;-75;-75;-40;-40", 6, 0, "0;.25;.4;.6;1"))))
    elif kind == "gain":  # DonorBridge: three families pass a kidney around the ring
        for k, fx in enumerate([236, 292, 348]):
            b.append(person(t, fx, F, right=(-45, -30, spin("-45;-60;-45", 3, -k)), left=(45, 30, spin("45;60;45", 3, -k)), hero=k == 0))
        heart = f'<path d="M0 3 C-6 -2 -4 -7 0 -4 C4 -7 6 -2 0 3 Z" fill="{red}"/>'
        path = f"M246 170 Q264 150 282 170 Q320 150 338 170 Q292 140 246 170"
        b.append(f'<g>{heart}<animateMotion dur="6s" repeatCount="indefinite" path="{path}"/></g>')
        for k, (fx, lab) in enumerate([(236, "A"), (292, "B"), (348, "C")]):
            b.append(text(fx + 10, F - 4, lab, 10.5, "sans mute"))
    return "".join(b)


def project_card(c, t, w=410):
    h = 206
    dx = w - 410
    b = [box(w, h, t),
         text(22, 42, c["title"], 22, "serif ink")]
    y = 64
    if c.get("badge"):
        b.append(text(22, y, c["badge"], 12.5, "sans red b"))
        y += 22
    for i, line in enumerate(c["desc"]):
        b.append(text(22, y + i * 19, line, 13.5, "sans ink"))
    b.append(text(22, 188, c["tags"], 12, "sans mute"))
    b.append(f'<g transform="translate({dx} 0)">' + chart(c["motif"], t, y1=88) + '</g>')
    val, lab = c["metric"]
    b.append(text(388 + dx, 122, val, 22, "serif ink num", "end"))
    b.append(text(388 + dx, 139, lab, 11.5, "sans mute", "end"))
    b.append(f'<g transform="translate({dx} 0)">' + scene(c["motif"], t) + '</g>')
    return svg(w, h, t, "".join(b))


# ---------------------------------------------------------------- elsewhere
def elsewhere_scene(kind, t, x0):
    red, ink, mute = t["red"], t["ink"], t["mute"]
    fl = 78
    b = [f'<path d="M{x0+24} {fl+.5} H{x0+250}" stroke="{t["rule"]}"/>']
    if kind == "elo":  # mental maths: digits of 3071 pop out of thin air
        b.append(person(t, x0 + 44, fl, right=(-160, -10, spin("-165;-130;-165", 1.5))))
        for k, ch in enumerate("3071"):
            at = .08 + k * .14
            g = text(x0 + 74 + k * 22, 52, ch, 22, "serif red num", "middle")
            b.append(f'<g opacity="0">{g}{blink("0;0;1;1;0", 6, 0, f"0;{at:.2f};{at+.06:.2f};.88;1")}'
                     f'{move("0 8;0 8;0 0;0 0;0 -4", 6, 0, f"0;{at:.2f};{at+.08:.2f};.88;1")}</g>')
        b.append(f'<g opacity="0">{text(x0 + 186, 50, "Elo", 12, "sans mute")}{blink("0;0;1;1;0", 6, 0, "0;.6;.66;.88;1")}</g>')
    elif kind == "knight":  # chess: the figure moves a knight, its target lights up
        sq, bx, by = 13, x0 + 84, fl - 39
        for r in range(3):
            for c in range(4):
                fill = t["slate2"] if (r + c) % 2 == 0 else t["ground"]
                b.append(f'<rect x="{bx+c*sq}" y="{by+r*sq}" width="{sq}" height="{sq}" fill="{fill}"/>')
        b.append(f'<rect x="{bx+.5}" y="{by+.5}" width="{4*sq-1}" height="{3*sq-1}" stroke="{t["rule"]}"/>')
        b.append(f'<rect x="{bx+sq+2}" y="{by+2}" width="{sq-4}" height="{sq-4}" stroke="{red}" stroke-width="2">{blink("0;0;1;1;0", 6, 0, "0;.5;.56;.85;1")}</rect>')
        knight = f'<circle cx="{bx+sq/2}" cy="{by+2.5*sq}" r="4.4" fill="{ink}"/>'
        b.append(f'<g>{knight}{move(f"0 0;0 0;0 {-2*sq};{sq} {-2*sq};{sq} {-2*sq};0 0", 6, 0, "0;.15;.35;.5;.85;1")}</g>')
        b.append(person(t, x0 + 58, fl, right=(-95, -20, spin("-80;-80;-100;-100;-80", 6, 0, "0;.15;.4;.85;1"))))
    else:  # Code in Place: teaching at a board while the lines of code get written
        bx, by = x0 + 86, fl - 46
        b.append(f'<rect x="{bx+.5}" y="{by+.5}" width="96" height="40" rx="2" fill="{t["ground"]}" stroke="{mute}"/>')
        for k, (ind, ww) in enumerate([(0, 46), (10, 56), (10, 34), (0, 20)]):
            col = red if k == 1 else mute
            at = .1 + k * .15
            b.append(f'<rect x="{bx+8+ind}" y="{by+7+k*8}" width="{ww}" height="3.4" rx="1.7" fill="{col}" fill-opacity="{1 if k == 1 else .65}">'
                     f'<animate attributeName="width" values="0;0;{ww};{ww};0" keyTimes="0;{at:.2f};{at+.12:.2f};.9;1" dur="7s" repeatCount="indefinite"/></rect>')
        b.append(person(t, x0 + 58, fl, right=(-115, -15, spin("-125;-100;-125", 3.5))))
    return "".join(b)


def elsewhere_strip(t):
    w, h = 840, 176
    E = P["elsewhere"]["items"]
    b = [box(w, h, t)]
    colw = w / len(E)
    for i, it in enumerate(E):
        x0 = i * colw
        if i:
            b.append(f'<path d="M{x0:.1f} 22 V{h-22}" stroke="{t["rule"]}"/>')
        b.append(elsewhere_scene(it["motif"], t, x0))
        tx = x0 + 24
        b.append(text(tx, 110, it["title"], 18, "serif ink"))
        for k, line in enumerate(it["detail"]):
            b.append(text(tx, 132 + k * 18, line, 13, "sans mute"))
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
    b = [box(w, h, t)]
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
    today_xy = None
    for i, cday in enumerate(cells):
        col, row = divmod(i, 7)
        if col > 52:
            break
        if cday and int(cday[0][8:]) <= 7 and cday[0][:7] not in seen and col < 52 and col - last_col >= 3:
            seen.add(cday[0][:7])
            last_col = col
            b.append(text(ox + col * (cell + gap), oy - 9, date.fromisoformat(cday[0]).strftime("%b"), 11, "sans mute"))
        if cday:
            today_xy = (ox + col * (cell + gap), oy + row * (cell + gap))
        L = lv(cday[1]) if cday else 0
        tip = f'<title>{cday[0]}: {cday[1]}</title>' if cday else ""
        b.append(f'<rect x="{ox+col*(cell+gap)}" y="{oy+row*(cell+gap)}" width="{cell}" height="{cell}" rx="2" '
                 f'fill="{fills[L]}" fill-opacity="{ops[L]}">{tip}</rect>')
    if today_xy:
        tx, ty = today_xy
        fx, fy = tx + 52, oy + 7 * (cell + gap) + 2
        hand = (fx - 17, fy - 24)
        b.append(person(t, fx, fy, facing=-1, right=(-70, -20, spin("-60;-60;-80;-80;-60", 5, 0, "0;.2;.45;.8;1"))))
        b.append(f'<rect x="{hand[0]-5.5:.1f}" y="{hand[1]-5.5:.1f}" width="{cell}" height="{cell}" rx="2" fill="{t["red"]}">'
                 f'{move(f"0 0;0 0;{tx-hand[0]+5.5:.1f} {ty-hand[1]+5.5:.1f};{tx-hand[0]+5.5:.1f} {ty-hand[1]+5.5:.1f}", 5, 0, "0;.2;.45;1")}'
                 f'{blink("0;1;1;1;0", 5, 0, "0;.1;.45;.85;1")}</rect>')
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
    b = [box(w, h, t),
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
         box(40, 40, t),
         f'<path transform="translate(10 10) scale({s:.4f})" d="{ic["path"]}" fill="{t["ink"]}"/>']
    return svg(40, 40, t, "".join(b))


# ---------------------------------------------------------------- README
def pic(name, alt, attrs=""):
    return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="assets/{name}-dark.svg">'
            f'<img alt="{escape(alt)}" src="assets/{name}-light.svg"{attrs}></picture>')


def readme():
    hw = ' width="100%"'
    L = [pic("header", P["name"] + ". " + " ".join(P["standfirst"]), hw), ""]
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
    (OUT / "README.md").write_text("\n".join(L))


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
