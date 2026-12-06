#!/usr/bin/env python3
"""
Draws the README's "GitHub stats" and "Most used languages" cards as animated
SVGs in the portfolio theme (black + lime). Runs in the profile workflow every
12 hours, so the README no longer depends on a shared public stats service.

Usage:  GITHUB_TOKEN=... GH_USER=DhiaAllagui python3 profile_stats.py <out_dir>
Standard library only.
"""
import json
import os
import sys
import urllib.request
from html import escape
from pathlib import Path

USER = os.environ.get("GH_USER", "DhiaAllagui")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "dist")

BG, BORDER, TEXT, MUTED, DIM, LIME = "#0b0b0b", "#2c2c2c", "#f5f5f5", "#8a8a8a", "#1f1f1f", "#dde03f"
LANG_COLORS = ["#dde03f", "#f5f5f5", "#a6a82e", "#eef08a", "#929292", "#6d6f20", "#c4c4c4", "#4a4a4a"]
SANS = "'Segoe UI', -apple-system, BlinkMacSystemFont, 'Helvetica Neue', Ubuntu, Arial, sans-serif"
MONO = "'JetBrains Mono', 'Cascadia Code', 'SF Mono', Menlo, Consolas, 'DejaVu Sans Mono', monospace"
CSS = f"""
.sans{{font-family:{SANS}}}.mono{{font-family:{MONO}}}
@keyframes rise{{from{{opacity:0;transform:translateY(6px)}}to{{opacity:1;transform:translateY(0)}}}}
.rise{{opacity:0;animation:rise .6s cubic-bezier(.2,.8,.2,1) forwards}}
@keyframes ring{{from{{stroke-dashoffset:var(--c)}}}}
.ring{{animation:ring 1.4s cubic-bezier(.2,.8,.2,1) .2s both}}
@keyframes pulse{{0%,100%{{opacity:.35}}50%{{opacity:1}}}}
.pulse{{animation:pulse 2.2s ease-in-out infinite}}
@media (prefers-reduced-motion: reduce){{*{{animation-duration:.01s!important;animation-delay:0s!important;animation-iteration-count:1!important}}}}
"""


def api(url, body=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": f"bearer {TOKEN}", "User-Agent": "profile-stats",
                                          "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


QUERY = """query($login:String!){ user(login:$login){
  followers{totalCount}
  pullRequests{totalCount}
  issues{totalCount}
  repositories(ownerAffiliations:OWNER, isFork:false, privacy:PUBLIC, first:100){
    totalCount
    nodes{ stargazerCount languages(first:10, orderBy:{field:SIZE, direction:DESC}){ edges{ size node{ name } } } }
  }
  contributionsCollection{
    totalCommitContributions restrictedContributionsCount
    contributionCalendar{ totalContributions weeks{ contributionDays{ contributionCount } } }
  }
}}"""


def collect():
    data = api("https://api.github.com/graphql", {"query": QUERY, "variables": {"login": USER}})
    if data.get("errors") or not data.get("data", {}).get("user"):
        raise SystemExit(f"GraphQL error: {data.get('errors')}")
    u = data["data"]["user"]
    repos = u["repositories"]["nodes"]
    langs = {}
    for r in repos:
        for e in r["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    cc = u["contributionsCollection"]
    days = [d["contributionCount"] for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    return {
        "stars": sum(r["stargazerCount"] for r in repos),
        "commits": cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
        "prs": u["pullRequests"]["totalCount"],
        "issues": u["issues"]["totalCount"],
        "repos": u["repositories"]["totalCount"],
        "followers": u["followers"]["totalCount"],
        "contributions": cc["contributionCalendar"]["totalContributions"],
        "active_days": sum(1 for d in days if d > 0),
        "total_days": max(len(days), 1),
        "langs": sorted(langs.items(), key=lambda kv: -kv[1]),
    }


def k(n):
    return f"{n / 1000:.1f}k".replace(".0k", "k") if n >= 1000 else str(n)


def card(w, h, label, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="{escape(label)}"><title>{escape(label)}</title><style>{CSS}</style>'
            f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="14" fill="{BG}" stroke="{BORDER}"/>{body}</svg>\n')


def header(w, title, right):
    return (f'<circle cx="28" cy="31" r="4" fill="{LIME}" class="pulse"/>'
            f'<text x="40" y="36" class="sans" font-size="15" font-weight="700" fill="{TEXT}">{escape(title)}</text>'
            f'<text x="{w - 24}" y="35" text-anchor="end" class="mono" font-size="11" fill="{MUTED}">{escape(right)}</text>')


def stats_card(s):
    W, H = 460, 200
    metrics = [("Total stars", s["stars"]), ("Commits · last 12 mo", s["commits"]),
               ("Pull requests", s["prs"]), ("Issues", s["issues"]),
               ("Public repos", s["repos"]), ("Followers", s["followers"])]
    b = [header(W, "GitHub stats", "@" + USER)]
    for i, (label, val) in enumerate(metrics):
        x, y = 24 + (i % 2) * 140, 74 + (i // 2) * 45
        b.append(f'<g class="rise" style="animation-delay:{0.1 + i * 0.08:.2f}s">'
                 f'<text x="{x}" y="{y}" class="sans" font-size="21" font-weight="700" fill="{LIME}">{k(val)}</text>'
                 f'<text x="{x}" y="{y + 16}" class="sans" font-size="11" fill="{MUTED}">{escape(label)}</text></g>')
    cx, cy, r = W - 86, 112, 50
    circ = 2 * 3.14159265 * r
    p = s["active_days"] / s["total_days"]
    off = circ * (1 - max(p, 0.02))
    b.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{DIM}" stroke-width="8"/>')
    b.append(f'<circle class="ring" cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{LIME}" stroke-width="8" stroke-linecap="round" '
             f'stroke-dasharray="{circ:.1f}" stroke-dashoffset="{off:.1f}" style="--c:{circ:.1f}" transform="rotate(-90 {cx} {cy})"/>')
    b.append(f'<g class="rise" style="animation-delay:.5s">'
             f'<text x="{cx}" y="{cy + 2}" text-anchor="middle" class="sans" font-size="24" font-weight="700" fill="{TEXT}">{k(s["contributions"])}</text>'
             f'<text x="{cx}" y="{cy + 19}" text-anchor="middle" class="sans" font-size="10.5" fill="{MUTED}">contributions</text>'
             f'<text x="{cx}" y="{cy + r + 24}" text-anchor="middle" class="mono" font-size="10.5" fill="{MUTED}">'
             f'{s["active_days"]} active days · 12 mo</text></g>')
    return card(W, H, f"GitHub stats for {USER}", "".join(b))


def langs_card(s):
    W, H = 360, 200
    grand = sum(v for _, v in s["langs"]) or 1
    langs = [(n, v) for n, v in s["langs"] if v / grand >= 0.005][:8]
    total = sum(v for _, v in langs) or 1
    b = [header(W, "Most used languages", "by code size")]
    bx, by, bw, bh = 24, 58, W - 48, 10
    b.append(f'<defs><clipPath id="bar"><rect x="{bx}" y="{by}" width="0" height="{bh}" rx="5">'
             f'<animate attributeName="width" from="0" to="{bw}" dur="1.2s" begin=".2s" fill="freeze" calcMode="spline" '
             f'keyTimes="0;1" keySplines=".2 .8 .2 1"/></rect></clipPath></defs>')
    b.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="5" fill="{DIM}"/>')
    x, segs = bx, []
    for i, (name, v) in enumerate(langs):
        w = bw * v / total
        segs.append(f'<rect x="{x:.2f}" y="{by}" width="{w + 0.5:.2f}" height="{bh}" fill="{LANG_COLORS[i]}"/>')
        x += w
    b.append(f'<g clip-path="url(#bar)">{"".join(segs)}</g>')
    for i, (name, v) in enumerate(langs):
        col, row = i % 2, i // 2
        lx, ly = 24 + col * 164, 98 + row * 25
        b.append(f'<g class="rise" style="animation-delay:{0.3 + i * 0.07:.2f}s">'
                 f'<circle cx="{lx + 5}" cy="{ly - 4}" r="5" fill="{LANG_COLORS[i]}"/>'
                 f'<text x="{lx + 17}" y="{ly}" class="sans" font-size="12.5" fill="{TEXT}">{escape(name)}</text>'
                 f'<text x="{lx + 150}" y="{ly}" text-anchor="end" class="mono" font-size="11" fill="{MUTED}">{100 * v / total:.1f}%</text></g>')
    return card(W, H, f"Most used languages for {USER}", "".join(b))


def main():
    s = collect()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "stats.svg").write_text(stats_card(s), encoding="utf-8")
    (OUT / "top-langs.svg").write_text(langs_card(s), encoding="utf-8")
    print(json.dumps({k_: v for k_, v in s.items() if k_ != "langs"}), [n for n, _ in s["langs"][:8]])


if __name__ == "__main__":
    main()
