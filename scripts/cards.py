"""Profil kartlarını (başlık + istatistik + diller) GitHub GraphQL verisinden SVG olarak üretir.

Kullanım: GITHUB_TOKEN=... python3 scripts/cards.py <kullanıcı> <çıktı-dizini>
Yalnızca herkese açık, çatal olmayan depolar sayılır.
"""
import base64
import json
import os
import sys
import urllib.request
from html import escape

import card

QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    contributionsCollection { contributionCalendar { totalContributions } }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes {
        name
        stargazerCount
        defaultBranchRef { target { ... on Commit { history { totalCount } } } }
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
}
"""

MONO = "'JetBrains Mono', ui-monospace, 'SF Mono', Menlo, monospace"
# Depolarda dil olarak görünse de profilde anlamsız olanlar (üretilmiş/derleme dosyaları).
SKIP_LANGS = {"Makefile", "Batchfile", "PowerShell", "Dockerfile", "NSIS", "M4", "Roff", "Fluent", "Jinja", "Procfile"}


def fetch(login, token):
    body = json.dumps({"query": QUERY, "variables": {"login": login}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if data.get("errors"):
        raise SystemExit(f"GraphQL hatası: {data['errors']}")
    return data["data"]["user"]


BLUE = "#1b22cf"
CREAM = "#ece8cc"
ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
FONT_FILE = os.path.join(ASSETS, "card-font.woff2")
SERIF_FILE = os.path.join(ASSETS, "card-serif.woff2")
# Dil çubuğu ve lejant: renk yerine gravür taraması, koyudan açığa
FILLS = [BLUE, "url(#h1)", "url(#h2)", "url(#h3)", "url(#h4)", "none"]


def _b64(path):
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def figure(name, x, y, w, h):
    """Krem zeminli gravür (assets/card-*.png), iki kat çözünürlükte."""
    return (f'  <image x="{x}" y="{y}" width="{w}" height="{h}" '
            f'href="data:image/png;base64,{_b64(os.path.join(ASSETS, name))}"/>')


def hatch(name, gap, width, cross=False):
    """45 derece tarama; cross çapraz tarama ekler."""
    lines = f'<path d="M0 0H{gap}" stroke="{BLUE}" stroke-width="{width * 2}"/>'
    if cross:
        lines += f'<path d="M0 0V{gap}" stroke="{BLUE}" stroke-width="{width * 2}"/>'
    return f'<pattern id="{name}" width="{gap}" height="{gap}" patternUnits="userSpaceOnUse" patternTransform="rotate(-45)">{lines}</pattern>'


def frame(width, height, title, inner):
    """Başlık kartıyla aynı dil: krem kâğıt, kobalt çift çerçeve, Bodoni başlık."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">
  <style>@font-face{{font-family:T;src:url(data:font/woff2;base64,{_b64(FONT_FILE)}) format('woff2')}}@font-face{{font-family:S;src:url(data:font/woff2;base64,{_b64(SERIF_FILE)}) format('woff2')}}text{{font-family:T,{MONO};fill:{BLUE};white-space:pre}}.s{{font-family:S,'Bodoni Moda',Didot,serif}}</style>
  <defs>{hatch("h1", 3, .55, True)}{hatch("h2", 3, .6)}{hatch("h3", 4, .5)}{hatch("h4", 6, .4)}</defs>
  <rect width="{width}" height="{height}" fill="{CREAM}"/>
{inner}
  <text class="s" x="22" y="37" font-size="24">{escape(title)}</text>
  <rect x="5" y="5" width="{width - 10}" height="{height - 10}" fill="none" stroke="{BLUE}" stroke-width="2"/>
  <rect x="9.5" y="9.5" width="{width - 19}" height="{height - 19}" fill="none" stroke="{BLUE}"/>
</svg>
"""


def stats_card(user):
    repos = user["repositories"]
    cc = user["contributionsCollection"]
    commits = sum(
        (n["defaultBranchRef"] or {}).get("target", {}).get("history", {}).get("totalCount", 0)
        for n in repos["nodes"]
    )
    rows = [
        ("ORIGINAL REPOS", repos["totalCount"]),
        ("COMMITS ACROSS REPOS", commits),
        ("CONTRIBUTIONS, LAST YEAR", cc["contributionCalendar"]["totalContributions"]),
    ]
    lines = [figure("card-march.png", 12, 111, 376, 74)]  # adım adım: yürüyen penguenler
    for i, (label, value) in enumerate(rows):
        y = 62 + i * 21
        lines.append(
            f'  <path d="M22 {y - 14.5}H378" stroke="{BLUE}"/>'
            f'<text x="22" y="{y}" font-size="11" letter-spacing="1.5">{label}</text>'
            f'<text class="s" x="378" y="{y + .5}" text-anchor="end" font-size="16">{value:,}</text>'
        )
    return frame(400, 196, "Activity", "\n".join(lines))


def language_totals(user):
    """Herkese açık, çatal olmayan depolardaki toplam bayt, dil başına."""
    totals = {}
    for repo in user["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            if name in SKIP_LANGS:
                continue
            totals[name] = totals.get(name, 0) + edge["size"]
    return totals


def langs_card(user):
    totals = language_totals(user)
    top = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)[:6]
    whole = sum(size for _, size in top)
    if not whole:
        return frame(400, 196, "Languages", f'  <text x="26" y="80" font-size="13">No public code yet.</text>')

    # Sol sütun: çubuk ve lejant; sağda listeye bakan maskot
    bar, x = [], 24.0
    for i, (name, size) in enumerate(top):
        w = 176 * size / whole
        fill = FILLS[i] if FILLS[i] != "none" else CREAM
        bar.append(f'<rect x="{x:.2f}" y="52" width="{w:.2f}" height="14" fill="{fill}"/>')
        x += w
        if i < len(top) - 1:
            bar.append(f'<path d="M{x:.2f} 52v14" stroke="{BLUE}"/>')
    bar.append(f'<rect x="23.5" y="51.5" width="177" height="15" fill="none" stroke="{BLUE}" stroke-width="1.5"/>')
    legend = []
    for i, (name, size) in enumerate(top):
        ly = 92 + i * 17
        legend.append(
            f'  <rect x="24" y="{ly - 9}" width="10" height="10" fill="{FILLS[i]}" stroke="{BLUE}"/>'
            f'<text x="42" y="{ly}" font-size="12">{escape(name)}</text>'
            f'<text x="200" y="{ly}" text-anchor="end" font-size="12">{100 * size / whole:.1f}%</text>'
        )
    penguin = figure("card-penguin.png", 228, 13, 162, 173)
    return frame(400, 196, "Languages", penguin + "\n" + "\n".join(bar) + "\n" + "\n".join(legend))


def header_card(login, user):
    with open(os.path.join(ASSETS, "card-figure.png"), "rb") as f:
        figure_png = f.read()
    return card.build("omer.deb", _b64(FONT_FILE), _b64(SERIF_FILE), figure_png,
                      card.live(login, user, language_totals(user)))


def main():
    login, out = sys.argv[1], sys.argv[2]
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("GITHUB_TOKEN gerekli")
    user = fetch(login, token)
    os.makedirs(out, exist_ok=True)
    for name, svg in (("card.svg", header_card(login, user)), ("stats.svg", stats_card(user)), ("langs.svg", langs_card(user))):
        with open(os.path.join(out, name), "w", encoding="utf-8") as f:
            f.write(svg)
    print(f"{out}: card.svg, stats.svg, langs.svg yazıldı")


if __name__ == "__main__":
    main()
