"""Yıldız, indirme ve sürüm rozetlerini SVG olarak üretir; README'ler bunları `output` dalından okur.

shields.io'nun GitHub sayıları takılınca rozetlerin yerinde yalnız yazı kalıyordu (2026-12-27).

Kullanım: GITHUB_TOKEN=... python3 scripts/badges.py <kullanıcı> <çıktı-dizini>
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from html import escape

# depo -> yıldız rozetinin rengi (profil tablosu)
REPOS = {
    "skydive-linux": "#3a8bff",
    "computer-use-linux": "#f2922b",
    "drowse": "#E37664",
    "zen-browser-lite": "#E37664",  # drowse'un eski adı; ana dalındaki README hâlâ bu dosyaları okuyor
    "nexguard": "#22d3ee",
    "colab-llm-launcher": "#a78bfa",
    "nexsearch": "#94a3b8",
}
# İndirme sayılan paketler; özet dosyaları, kurulum betikleri ve videolar sayılmaz.
PACKAGES = (".deb", ".rpm", ".pkg.tar.zst", ".appimage", ".exe", ".msi", ".dmg", ".zip", ".tar.xz", ".tar.gz", ".whl")
# Verdana 11 px harf genişlikleri; listede olmayan harf 7 px sayılır.
WIDTHS = {**dict.fromkeys("ijl.,:' ", 3.6), **dict.fromkeys("frt-", 4.6), "s": 5.8, "e": 6.5, "a": 6.5, **dict.fromkeys("mwMW", 10.2), **dict.fromkeys("0123456789", 7.0)}


def get(path, token, accept="application/vnd.github+json"):
    req = urllib.request.Request(f"https://api.github.com/{path}", headers={"Authorization": f"bearer {token}", "Accept": accept})
    for wait in (2, 5, 10, None):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.URLError as e:
            # GitHub arada bir 5xx verir; 4xx tekrar denemekle geçmez.
            if wait is None or getattr(e, "code", 500) < 500:
                raise
            time.sleep(wait)


def short(n):
    """1234 -> 1.2k"""
    if n < 1000:
        return str(n)
    value, unit = (n / 1000, "k") if n < 999_950 else (n / 1_000_000, "M")
    return f"{value:.1f}".removesuffix(".0") + unit


def downloads(releases):
    return sum(a["download_count"] for r in releases for a in r["assets"] if a["name"].lower().endswith(PACKAGES))


def width(text):
    return round(sum(WIDTHS.get(c, 7.0) for c in text)) + 10


def on(color):
    """Zemin açıksa koyu yazı."""
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return "#10131a" if (r * 299 + g * 587 + b * 114) / 1000 > 150 else "#fff"


def badge(label, value, color):
    left = width(label) if label else 0
    right = width(value)
    total = left + right
    title = escape(f"{label}: {value}" if label else value)
    parts = [f'<rect width="{left}" height="20" fill="#555"/>'] if label else []
    parts.append(f'<rect x="{left}" width="{right}" height="20" fill="{color}"/>')
    if label:
        parts.append(f'<text x="{left / 2}" y="14" fill="#fff" textLength="{left - 10}">{escape(label)}</text>')
    parts.append(f'<text x="{left + right / 2}" y="14" fill="{on(color)}" textLength="{right - 10}">{escape(value)}</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{total}" height="20" role="img" aria-label="{title}"><title>{title}</title>'
            f'<clipPath id="r"><rect width="{total}" height="20" rx="3"/></clipPath>'
            f'<g clip-path="url(#r)" text-anchor="middle" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" font-size="11">{"".join(parts)}</g></svg>\n')


def badges(repo, stars, releases, color):
    """Dosya adı -> SVG. İndirme ve sürüm yalnız sürümü olan depoda."""
    made = {
        f"{repo}-stars.svg": badge("stars", short(stars), "#1f6feb"),
        f"{repo}-stars-only.svg": badge("", short(stars), color),
    }
    if releases:
        count = short(downloads(releases))
        made[f"{repo}-downloads.svg"] = badge("downloads", count, "#16a34a")
        made[f"{repo}-downloads-tr.svg"] = badge("indirme", count, "#16a34a")
        latest = next((r["tag_name"] for r in releases if not r["prerelease"] and not r["draft"]), releases[0]["tag_name"])
        made[f"{repo}-release.svg"] = badge("release", latest, color)
    return made


def clones_badge(data):
    return badge(data["label"].lower(), str(data["message"]), "#" + data["color"])


def main():
    login, out = sys.argv[1:3]
    token = os.environ["GITHUB_TOKEN"]
    os.makedirs(out, exist_ok=True)
    for repo, color in REPOS.items():
        stars = get(f"repos/{login}/{repo}", token)["stargazers_count"]
        releases, page = [], 1
        while more := get(f"repos/{login}/{repo}/releases?per_page=100&page={page}", token):
            releases += more
            page += 1
        for name, svg in badges(repo, stars, releases, color).items():
            with open(os.path.join(out, name), "w") as f:
                f.write(svg)
            print(name)
    # Tekil klon sayısını computer-use-linux kendi `badges` dalında biriktirir.
    clones = get(f"repos/{login}/computer-use-linux/contents/clones.json?ref=badges", token, "application/vnd.github.raw+json")
    with open(os.path.join(out, "computer-use-linux-clones.svg"), "w") as f:
        f.write(clones_badge(clones))
    print("computer-use-linux-clones.svg")


if __name__ == "__main__":
    main()
