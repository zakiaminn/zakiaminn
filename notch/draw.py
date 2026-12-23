"""Draw the notch at the top of the README: a year of GitHub contributions
inside a notch that opens like BetterNotchOut's.

    GITHUB_TOKEN=... python3 notch/draw.py notch.svg

Plain Python, nothing to install. GitHub shows README images through <img>,
where an SVG can't load fonts, so glyphs.json holds the letters as outlines.
.github/workflows/notch.yml runs this once a day.
"""
import json
import os
import sys
import urllib.request
from datetime import date
from pathlib import Path

LOGIN = "zakiaminn"
W, H = 840, 320
NIGHT, CHALK, SULFUR, DIM = "#0B0B08", "#FAFAF9", "#DCEC3A", "#A3A196"
SHADES = ["#23231C", "#4F5618", "#838F22", "#B3C12E", "#DCEC3A"]
MARK = "M1 4 5.62 4 5.62 6 3.31 10 5.46 10 8.93 4 10.08 4 14.7 12 12.39 12 9.51 7 6.62 12 1 12 1 10 3.31 6 1 6Z"
OPENS = .7  # seconds until the notch opens

FACES = json.loads((Path(__file__).parent / "glyphs.json").read_text(encoding="utf-8"))["faces"]


# ---- data

def fetch(token):
    query = """query($login: String!) { user(login: $login) { contributionsCollection { contributionCalendar {
      totalContributions weeks { contributionDays { date contributionCount } } } } } }"""
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": {"login": LOGIN}}).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json", "User-Agent": f"{LOGIN}-readme"})
    with urllib.request.urlopen(req, timeout=30) as res:
        body = json.load(res)
    if body.get("errors"):
        raise SystemExit(f"GitHub said no: {body['errors']}")
    return read(body["data"]["user"]["contributionsCollection"]["contributionCalendar"])


def read(calendar):
    weeks = [[(date.fromisoformat(d["date"]), d["contributionCount"]) for d in w["contributionDays"]] for w in calendar["weeks"]]
    return calendar["totalContributions"], [w for w in weeks if w]


def shader(days):
    """0 for an empty day, then 1 to 4 by quarter of the active days, close to how GitHub shades its own graph."""
    active = sorted(n for _, n in days if n)
    cuts = [active[int(len(active) * q)] for q in (.25, .5, .75)] if active else []
    return lambda n: SHADES[1 + sum(n >= c for c in cuts)] if n else SHADES[0]


# ---- drawing

def num(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


class Pen:
    def __init__(self):
        self.out, self.used = [], {}

    def add(self, s):
        self.out.append(s)

    def rect(self, x, y, w, h, fill, rx=0):
        self.add(f'<rect x="{num(x)}" y="{num(y)}" width="{num(w)}" height="{num(h)}" rx="{num(rx)}" fill="{fill}"/>')

    @staticmethod
    def run(s, face):
        f, x, places = FACES[face], 0, []
        for i, c in enumerate(s):
            x += f["kern"].get(s[i - 1] + c, 0) if i else 0
            places.append((c, x))
            x += f["glyphs"][c][0]
        return places, x / f["upem"]

    def width(self, s, size, face):
        return self.run(s, face)[1] * size

    def text(self, s, x, y, size, color, face="bri500", anchor="start"):
        places, w = self.run(s, face)
        if anchor == "end":
            x -= w * size
        k, uses = size / FACES[face]["upem"], []
        for c, gx in places:
            if FACES[face]["glyphs"][c][1]:
                gid = self.used.setdefault((face, c), f"g{len(self.used)}")
                uses.append(f'<use href="#{gid}" x="{num(gx)}"/>')
        self.add(f'<g fill="{color}" transform="translate({num(x)} {num(y)}) scale({k:.5f} -{k:.5f})">{"".join(uses)}</g>')
        return x + w * size

    def figure(self, n, x, y, size, color):
        """A big number. Spline is a mono, so its comma sits in a full-width cell: close that up."""
        for i, part in enumerate(f"{n:,}".split(",")):
            if i:
                self.text(",", x - size * .17, y, size, color, "spl500")
                x += size * .26
            for j, c in enumerate(part):
                x = self.text(c, x, y, size, color, "spl500") - (size * .04 if j < len(part) - 1 else 0)
        return x

    def svg(self, title):
        defs = "".join(f'<path id="{i}" d="{FACES[f]["glyphs"][c][1]}"/>' for (f, c), i in self.used.items())
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
                f'aria-label="{title}">\n<title>{title}</title>\n<defs>{defs}</defs>\n' + "\n".join(self.out) + "\n</svg>\n")


def outline(w, h, r, f):
    """A notch: flush with the top edge, flared shoulders, round bottom corners."""
    a, b, k = W / 2 - w / 2, W / 2 + w / 2, .4477
    pts = [("M", a - f, -1), ("L", a - f, 0), ("C", a - f * k, 0, a, f * k, a, f), ("L", a, h - r),
           ("C", a, h - r * k, a + r * k, h, a + r, h), ("L", b - r, h), ("C", b - r * k, h, b, h - r * k, b, h - r),
           ("L", b, f), ("C", b, f * k, b + f * k, 0, b + f, 0), ("L", b + f, -1)]
    return "".join(c + " ".join(num(v) for v in p) for c, *p in pts) + "Z"


def panel(p, opened, closed):
    big, small, dur = outline(*opened, 30, 14), outline(*closed, 12, 8), OPENS + .55
    p.add(f'<path class="still" d="{big}"/>')
    p.add(f'<path class="morph" d="{big}"><animate attributeName="d" dur="{dur}s" fill="freeze" calcMode="spline" '
          f'keyTimes="0;{OPENS / dur:.3f};1" keySplines="0 0 1 1;.32 .72 0 1" values="{small};{small};{big}"/></path>')


def fade(at, dur=.3, out=False):
    """Fade the parent in (or out) at a given second. Safari runs <animate> inside an <img> but not CSS
    animations, and with no animation at all the parent just keeps its own opacity."""
    end = at + dur
    a, b = (1, 0) if out else (0, 1)
    return (f'<animate attributeName="opacity" dur="{end:.3f}s" fill="freeze" calcMode="spline" values="{a};{a};{b}" '
            f'keyTimes="0;{at / end:.3f};1" keySplines="0 0 1 1;.23 1 .32 1"/>')


def grid(p, weeks, shade, x0, y0, pitch, cell, rx, label):
    starts = []  # (column, first day) wherever a new month begins
    for i, week in enumerate(weeks):
        if not starts or week[0][0].month != starts[-1][1].month:
            starts.append((i, week[0][0]))
    end, names = x0 + len(weeks) * pitch, []
    for j, (i, d) in enumerate(starts):
        x, w = x0 + i * pitch, p.width(f"{d:%b}", label, "bri500")
        room = x0 + starts[j + 1][0] * pitch if j + 1 < len(starts) else end + label * .3
        if x + w + label * .25 <= room:  # skip a month with too few weeks for its name
            names.append((i, f"{d:%b}"))
    names = dict(names)
    for i, week in enumerate(weeks):
        x = x0 + i * pitch
        p.add(f'<g>{fade(OPENS + .4 + i * .012)}')
        if i in names:
            p.text(names[i], x, y0 - label * .65, label, DIM)
        for d, n in week:
            p.rect(x, y0 + (d.weekday() + 1) % 7 * pitch, cell, cell, shade(n), rx)
        p.add("</g>")


def draw(total, weeks):
    days = [d for w in weeks for d in w]
    shade = shader(days)
    best, most = max(days, key=lambda d: d[1])
    today = days[-1][0]
    p = Pen()
    p.add(f"""<style>
.narrow,.still{{display:none}}
@media (max-width:520px){{.wide{{display:none}}.narrow{{display:inline}}}}
@media (prefers-reduced-motion:reduce){{.morph,.shut{{display:none}}.still{{display:inline}}}}
</style>
<clipPath id="screen"><rect width="{W}" height="{H}" rx="16"/></clipPath>
<g clip-path="url(#screen)">
<rect width="{W}" height="{H}" fill="#E9F47C"/>
<circle cx="786" cy="104" r="26" fill="#FAFAF0"/>
<path d="M0 176C120 128 230 150 360 186S640 214 840 140V320H0Z" fill="{SULFUR}"/>
<path d="M0 236C150 262 250 196 420 214S700 282 840 218V320H0Z" fill="#B7C62C"/>
<path d="M0 286C140 246 300 292 470 280S740 252 840 290V320H0Z" fill="#7F8B1C"/>""")

    # wide: the whole year
    p.add('<g class="wide">')
    p.add(f'<path transform="translate(18 9)" fill="{NIGHT}" d="{MARK}"/>')
    p.text("Zaki", 44, 22, 14, NIGHT, "bri700")
    p.text(f"{today:%b} {today.day}", W - 20, 22, 14, NIGHT, anchor="end")
    panel(p, (640, 236), (212, 34))
    p.add(f'<g class="shut" opacity="0">{fade(OPENS, .15, out=True)}')
    p.rect(326, 8, 18, 18, SULFUR, 5)
    for i, h in enumerate((6, 12, 8, 14)):
        p.rect(494 + i * 5, 17 - h / 2, 3, h, SULFUR, 1.5)
    p.add(f'</g><g>{fade(OPENS + .3)}')
    p.rect(210, 11, 44, 32, "#2A2A26", 16)
    for x, y in ((225, 20), (234, 20), (225, 29), (234, 29)):
        p.rect(x, y, 6, 6, CHALK, 1.5)
    p.add(f'<g fill="none" stroke="{DIM}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
          '<path d="M131 27l8-7 8 7v7h-16zM181 33V21l8-2v12M276 20v-1.500h6v1.500M686 22h12M702 22h2M686 32h2M692 32h12"/>'
          '<rect x="272" y="20" width="14" height="15" rx="3"/><circle cx="179" cy="33" r="2.2"/><circle cx="187" cy="31" r="2.2"/>'
          '<circle cx="700" cy="22" r="2.200"/><circle cx="690" cy="32" r="2.200"/></g></g>')
    grid(p, weeks[-53:], shade, 129, 80, 11, 9, 2, 12)
    p.add(f'<g>{fade(OPENS + .55)}')
    x = p.figure(total, 128, 204, 32, CHALK)
    p.text("contributions in the last year", x + 12, 204, 16, CHALK)
    if most:
        p.text(f"Busiest day: {best:%b} {best.day}, with {most:,}", 710, 204, 14, DIM, "bri400", "end")
    p.add("</g></g>")

    # narrow: phones get the last six months, drawn twice the size
    p.add('<g class="narrow">')
    panel(p, (660, 292), (260, 44))
    grid(p, weeks[-27:], shade, 124, 62, 22, 18, 4, 28)
    p.add(f'<g>{fade(OPENS + .55)}')
    x = p.figure(total, 123, 264, 46, CHALK)
    p.text("contributions this year", x + 16, 264, 34, CHALK)
    p.add("</g></g>\n</g>")
    busiest = f" The busiest day was {best:%B} {best.day}, with {most:,}." if most else ""
    return p.svg(f"A MacBook notch opens to show {total:,} contributions in the last year.{busiest}")


if __name__ == "__main__":
    if len(sys.argv) != 2 or not os.environ.get("GITHUB_TOKEN"):
        raise SystemExit("usage: GITHUB_TOKEN=... python3 notch/draw.py notch.svg")
    total, weeks = fetch(os.environ["GITHUB_TOKEN"])
    if not weeks:
        raise SystemExit("GitHub sent no contribution days, so the old drawing stays")
    Path(sys.argv[1]).write_text(draw(total, weeks), encoding="utf-8")
    print(f"{total:,} contributions up to {weeks[-1][-1][0]}")
