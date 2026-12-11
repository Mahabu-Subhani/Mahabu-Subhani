"""Refresh data/stats.json from the GitHub GraphQL API.

Needs GH_TOKEN in the environment. The workflow's default token sees public activity;
add a STATS_TOKEN secret (classic PAT, scope read:user) to also count private contributions.
"""
import json
import os
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOGIN = json.loads((ROOT / "profile.json").read_text())["login"]

QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, first: 100,
                 orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes {
        name isFork stargazerCount pushedAt
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } }
      }
    }
    contributionsCollection {
      contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
    }
  }
}
"""


def gql():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
        headers={"Authorization": f"bearer {os.environ['GH_TOKEN']}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if "errors" in body:
        raise SystemExit(body["errors"])
    return body["data"]["user"]


def streaks(cal):
    longest = run = 0
    for _, c in cal:
        run = run + 1 if c else 0
        longest = max(longest, run)
    current = 0
    days = list(cal)
    if days and days[-1][1] == 0:      # today not counted yet: don't break the streak
        days = days[:-1]
    for _, c in reversed(days):
        if not c:
            break
        current += 1
    return longest, current


def main():
    u = gql()
    repos = u["repositories"]["nodes"]
    own = [r for r in repos if not r["isFork"]]
    langs = {}
    for r in own:
        if r["name"].lower() == LOGIN.lower():
            continue
        for e in r["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    cal = [(dd["date"], dd["contributionCount"])
           for w in u["contributionsCollection"]["contributionCalendar"]["weeks"] for dd in w["contributionDays"]]
    cal = [c for c in cal if date.fromisoformat(c[0]) <= date.today()]
    longest, current = streaks(cal)
    latest = next((r["name"] for r in own if r["name"].lower() != LOGIN.lower()), None)
    out = {
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "contributions": u["contributionsCollection"]["contributionCalendar"]["totalContributions"],
        "public_repos": u["repositories"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in own),
        "followers": u["followers"]["totalCount"],
        "longest_streak": longest,
        "current_streak": current,
        "latest_repo": latest,
        "languages": sorted(langs.items(), key=lambda kv: -kv[1]),
        "calendar": cal,
    }
    path = ROOT / "data" / "stats.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(f"{out['contributions']} contributions, streak {current}d, latest {latest}")


if __name__ == "__main__":
    main()
