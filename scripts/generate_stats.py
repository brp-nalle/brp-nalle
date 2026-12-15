"""Build stats.svg from the public contribution calendar (private counts included
when "show private contributions" is on). Needs only GITHUB_TOKEN; names no repos."""
import json
import os
import sys
import urllib.request
from datetime import date, timedelta
from pathlib import Path

USER = os.environ.get("STATS_USER", "brp-nalle")
TOKEN = os.environ["GITHUB_TOKEN"]
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "stats.svg")

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { contributionCount date weekday } }
      }
    }
  }
}"""

WEEKDAYS = ["söndag", "måndag", "tisdag", "onsdag", "torsdag", "fredag", "lördag"]


def fetch():
    body = json.dumps({"query": QUERY, "variables": {"login": USER}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise SystemExit(f"GraphQL error: {data['errors']}")
    return data["data"]["user"]["contributionsCollection"]


def streaks(days):
    longest = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] > 0 else 0
        longest = max(longest, run)
    current = 0
    today = date.today().isoformat()
    for d in reversed(days):
        if d["contributionCount"] > 0:
            current += 1
        elif d["date"] == today and current == 0:
            continue  # today not started yet does not break the streak
        else:
            break
    return longest, current


def fmt(n):
    return f"{n:,}".replace(",", " ")


def build(cc):
    cal = cc["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    total = cal["totalContributions"]
    private = cc["restrictedContributionsCount"]
    longest, current = streaks(days)
    per_day = [0] * 7
    for d in days:
        per_day[d["weekday"]] += d["contributionCount"]
    best_day = WEEKDAYS[per_day.index(max(per_day))]
    active_days = sum(1 for d in days if d["contributionCount"] > 0)

    weeks = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in cal["weeks"]][-52:]
    peak = max(weeks) or 1
    bar_w, gap, x0, base, h = 6, 2.5, 25, 215, 50
    bars = "".join(
        f'<rect x="{x0 + i * (bar_w + gap)}" y="{base - max(2, round(v / peak * h))}" '
        f'width="{bar_w}" height="{max(2, round(v / peak * h))}" rx="1.5" fill="#7aa2f7" '
        f'opacity="{0.35 + 0.65 * v / peak:.2f}"/>'
        for i, v in enumerate(weeks)
    )

    rows = [
        ("Bidrag senaste året", fmt(total)),
        ("varav i privata repon", fmt(private)),
        ("Aktiva dagar", f"{active_days} av {len(days)}"),
        ("Längsta streak", f"{longest} dagar"),
        ("Nuvarande streak", f"{current} dagar"),
        ("Mest aktiva dag", best_day),
    ]
    text = ""
    for i, (label, value) in enumerate(rows):
        col, row = divmod(i, 3)
        x = 25 + col * 235
        y = 70 + row * 26
        text += (
            f'<text x="{x}" y="{y}" class="l">{label}</text>'
            f'<text x="{x + 205}" y="{y}" class="v" text-anchor="end">{value}</text>'
        )

    updated = date.today().isoformat()
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="500" height="240" viewBox="0 0 500 240" role="img" aria-label="GitHub-aktivitet för {USER}: {total} bidrag senaste året">
<style>
.t{{font:600 17px 'Segoe UI',Ubuntu,sans-serif;fill:#70a5fd}}
.l{{font:400 13px 'Segoe UI',Ubuntu,sans-serif;fill:#a9b1d6}}
.v{{font:600 13px 'Segoe UI',Ubuntu,sans-serif;fill:#bb9af7}}
.s{{font:400 10px 'Segoe UI',Ubuntu,sans-serif;fill:#565f89}}
</style>
<rect width="500" height="240" rx="6" fill="#1a1b27"/>
<text x="25" y="36" class="t">GitHub-aktivitet – senaste året</text>
{text}
<text x="25" y="152" class="s">Bidrag per vecka</text>
{bars}
<text x="475" y="232" class="s" text-anchor="end">Uppdaterad {updated}</text>
</svg>
"""


# A card styled like GitHub's pinned-repository card, summing the private work.
THEMES = {
    "light": {"bg": "#ffffff", "border": "#d1d9e0", "link": "#0969da", "fg": "#59636e", "badge": "#59636e"},
    "dark": {"bg": "#0d1117", "border": "#3d444d", "link": "#4493f8", "fg": "#9198a1", "badge": "#9198a1"},
}
LOCK = ("M4 4a4 4 0 0 1 8 0v2h.25c.966 0 1.75.784 1.75 1.75v5.5A1.75 1.75 0 0 1 12.25 15h-8.5"
        "A1.75 1.75 0 0 1 2 13.25v-5.5C2 6.784 2.784 6 3.75 6H4Zm8.25 3.5h-8.5a.25.25 0 0 0-.25.25v5.5"
        "c0 .138.112.25.25.25h8.5a.25.25 0 0 0 .25-.25v-5.5a.25.25 0 0 0-.25-.25ZM10.5 6V4a2.5 2.5 0 1 0-5 0v2Z")


def private_card(cc, theme):
    c = THEMES[theme]
    private = cc["restrictedContributionsCount"]
    days = [d for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    active = sum(1 for d in days if d["contributionCount"] > 0)
    font = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="440" height="116" viewBox="0 0 440 116" role="img" aria-label="brp / privat arbete: {private} bidrag senaste året">
<rect x="0.5" y="0.5" width="439" height="115" rx="6" fill="{c['bg']}" stroke="{c['border']}"/>
<path d="{LOCK}" transform="translate(16 17)" fill="{c['fg']}"/>
<text x="40" y="30" font-family="{font}" font-size="14" font-weight="600" fill="{c['link']}">brp / privat arbete</text>
<rect x="370.5" y="16.5" width="53" height="19" rx="9.5" fill="none" stroke="{c['border']}"/>
<text x="397" y="30" font-family="{font}" font-size="12" font-weight="500" fill="{c['badge']}" text-anchor="middle">Private</text>
<text x="16" y="62" font-family="{font}" font-size="12" fill="{c['fg']}">Kvalitetssäkring och produktarbete i BRP Systems privata repon.</text>
<circle cx="22" cy="92" r="6" fill="#2da44e"/>
<text x="34" y="96" font-family="{font}" font-size="12" fill="{c['fg']}">{fmt(private)} bidrag senaste året</text>
<text x="200" y="96" font-family="{font}" font-size="12" fill="{c['fg']}">{active} aktiva dagar</text>
</svg>
"""


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cc = fetch()
    OUT.write_text(build(cc), encoding="utf-8", newline="\n")
    print(f"Wrote {OUT}")
    for theme in THEMES:
        card = OUT.with_name(f"private-{theme}.svg")
        card.write_text(private_card(cc, theme), encoding="utf-8", newline="\n")
        print(f"Wrote {card}")
