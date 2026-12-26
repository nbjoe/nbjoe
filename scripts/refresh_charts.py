"""Refresh the two profile charts from public GitHub API data."""
import json
import math
import os
from collections import Counter
from html import escape
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

USER = "nbjoe"
REPOSITORIES = (
    "Collatz", "virtual-asset-pricing", "Huawei_Exercise",
    "okww", "codex-auth-helper", "fuckschoolrun_pub",
)
ASSETS = Path(__file__).resolve().parents[1] / "assets"
COLORS = ("#50d8e5", "#8ca9ff", "#f78daf", "#ffd280", "#91a0b6")


def api(path, **params):
    url = "https://api.github.com/" + path
    if params:
        url += "?" + urlencode(params)
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "nbjoe-profile-charts"}
    if token := os.getenv("GH_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    with urlopen(Request(url, headers=headers), timeout=25) as response:
        return json.load(response)


def count(path, query):
    result = api(path, q=query, per_page=1)
    if result["incomplete_results"]:
        raise RuntimeError(f"GitHub returned incomplete results for {query}")
    return result["total_count"]


def card(title, description, elements, caption):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="400" height="310" viewBox="0 0 400 310" role="img" aria-labelledby="title desc">
<title id="title">{escape(title)}</title><desc id="desc">{escape(description)}</desc>
<rect x="1" y="1" width="398" height="308" rx="18" fill="#0d1b2c" stroke="#37536a"/>
<g font-family="system-ui, sans-serif" font-size="14" fill="#e0ebf5">
<text x="23" y="37" font-size="20" font-weight="700" fill="#f5fbff">{escape(title)}</text>
{chr(10).join(elements)}
<text x="23" y="288" font-size="11" fill="#a9bed2">{escape(caption)}</text>
</g></svg>
"""


def language_chart():
    languages = Counter()
    for repo in REPOSITORIES:
        languages.update(api(f"repos/{USER}/{repo}/languages"))
    total = sum(languages.values())
    if not total:
        raise RuntimeError("No language data returned")
    groups = languages.most_common(4)
    other = total - sum(value for _, value in groups)
    if other:
        groups.append(("Other", other))
    offset = 0
    elements, labels = [], []
    for index, (name, size) in enumerate(groups):
        share = size * 100 / total
        color = COLORS[index]
        y = 100 + index * 28
        elements.extend([
            f'<circle cx="110" cy="160" r="67" pathLength="100" fill="none" stroke="{color}" stroke-width="31" stroke-dasharray="{share:.6f} {100-share:.6f}" stroke-dashoffset="{-offset:.6f}" transform="rotate(-90 110 160)"/>',
            f'<rect x="220" y="{y}" width="11" height="11" rx="2" fill="{color}"/>',
            f'<text x="239" y="{y+10}">{escape(name)}</text>',
            f'<text x="366" y="{y+10}" text-anchor="end">{share:.1f}%</text>',
        ])
        labels.append(f"{name} {share:.1f}%")
        offset += share
    return card("Repository Languages", ", ".join(labels), elements,
                f"GitHub Linguist · {len(REPOSITORIES)} featured repositories")


def radar_chart():
    data = (
        ("Commits", count("search/commits", f"author:{USER}")),
        ("Issues", count("search/issues", f"is:issue author:{USER}")),
        ("Pull requests", count("search/issues", f"is:pr author:{USER}")),
        ("PRs reviewed", count("search/issues", f"is:pr reviewed-by:{USER} -author:{USER}")),
        ("Repositories", api(f"users/{USER}")["public_repos"]),
    )
    cx, cy, radius = 200, 177, 88
    limit = max(30, *(value for _, value in data))

    def point(index, distance):
        angle = math.tau * index / len(data)
        return cx + math.sin(angle) * distance, cy - math.cos(angle) * distance

    def polygon(values):
        points = [point(i, radius * math.log1p(v) / math.log1p(limit))
                  for i, v in enumerate(values)]
        return " ".join(f"{x:.2f},{y:.2f}" for x, y in points)

    elements = [
        f'<polygon points="{polygon([level]*5)}" fill="none" stroke="#536983" stroke-dasharray="3 3"/>'
        for level in sorted({1, 3, 10, 30, limit})
    ]
    for i in range(len(data)):
        x, y = point(i, radius)
        elements.append(f'<line x1="{cx}" y1="{cy}" x2="{x:.2f}" y2="{y:.2f}" stroke="#536983"/>')
    values = [value for _, value in data]
    elements.append(f'<polygon points="{polygon(values)}" fill="#41d2bb" fill-opacity=".32" stroke="#66e6ce" stroke-width="2"/>')
    anchors = ("middle", "start", "start", "end", "end")
    for i, (name, value) in enumerate(data):
        x, y = point(i, radius + 15)
        y += (-4, 0, 10, 10, 0)[i]
        elements.append(f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="{anchors[i]}" font-size="12">{name} · {value}</text>')
    return card("Public GitHub Activity", ", ".join(f"{name}: {value}" for name, value in data),
                elements, "Public GitHub data · Log scale")


if __name__ == "__main__":
    charts = {"language-breakdown.svg": language_chart(), "contribution-radar.svg": radar_chart()}
    for name, svg in charts.items():
        (ASSETS / name).write_text(svg, encoding="utf-8", newline="\n")
