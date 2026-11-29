#!/usr/bin/env python3
"""Rewrite the open-source section of README.md from GitHub search.

Lists pull requests by USER in repositories USER does not own:
merged ones grouped by repository, and open ones under review.
Only the text between the OSS:START and OSS:END markers changes.

    GITHUB_TOKEN=$(gh auth token) python3 scripts/update_oss.py
"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

USER = os.environ.get("OSS_USER", "ziangit")
README = Path(__file__).resolve().parent.parent / "README.md"
START, END = "<!-- OSS:START -->", "<!-- OSS:END -->"
RECENT_PER_REPO = 5


def search(query):
    items, page = [], 1
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-readme"}
    if token := os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    while True:
        url = "https://api.github.com/search/issues?" + urllib.parse.urlencode(
            {"q": query, "per_page": 100, "page": page, "sort": "updated"}
        )
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers)) as r:
            data = json.load(r)
        items += data["items"]
        if len(items) >= data["total_count"] or not data["items"]:
            return items
        page += 1


def repo_of(item):
    return item["repository_url"].removeprefix("https://api.github.com/repos/")


def pr_link(item):
    return f"[#{item['number']}]({item['html_url']})"


def render():
    base = f"is:pr author:{USER} -user:{USER} archived:false"
    merged = search(f"{base} is:merged")
    in_review = search(f"{base} is:open draft:false")

    lines = []
    by_repo = defaultdict(list)
    for item in merged:
        by_repo[repo_of(item)].append(item)
    if by_repo:
        prs = "PR" if len(merged) == 1 else "PRs"
        repos = "repository" if len(by_repo) == 1 else "repositories"
        lines.append(f"**{len(merged)} merged {prs} · {len(by_repo)} upstream {repos}**\n")
        lines.append("| Repository | Merged PRs | Recent PRs |")
        lines.append("|---|---|---|")
        order = sorted(by_repo, key=lambda r: (-len(by_repo[r]), r.lower()))
        for repo in order:
            prs = sorted(by_repo[repo], key=lambda i: i["closed_at"], reverse=True)
            recent = " · ".join(pr_link(i) for i in prs[:RECENT_PER_REPO])
            lines.append(f"| [{repo}](https://github.com/{repo}) | {len(prs)} | {recent} |")
    if in_review:
        lines.append("\n**In review**\n")
        for item in sorted(in_review, key=lambda i: i["created_at"], reverse=True):
            title = item["title"].replace("|", "\\|")
            lines.append(f"- [{repo_of(item)}](https://github.com/{repo_of(item)}) {pr_link(item)}: {title}")
    return "\n".join(lines)


def main():
    text = README.read_text()
    pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)
    if not pattern.search(text):
        sys.exit(f"{README} has no {START} ... {END} block")
    new = pattern.sub(lambda _: f"{START}\n{render()}\n{END}", text)
    if new != text:
        README.write_text(new)
        print("README.md updated")
    else:
        print("README.md unchanged")


if __name__ == "__main__":
    main()
