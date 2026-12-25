"""Publish aggregate counts only. Run from the repository root."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen


def counts(token, end, personal=False):
    subject = 'viewer' if personal else 'user(login:"gabwrel")'
    query = """query($end:DateTime!) {
      SUBJECT {
        login
        contributionsCollection(to:$end) {
          totalCommitContributions
          contributionCalendar { totalContributions }
        }
      }
    }""".replace("SUBJECT", subject)
    request = Request("https://api.github.com/graphql",
                      data=json.dumps({"query": query, "variables": {"end": end}}).encode(),
                      headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    with urlopen(request, timeout=30) as response:
        payload = json.load(response)
        if personal and "X-OAuth-Scopes" in response.headers:
            scopes = response.headers["X-OAuth-Scopes"].replace(" ", "").split(",")
            if not {"user", "read:user"}.intersection(scopes):
                raise ValueError("PROFILE_TOKEN needs read:user")
    if payload.get("errors"):
        raise ValueError("Could not read GitHub contribution counts")
    account = payload["data"]["viewer" if personal else "user"]
    if account["login"].lower() != "gabwrel":
        raise ValueError("Use the profile owner's token")
    data = account["contributionsCollection"]
    return int(data["totalCommitContributions"]), int(data["contributionCalendar"]["totalContributions"])


def render(public, owner):
    commits, contributions = public
    rows = [("Visible contributions", contributions), ("Public commits", commits)]
    if owner is not None:
        total, calendar = owner
        if total < commits:
            raise ValueError("Inconsistent commit totals")
        rows = [("Total contributions", calendar), ("Total commits", total),
                ("Public commits", commits), ("Non-public commits", total - commits)]
    lines = []
    for i, (label, value) in enumerate(rows):
        y = 61 + i * 28
        lines.append(f'<text x="22" y="{y}">{label}</text>'
                     f'<text x="309" y="{y}" text-anchor="end" fill="#7dcfff">{value:,}</text>')
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="332" height="165" viewBox="0 0 332 165" role="img">
<title>GitHub contributions over the past 12 months</title>
<rect x=".5" y=".5" width="331" height="164" rx="5" fill="#1a1b27" stroke="#e4e2e2"/>
<g font-family="Segoe UI,Ubuntu,sans-serif" font-size="14" font-weight="600" fill="#c0caf5">
<text x="22" y="31" font-size="18" fill="#70a5fd">Past 12 months</text>
{''.join(lines)}
</g></svg>
"""


if __name__ == "__main__":
    end = datetime.now(timezone.utc).isoformat(timespec="seconds")
    public = counts(os.environ["GH_TOKEN"], end)
    token = os.getenv("PROFILE_TOKEN")
    owner = counts(token, end, True) if token else None
    Path("profile/stats.svg").write_text(render(public, owner))
