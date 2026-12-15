"""Build stats.svg from the public contribution calendar (private counts included
when "show private contributions" is on). Needs only GITHUB_TOKEN; names no repos."""
import json
import os
import sys
import urllib.parse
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


STATS_THEMES = {
    "light": {"bg": "#ffffff", "border": "#d1d9e0", "title": "#0969da", "label": "#59636e",
              "value": "#1f2328", "small": "#818b98", "bar": "#2da44e"},
    "dark": {"bg": "#0d1117", "border": "#3d444d", "title": "#4493f8", "label": "#9198a1",
             "value": "#f0f6fc", "small": "#656c76", "bar": "#3fb950"},
}


def build(cc, theme="dark"):
    sc = STATS_THEMES[theme]
    cal = cc["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    total = cal["totalContributions"]
    private = cc["restrictedContributionsCount"]
    longest, current = streaks(days)
    per_day = [0] * 7
    for d in days:
        per_day[d["weekday"]] += d["contributionCount"]
    best_day = WEEKDAYS[per_day.index(max(per_day))]
    year = [d for d in days if d["date"] > (date.today() - timedelta(days=365)).isoformat()]
    active_days = sum(1 for d in year if d["contributionCount"] > 0)

    weeks = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in cal["weeks"]][-52:]
    peak = max(weeks) or 1
    bar_w, gap, x0, base, h = 6, 2.5, 25, 182, 50
    bars = "".join(
        f'<rect x="{x0 + i * (bar_w + gap)}" y="{base - max(2, round(v / peak * h))}" '
        f'width="{bar_w}" height="{max(2, round(v / peak * h))}" rx="1.5" fill="{sc['bar']}" '
        f'opacity="{0.35 + 0.65 * v / peak:.2f}"/>'
        for i, v in enumerate(weeks)
    )

    rows = [
        ("Bidrag senaste året", fmt(total)),
        ("varav i privata repon", fmt(private)),
        ("Aktiva dagar", f"{active_days} av {len(year)}"),
        ("Längsta streak", f"{longest} dagar"),
        ("Nuvarande streak", f"{current} dagar"),
        ("Mest aktiva dag", best_day),
    ]
    text = ""
    for i, (label, value) in enumerate(rows):
        col, row = divmod(i, 3)
        x = 25 + col * 235
        y = 40 + row * 26
        text += (
            f'<text x="{x}" y="{y}" class="l">{label}</text>'
            f'<text x="{x + 205}" y="{y}" class="v" text-anchor="end">{value}</text>'
        )

    updated = date.today().isoformat()
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="500" height="210" viewBox="0 0 500 210" role="img" aria-label="GitHub-aktivitet för {USER}: {total} bidrag senaste året">
<style>
.t{{font:600 17px 'Segoe UI',Ubuntu,sans-serif;fill:{sc['title']}}}
.l{{font:400 13px 'Segoe UI',Ubuntu,sans-serif;fill:{sc['label']}}}
.v{{font:600 13px 'Segoe UI',Ubuntu,sans-serif;fill:{sc['value']}}}
.s{{font:400 10px 'Segoe UI',Ubuntu,sans-serif;fill:{sc['small']}}}
</style>
<rect x="0.5" y="0.5" width="499" height="209" rx="6" fill="{sc['bg']}" stroke="{sc['border']}"/>
{text}
<text x="25" y="120" class="s">Bidrag per vecka</text>
{bars}
<text x="475" y="200" class="s" text-anchor="end">Uppdaterad {updated}</text>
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


BOOK = ("M2 2.5A2.5 2.5 0 0 1 4.5 0h8.75a.75.75 0 0 1 .75.75v12.5a.75.75 0 0 1-.75.75h-2.5a.75.75 0 0 1 0-1.5h1.75v-2h-8"
        "a1 1 0 0 0-.714 1.7.75.75 0 1 1-1.072 1.05A2.495 2.495 0 0 1 2 11.5Zm10.5-1h-8a1 1 0 0 0-1 1v6.708A2.486 2.486 0 0 1 4.5 9h8Z"
        "M5 12.25a.25.25 0 0 1 .25-.25h3.5a.25.25 0 0 1 .25.25v3.25a.25.25 0 0 1-.4.2l-1.45-1.087a.249.249 0 0 0-.3 0L5.4 15.7a.25.25 0 0 1-.4-.2Z")


def card(theme, owner, name, desc, footer, public=False):
    c = THEMES[theme]
    font = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="330" height="104" viewBox="0 0 330 104" role="img" aria-label="{owner} / {name}: {desc} {footer}">
<rect x="0.5" y="0.5" width="329" height="103" rx="6" fill="{c['bg']}" stroke="{c['border']}"/>
<path d="{BOOK if public else LOCK}" transform="translate(16 15)" fill="{c['fg']}"/>
<text x="40" y="28" font-family="{font}" font-size="14" font-weight="600" fill="{c['link']}">{name if public else owner + " / " + name}</text>
<rect x="260.5" y="14.5" width="53" height="19" rx="9.5" fill="none" stroke="{c['border']}"/>
<text x="287" y="28" font-family="{font}" font-size="12" font-weight="500" fill="{c['badge']}" text-anchor="middle">{"Public" if public else "Private"}</text>
<text x="16" y="56" font-family="{font}" font-size="12" fill="{c['fg']}">{desc}</text>
<circle cx="22" cy="82" r="6" fill="{"#3572A5" if public else "#2da44e"}"/>
<text x="34" y="86" font-family="{font}" font-size="12" fill="{c['fg']}">{footer}</text>
</svg>
"""


def search(token, kind, q):
    """Total hits from the search API (commits or issues) for query q."""
    url = f"https://api.github.com/search/{kind}?per_page=1&q=" + urllib.parse.quote(q)
    req = urllib.request.Request(url, headers={"Authorization": f"bearer {token}",
                                               "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))["total_count"]


def own_private(token):
    """Commits by USER in the last year per own private repo (needs a token that can read them)."""
    since = (date.today() - timedelta(days=365)).isoformat() + "T00:00:00Z"

    def get(url):
        out, page = [], 1
        while True:
            req = urllib.request.Request(f"{url}&per_page=100&page={page}",
                                         headers={"Authorization": f"bearer {token}"})
            with urllib.request.urlopen(req) as resp:
                batch = json.loads(resp.read().decode("utf-8"))
            out += batch
            if len(batch) < 100:
                return out
            page += 1

    repos = [r for r in get("https://api.github.com/user/repos?visibility=private&affiliation=owner")
             if r["owner"]["login"] == USER]
    counts = {}
    for r in repos:
        counts[r["name"]] = len(get(f"https://api.github.com/repos/{USER}/{r['name']}/commits?author={USER}&since={since}"))
    return counts


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cc = fetch()
    for theme in STATS_THEMES:
        f = OUT.with_name(f"{OUT.stem}-{theme}.svg")
        f.write_text(build(cc, theme), encoding="utf-8", newline="\n")
        print(f"Wrote {f}")
    token = os.environ.get("PROFILE_TOKEN")
    if not token:
        print("No PROFILE_TOKEN: repo cards left as they are")
        sys.exit(0)
    own = own_private(token)
    own_commits = sum(own.values())
    active = sum(1 for n in own.values() if n)
    since = (date.today() - timedelta(days=365)).isoformat()
    brp_commits = search(token, "commits", f"author:{USER} author-date:>={since} org:brp")
    brp_prs = search(token, "issues", f"author:{USER} created:>={since} org:brp is:pr")
    cards = {
        "card-brp": ("brp", "internt", "Kvalitetssäkring och produktarbete på BRP Systems.",
                     f"{fmt(brp_commits)} commits · {fmt(brp_prs)} pull requests senaste året"),
        "card-own": (USER, "privat", "Mina egna privata projekt.",
                     f"{active} aktiva repon · {fmt(own_commits)} commits senaste året"),
    }
    for theme in THEMES:
        left = card(theme, *cards["card-brp"])
        right = card(theme, *cards["card-own"])
        inner = lambda svg: svg[svg.index(">") + 1:svg.rindex("</svg>")]
        public = card(theme, USER, USER, "Den här profilen och dess statistikkort.",
                      "Python · uppdateras varje dag", public=True)
        both = (f'<svg xmlns="http://www.w3.org/2000/svg" width="672" height="220" viewBox="0 0 672 220" '
                f'role="img" aria-label="brp / internt, {USER} / privat och {USER}">'
                f'<g>{inner(left)}</g><g transform="translate(342 0)">{inner(right)}</g>'
                f'<g transform="translate(0 116)">{inner(public)}</g></svg>\n')
        f = OUT.with_name(f"cards-{theme}.svg")
        f.write_text(both, encoding="utf-8", newline="\n")
        print(f"Wrote {f}")
