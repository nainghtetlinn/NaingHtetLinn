#!/usr/bin/env python3
"""Generate recruiter-focused, theme-aware (dark/light) GUI SVG assets for the
nainghtetlinn GitHub profile README.

Zero third-party dependencies (pure Python 3 stdlib).

Usage:
  python3 scripts/generate_assets.py          # Render SVGs from assets/data.json
  python3 scripts/generate_assets.py --fetch  # Refresh assets/data.json from GitHub, then render
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
DATA_PATH = ASSETS_DIR / "data.json"

USERNAME = "nainghtetlinn"
FEATURED_REPOS = ["dancefloor", "movie-booking-system", "naingcn", "portfolio"]

LANG_COLORS = {
    "TypeScript": "#3178c6",
    "JavaScript": "#f1e05a",
    "C++": "#f34b7d",
    "Go": "#00add8",
    "CSS": "#a855f7",
    "HTML": "#e34c26",
    "Java": "#b07219",
    "Python": "#3572a5",
    "PHP": "#4f5d95",
    "Go Template": "#00add8",
    "EJS": "#a91e50",
    "Shell": "#89e051",
    "SCSS": "#c6538c",
    "Other": "#6e7681",
}

THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "bg": "#0d1117",
        "card": "#131923",
        "card_alt": "#161d29",
        "surface": "#1c2433",
        "border": "#2a3444",
        "border_soft": "#202938",
        "text": "#f0f6fc",
        "text_sec": "#9aa6b8",
        "text_muted": "#6e7b8f",
        "accent": "#fb923c",
        "accent2": "#ea580c",
        "cyan": "#fbbf24",
        "sky": "#38bdf8",
        "emerald": "#34d399",
        "emerald_bg": "#0f2e25",
        "emerald_border": "#1e5b47",
        "amber": "#f59e0b",
        "rose": "#fb7185",
        "pill_bg": "#1e2636",
        "pill_border": "#303b4f",
        "pill_text": "#c9d4e3",
        "accent_pill_bg": "#341b0c",
        "accent_pill_border": "#7c3412",
        "accent_pill_text": "#fed7aa",
        "glow1": "#ea580c",
        "glow2": "#f59e0b",
        "glow_opacity": "0.19",
        "dot": "#263142",
        "track": "#222c3c",
        "bar_muted": "#7c2d12",
        "bar_mid": "#ea580c",
        "bar_peak": "#fb923c",
        "hm0": "#1b2230",
        "hm1": "#5c2208",
        "hm2": "#9a3412",
        "hm3": "#ea580c",
        "hm4": "#fdba74",
        "win_bg": "#0f1520",
        "win_bar": "#18202e",
    },
    "light": {
        "bg": "#ffffff",
        "card": "#f8fafc",
        "card_alt": "#ffffff",
        "surface": "#f1f5f9",
        "border": "#d8e0ea",
        "border_soft": "#e5eaf1",
        "text": "#0f172a",
        "text_sec": "#475569",
        "text_muted": "#64748b",
        "accent": "#ea580c",
        "accent2": "#f97316",
        "cyan": "#d97706",
        "sky": "#0284c7",
        "emerald": "#059669",
        "emerald_bg": "#ecfdf5",
        "emerald_border": "#a7f3d0",
        "amber": "#d97706",
        "rose": "#e11d48",
        "pill_bg": "#f1f5f9",
        "pill_border": "#cbd5e1",
        "pill_text": "#334155",
        "accent_pill_bg": "#fff7ed",
        "accent_pill_border": "#fdba74",
        "accent_pill_text": "#9a3412",
        "glow1": "#f97316",
        "glow2": "#fbbf24",
        "glow_opacity": "0.11",
        "dot": "#cbd5e1",
        "track": "#e2e8f0",
        "bar_muted": "#fed7aa",
        "bar_mid": "#fb923c",
        "bar_peak": "#ea580c",
        "hm0": "#ebedf0",
        "hm1": "#ffedd5",
        "hm2": "#fdba74",
        "hm3": "#f97316",
        "hm4": "#9a3412",
        "win_bg": "#ffffff",
        "win_bar": "#f1f5f9",
    },
}

FONT_SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Helvetica, Arial, sans-serif"
FONT_MONO = "'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace"

MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def esc(text: Any) -> str:
    return html.escape(str(text), quote=True)


def approx_text_width(text: str, font_size: float, mono: bool = False) -> float:
    if mono:
        return len(text) * font_size * 0.62
    total = 0.0
    for ch in text:
        if ch in "MW":
            total += 0.90
        elif ch in "mw":
            total += 0.78
        elif ch.isupper() or ch in "GDOQ":
            total += 0.68
        elif ch in "ilIjtf.,:;|!/'()":
            total += 0.28
        elif ch == " ":
            total += 0.30
        elif ch.isdigit():
            total += 0.56
        else:
            total += 0.53
    return total * font_size


def draw_pill(
    x: float,
    y: float,
    label: str,
    bg: str,
    border: str,
    fg: str,
    font_size: float = 11.0,
    height: float = 22.0,
    pad_x: float = 10.0,
    dot_color: str | None = None,
    mono: bool = False,
    bold: bool = True,
) -> tuple[str, float]:
    tw = approx_text_width(label, font_size, mono=mono)
    dot_space = 12.0 if dot_color else 0.0
    w = tw + pad_x * 2 + dot_space
    ff = FONT_MONO if mono else FONT_SANS
    fw = "600" if bold else "500"
    parts = [
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{height:.1f}" '
        f'rx="{height / 2:.1f}" fill="{bg}" stroke="{border}" stroke-width="1"/>'
    ]
    tx = x + pad_x
    if dot_color:
        parts.append(
            f'<circle cx="{x + pad_x + 3:.1f}" cy="{y + height / 2:.1f}" r="3" fill="{dot_color}"/>'
        )
        tx += dot_space
    parts.append(
        f'<text x="{tx:.1f}" y="{y + height / 2 + font_size * 0.34:.1f}" '
        f'font-family="{ff}" font-size="{font_size:.1f}" font-weight="{fw}" fill="{fg}">{esc(label)}</text>'
    )
    return "\n  ".join(parts), w


def http_json(url: str, token: str | None = None, payload: dict[str, Any] | None = None) -> Any:
    headers = {
        "User-Agent": "nainghtetlinn-profile-generator/1.0",
        "Accept": "application/vnd.github+json",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def compute_streaks(days: list[dict[str, Any]]) -> tuple[int, int]:
    sorted_days = sorted(days, key=lambda d: d["date"])
    longest = 0
    run = 0
    for d in sorted_days:
        if d["count"] > 0:
            run += 1
            if run > longest:
                longest = run
        else:
            run = 0

    current = 0
    for i in range(len(sorted_days) - 1, -1, -1):
        if sorted_days[i]["count"] > 0:
            current += 1
        elif i == len(sorted_days) - 1:
            # Allow today to still be in progress
            continue
        else:
            break
    return current, longest


def summarize_monthly(days: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_month: dict[str, int] = defaultdict(int)
    for d in days:
        by_month[d["date"][:7]] += d["count"]
    keys = sorted(by_month.keys())[-12:]
    out = []
    for k in keys:
        year, month = int(k[:4]), int(k[5:7])
        out.append({"key": k, "label": MONTH_NAMES[month - 1], "year": year, "count": by_month[k]})
    return out


def fetch_contributions_graphql(token: str) -> tuple[int, list[dict[str, Any]]] | None:
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
                contributionLevel
              }
            }
          }
        }
      }
    }
    """
    level_map = {
        "NONE": 0,
        "FIRST_QUARTILE": 1,
        "SECOND_QUARTILE": 2,
        "THIRD_QUARTILE": 3,
        "FOURTH_QUARTILE": 4,
    }
    try:
        res = http_json("https://api.github.com/graphql", token=token, payload={"query": query, "variables": {"login": USERNAME}})
        cal = res["data"]["user"]["contributionsCollection"]["contributionCalendar"]
        days = []
        for week in cal["weeks"]:
            for d in week["contributionDays"]:
                days.append({
                    "date": d["date"],
                    "count": int(d["contributionCount"]),
                    "level": level_map.get(d.get("contributionLevel", "NONE"), 0),
                })
        return int(cal["totalContributions"]), days
    except Exception as exc:
        print(f"[warn] GraphQL contributions fetch failed: {exc}", file=sys.stderr)
        return None


def fetch_contributions_public() -> tuple[int, list[dict[str, Any]]] | None:
    url = f"https://github.com/users/{USERNAME}/contributions"
    req = urllib.request.Request(url, headers={"User-Agent": "nainghtetlinn-profile-generator/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            page = resp.read().decode("utf-8", "replace")
    except Exception as exc:
        print(f"[warn] Public contributions fetch failed: {exc}", file=sys.stderr)
        return None

    day_info: dict[str, tuple[str, int]] = {}
    for m in re.finditer(r'<td[^>]*data-date="(\d{4}-\d{2}-\d{2})"[^>]*id="([^"]+)"[^>]*data-level="(\d+)"', page):
        day_info[m.group(2)] = (m.group(1), int(m.group(3)))
    if not day_info:
        for m in re.finditer(r'<td[^>]*id="([^"]+)"[^>]*data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d+)"', page):
            day_info[m.group(1)] = (m.group(2), int(m.group(3)))

    by_date: dict[str, dict[str, Any]] = {}
    for m in re.finditer(r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]+)</tool-tip>', page):
        tid, txt = m.group(1), m.group(2).strip()
        if tid not in day_info:
            continue
        dstr, level = day_info[tid]
        if txt.startswith("No "):
            count = 0
        else:
            num = re.match(r"(\d+)", txt)
            count = int(num.group(1)) if num else 0
        by_date[dstr] = {"date": dstr, "count": count, "level": level}

    if not by_date:
        return None

    days = [by_date[k] for k in sorted(by_date.keys())]
    hm = re.search(r'([\d,]+)\s+contributions?\s+in the last year', page)
    total = int(hm.group(1).replace(",", "")) if hm else sum(d["count"] for d in days)
    return total, days


def fetch_language_breakdown(non_forks: list[dict[str, Any]], token: str | None) -> list[dict[str, Any]]:
    totals: dict[str, int] = defaultdict(int)
    # Use /repos/.../languages for top 25 most recently pushed non-forks when authenticated,
    # otherwise fall back smoothly if rate-limited.
    limit = 65 if token else 18
    candidates = sorted(non_forks, key=lambda r: r.get("pushed_at", ""), reverse=True)[:limit]
    fetched_ok = 0
    for r in candidates:
        try:
            langs = http_json(r["languages_url"], token=token)
            if isinstance(langs, dict):
                for k, v in langs.items():
                    totals[k] += int(v)
                fetched_ok += 1
        except urllib.error.HTTPError:
            break
        except Exception:
            continue

    if fetched_ok < 5 or not totals:
        # Fallback to primary language counts across all non-fork repos
        totals = defaultdict(int)
        for r in non_forks:
            if r.get("language"):
                totals[r["language"]] += 1

    grand = sum(totals.values()) or 1
    ranked = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)
    top = ranked[:5]
    rest_val = sum(v for _, v in ranked[5:])
    out = []
    for name, val in top:
        pct = round(val * 100.0 / grand, 1)
        out.append({
            "name": name,
            "value": val,
            "pct": pct,
            "color": LANG_COLORS.get(name, LANG_COLORS["Other"]),
        })
    if rest_val > 0:
        out.append({
            "name": "Other",
            "value": rest_val,
            "pct": round(rest_val * 100.0 / grand, 1),
            "color": LANG_COLORS["Other"],
        })
    return out


def fetch_all_data(existing: dict[str, Any]) -> dict[str, Any]:
    token = os.environ.get("PROFILE_TOKEN") or os.environ.get("GITHUB_TOKEN") or None
    data = json.loads(json.dumps(existing)) if existing else {}

    user_json = http_json(f"https://api.github.com/users/{USERNAME}", token=token)
    repos: list[dict[str, Any]] = []
    page = 1
    while True:
        batch = http_json(
            f"https://api.github.com/users/{USERNAME}/repos?per_page=100&type=owner&page={page}",
            token=token,
        )
        if not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1

    non_forks = [r for r in repos if not r.get("fork")]
    total_stars = sum(int(r.get("stargazers_count", 0)) for r in non_forks)

    data["user"] = {
        "login": user_json.get("login", USERNAME),
        "name": user_json.get("name") or "Naing Htet Linn",
        "location": user_json.get("location") or "Taunggyi, Shan State, Myanmar",
        "public_repos": int(user_json.get("public_repos", len(repos))),
        "owner_repos": len(non_forks),
        "fork_repos": len(repos) - len(non_forks),
        "followers": int(user_json.get("followers", 0)),
        "following": int(user_json.get("following", 0)),
        "total_stars": total_stars,
        "since_year": int(user_json.get("created_at", "2021-01-01")[:4]),
    }

    repo_map = data.setdefault("repos", {})
    for name in FEATURED_REPOS:
        match = next((r for r in non_forks if r["name"] == name), None)
        if match:
            cur = repo_map.get(name, {})
            cur.update({
                "stars": int(match.get("stargazers_count", 0)),
                "forks": int(match.get("forks_count", 0)),
                "language": match.get("language") or "TypeScript",
                "homepage": match.get("homepage") or cur.get("homepage", ""),
                "pushed_at": (match.get("pushed_at") or "")[:10],
            })
            repo_map[name] = cur

    # Language breakdown (bytes when accessible)
    langs = fetch_language_breakdown(non_forks, token=token)
    if langs:
        data["languages"] = langs

    # Contributions
    contrib_result = fetch_contributions_graphql(token) if token else None
    if contrib_result is None:
        contrib_result = fetch_contributions_public()
    if contrib_result is not None:
        total_contribs, days = contrib_result
        cur_streak, long_streak = compute_streaks(days)
        data["stats"] = {
            "contributions_last_year": total_contribs,
            "current_streak": cur_streak,
            "longest_streak": long_streak,
            "monthly": summarize_monthly(days),
            "days": days,
        }

    data["updated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return data


# ---------------------------------------------------------------------------
# SVG Generators
# ---------------------------------------------------------------------------

def svg_shell(width: int, height: int, title: str, theme: str, defs_extra: str, body: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" fill="none" role="img" aria-label="{esc(title)}">
  <title>{esc(title)}</title>
  <defs>
    {defs_extra}
  </defs>
  {body}
</svg>
"""


def render_pixel_avatar(ax: int, ay: int, target_size: int, t: dict[str, str]) -> tuple[str, str]:
    avatar_path = ASSETS_DIR / "avatar-pixels.json"
    if not avatar_path.exists():
        return "", ""
    payload = json.loads(avatar_path.read_text(encoding="utf-8"))
    grid_size = int(payload["size"])
    rows: list[list[str]] = payload["rows"]
    px = target_size / grid_size

    rects: list[str] = []
    for ry, row in enumerate(rows):
        rx = 0
        while rx < len(row):
            color = row[rx]
            span = 1
            while rx + span < len(row) and row[rx + span] == color:
                span += 1
            x_pos = ax + rx * px
            y_pos = ay + ry * px
            w_val = span * px + 0.15  # tiny overlap avoids hairline seams between adjacent rects
            h_val = px + 0.15
            rects.append(
                f'<rect x="{x_pos:.2f}" y="{y_pos:.2f}" width="{w_val:.2f}" height="{h_val:.2f}" fill="{color}"/>'
            )
            rx += span

    defs = f"""
    <clipPath id="avatarClip">
      <rect x="{ax}" y="{ay}" width="{target_size}" height="{target_size}" rx="12"/>
    </clipPath>
    """
    # Subtle offset frame + crisp border matching the editorial hero aesthetic
    group = f"""
  <rect x="{ax + 6}" y="{ay + 6}" width="{target_size}" height="{target_size}" rx="12" fill="{t['accent']}" opacity="0.22"/>
  <rect x="{ax - 3}" y="{ay - 3}" width="{target_size + 6}" height="{target_size + 6}" rx="14" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
  <g clip-path="url(#avatarClip)" shape-rendering="crispEdges">
    {''.join(rects)}
  </g>
  <rect x="{ax + 0.5}" y="{ay + 0.5}" width="{target_size - 1}" height="{target_size - 1}" rx="12" fill="none" stroke="{t['border']}" stroke-width="1"/>
"""
    return defs, group


def render_hero(data: dict[str, Any], theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 900, 244
    user = data["user"]

    # Pixelated avatar sits cleanly on the right at exact integer pixel size (32 * 6 = 192px)
    avatar_size = 192
    avatar_x = w - 42 - avatar_size
    avatar_y = (h - avatar_size) // 2
    avatar_defs, avatar_svg = render_pixel_avatar(avatar_x, avatar_y, avatar_size, t)

    body = f"""
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
  <rect x="0.5" y="28" width="3.5" height="{h - 56}" rx="1.75" fill="{t['accent']}"/>

  <!-- Left: Role on top, name headline, user bio -->
  <rect x="42" y="46" width="8" height="8" rx="1.5" fill="{t['accent']}"/>
  <text x="58" y="54" font-family="{FONT_MONO}" font-size="11.5" font-weight="600" letter-spacing="1.2" fill="{t['text_sec']}">FULL-STACK SOFTWARE ENGINEER</text>

  <text x="42" y="114" font-family="{FONT_SANS}" font-size="48" font-weight="800" letter-spacing="-1.3" fill="{t['text']}">{esc(user.get('name', 'Naing Htet Linn'))}<tspan fill="{t['accent']}">.</tspan></text>

  <text x="42" y="156" font-family="{FONT_SANS}" font-size="14" fill="{t['text_sec']}">I build fast, resilient web applications that feel effortless to use.</text>
  <text x="42" y="178" font-family="{FONT_SANS}" font-size="14" fill="{t['text_sec']}">Currently obsessed with clean UI, type safety, and turning complex</text>
  <text x="42" y="200" font-family="{FONT_SANS}" font-size="14" fill="{t['text_sec']}">backend logic into smooth user experiences.</text>

  <!-- Right: Pixelated GitHub profile avatar -->
  {avatar_svg}
"""
    return svg_shell(w, h, "Naing Htet Linn — Full-Stack Software Engineer", theme_name, avatar_defs, body)


def render_about(data: dict[str, Any], theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 900, 144
    user = data["user"]
    since_year = user.get("since_year", 2021)
    owner_repos = user.get("owner_repos", 62)

    # Flat editorial 3x2 specification grid — clean headline + subtitle only (no eyebrow labels).
    cells = [
        ("4+ Years Experience", f"GitHub since {since_year}", False),
        ("TypeScript First", "React · Next.js · Node.js · Go", False),
        ("Taunggyi, Myanmar", "Remote-ready · GMT+6:30", False),
        ("Open to Work", "Freelance, part-time & full-time", True),
        (f"{owner_repos} Original Repos", "UI libraries & full-stack apps", False),
        ("UI & Backend", "Type safety, APIs & clean UX", False),
    ]

    col_w = w / 3.0
    row_h = h / 2.0
    cells_svg = []
    for idx, (headline, sub, show_dot) in enumerate(cells):
        col = idx % 3
        row = idx // 3
        x = col * col_w + 28
        cy = row * row_h + row_h / 2.0

        dot_svg = ""
        title_x = x
        if show_dot:
            dot_svg = f'<circle cx="{x + 4}" cy="{cy - 9.5}" r="3.4" fill="{t["emerald"]}"/>'
            title_x = x + 14

        cells_svg.append(
            f'{dot_svg}'
            f'<text x="{title_x:.1f}" y="{cy - 4:.1f}" font-family="{FONT_SANS}" font-size="16.5" font-weight="700" letter-spacing="-0.2" fill="{t["text"]}">{esc(headline)}</text>'
            f'<text x="{x:.1f}" y="{cy + 16:.1f}" font-family="{FONT_SANS}" font-size="12" fill="{t["text_sec"]}">{esc(sub)}</text>'
        )

    body = f"""
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
  <!-- Hairline dividers -->
  <line x1="0" y1="{row_h:.1f}" x2="{w}" y2="{row_h:.1f}" stroke="{t['border_soft']}" stroke-width="1"/>
  <line x1="{col_w:.1f}" y1="0" x2="{col_w:.1f}" y2="{h}" stroke="{t['border_soft']}" stroke-width="1"/>
  <line x1="{col_w * 2:.1f}" y1="0" x2="{col_w * 2:.1f}" y2="{h}" stroke="{t['border_soft']}" stroke-width="1"/>
  {''.join(cells_svg)}
"""
    return svg_shell(w, h, "About Naing Htet Linn — Snapshot", theme_name, "", body)


def mini_mockup_dancefloor(x: float, y: float, t: dict[str, str]) -> str:
    # Pose skeleton + rhythm equalizer visual inside a mini studio preview
    bars = [18, 32, 46, 26, 52, 38, 22, 42, 30]
    bar_svg = []
    for i, bh in enumerate(bars):
        bx = x + 114 + i * 11
        by = y + 92 - bh
        color = t["accent"] if i in (2, 4, 7) else t["accent2"]
        op = "0.95" if i in (2, 4, 7) else "0.45"
        bar_svg.append(f'<rect x="{bx}" y="{by}" width="6" height="{bh}" rx="3" fill="{color}" opacity="{op}"/>')

    sx, sy = x + 56, y + 36
    return f"""
  <rect x="{x}" y="{y}" width="224" height="114" rx="10" fill="{t['win_bg']}" stroke="{t['border_soft']}" stroke-width="1"/>
  <rect x="{x + 12}" y="{y + 10}" width="54" height="14" rx="7" fill="{t['accent_pill_bg']}" stroke="{t['accent_pill_border']}" stroke-width="1"/>
  <text x="{x + 39}" y="{y + 20}" text-anchor="middle" font-family="{FONT_MONO}" font-size="8.5" font-weight="600" fill="{t['accent_pill_text']}">MoveNet</text>
  <text x="{x + 210}" y="{y + 20}" text-anchor="end" font-family="{FONT_MONO}" font-size="9" fill="{t['emerald']}">● 94%</text>
  <!-- Skeleton lines -->
  <line x1="{sx}" y1="{sy + 14}" x2="{sx}" y2="{sy + 38}" stroke="{t['cyan']}" stroke-width="2" stroke-linecap="round"/>
  <line x1="{sx}" y1="{sy + 20}" x2="{sx - 20}" y2="{sy + 12}" stroke="{t['accent']}" stroke-width="2" stroke-linecap="round"/>
  <line x1="{sx}" y1="{sy + 20}" x2="{sx + 22}" y2="{sy + 30}" stroke="{t['accent']}" stroke-width="2" stroke-linecap="round"/>
  <line x1="{sx}" y1="{sy + 38}" x2="{sx - 14}" y2="{sy + 58}" stroke="{t['cyan']}" stroke-width="2" stroke-linecap="round"/>
  <line x1="{sx}" y1="{sy + 38}" x2="{sx + 16}" y2="{sy + 56}" stroke="{t['cyan']}" stroke-width="2" stroke-linecap="round"/>
  <circle cx="{sx}" cy="{sy + 6}" r="6" fill="none" stroke="{t['text']}" stroke-width="2"/>
  <circle cx="{sx - 20}" cy="{sy + 12}" r="3" fill="{t['accent']}"/>
  <circle cx="{sx + 22}" cy="{sy + 30}" r="3" fill="{t['accent']}"/>
  <circle cx="{sx - 14}" cy="{sy + 58}" r="3" fill="{t['cyan']}"/>
  <circle cx="{sx + 16}" cy="{sy + 56}" r="3" fill="{t['cyan']}"/>
  {''.join(bar_svg)}
  <text x="{x + 114}" y="{y + 104}" font-family="{FONT_MONO}" font-size="8" fill="{t['text_muted']}">SYNC SCORE ENGINE</text>
"""


def mini_mockup_cinema(x: float, y: float, t: dict[str, str]) -> str:
    seats = []
    selected = {(1, 3), (1, 4), (2, 2), (2, 3)}
    taken = {(0, 1), (0, 2), (2, 5), (3, 0), (3, 6)}
    for r in range(4):
        for c in range(7):
            sx = x + 35 + c * 22
            sy = y + 34 + r * 16
            if (r, c) in selected:
                fill = t["accent"]
                stroke = t["accent"]
            elif (r, c) in taken:
                fill = t["track"]
                stroke = t["track"]
            else:
                fill = t["surface"]
                stroke = t["border"]
            seats.append(f'<rect x="{sx}" y="{sy}" width="15" height="10" rx="3" fill="{fill}" stroke="{stroke}" stroke-width="1"/>')
    return f"""
  <rect x="{x}" y="{y}" width="224" height="114" rx="10" fill="{t['win_bg']}" stroke="{t['border_soft']}" stroke-width="1"/>
  <path d="M {x + 42} {y + 22} Q {x + 112} {y + 10} {x + 182} {y + 22}" stroke="{t['cyan']}" stroke-width="2.5" stroke-linecap="round" fill="none"/>
  <text x="{x + 112}" y="{y + 27}" text-anchor="middle" font-family="{FONT_MONO}" font-size="7.5" fill="{t['text_muted']}">SCREEN</text>
  {''.join(seats)}
  <circle cx="{x + 38}" cy="{y + 103}" r="3" fill="{t['accent']}"/>
  <text x="{x + 46}" y="{y + 106}" font-family="{FONT_MONO}" font-size="8" fill="{t['text_muted']}">Selected (4)</text>
  <text x="{x + 188}" y="{y + 106}" text-anchor="end" font-family="{FONT_MONO}" font-size="8.5" font-weight="600" fill="{t['emerald']}">Checkout →</text>
"""


def mini_mockup_ui_kit(x: float, y: float, t: dict[str, str]) -> str:
    # Multistep form stepper + Myanmar NRC segmented input + shadcn CLI command
    s1x, s2x, s3x, sy = x + 36, x + 112, x + 188, y + 18
    nx, ny, nw, nh = x + 12, y + 52, 200, 22
    return f"""
  <rect x="{x}" y="{y}" width="224" height="114" rx="10" fill="{t['win_bg']}" stroke="{t['border_soft']}" stroke-width="1"/>
  <!-- Multistep Form stepper -->
  <line x1="{s1x + 8}" y1="{sy}" x2="{s2x - 8}" y2="{sy}" stroke="{t['accent']}" stroke-width="1.8"/>
  <line x1="{s2x + 8}" y1="{sy}" x2="{s3x - 8}" y2="{sy}" stroke="{t['border']}" stroke-width="1.5"/>
  <circle cx="{s1x}" cy="{sy}" r="7" fill="{t['accent']}"/>
  <path d="M {s1x - 3} {sy} L {s1x - 0.8} {sy + 2.2} L {s1x + 3.2} {sy - 2.2}" stroke="#ffffff" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
  <circle cx="{s2x}" cy="{sy}" r="7" fill="{t['win_bg']}" stroke="{t['accent']}" stroke-width="1.8"/>
  <circle cx="{s2x}" cy="{sy}" r="2.6" fill="{t['accent']}"/>
  <circle cx="{s3x}" cy="{sy}" r="7" fill="{t['surface']}" stroke="{t['border']}" stroke-width="1.4"/>
  <text x="{s3x}" y="{sy + 2.8}" text-anchor="middle" font-family="{FONT_MONO}" font-size="7.5" font-weight="600" fill="{t['text_muted']}">3</text>
  <text x="{s1x}" y="{sy + 17}" text-anchor="middle" font-family="{FONT_MONO}" font-size="7.2" fill="{t['text_muted']}">Info</text>
  <text x="{s2x}" y="{sy + 17}" text-anchor="middle" font-family="{FONT_MONO}" font-size="7.2" font-weight="600" fill="{t['text']}">NRC</text>
  <text x="{s3x}" y="{sy + 17}" text-anchor="middle" font-family="{FONT_MONO}" font-size="7.2" fill="{t['text_muted']}">Done</text>

  <!-- Myanmar NRC segmented input -->
  <text x="{nx + 1}" y="{ny - 5}" font-family="{FONT_MONO}" font-size="7.0" font-weight="600" fill="{t['text_muted']}">MYANMAR NRC</text>
  <rect x="{nx}" y="{ny}" width="{nw}" height="{nh}" rx="6" fill="{t['surface']}" stroke="{t['accent']}" stroke-width="1"/>
  <line x1="{nx + 33}" y1="{ny}" x2="{nx + 33}" y2="{ny + nh}" stroke="{t['border']}" stroke-width="1"/>
  <line x1="{nx + 100}" y1="{ny}" x2="{nx + 100}" y2="{ny + nh}" stroke="{t['border']}" stroke-width="1"/>
  <line x1="{nx + 140}" y1="{ny}" x2="{nx + 140}" y2="{ny + nh}" stroke="{t['border']}" stroke-width="1"/>
  <text x="{nx + 16.5}" y="{ny + 14}" text-anchor="middle" font-family="{FONT_MONO}" font-size="8.0" font-weight="600" fill="{t['text']}">13/</text>
  <text x="{nx + 62}" y="{ny + 14}" text-anchor="middle" font-family="{FONT_MONO}" font-size="8.0" fill="{t['text']}">TaKaNa</text>
  <path d="M {nx + 89} {ny + 10} L {nx + 92} {ny + 13} L {nx + 95} {ny + 10}" stroke="{t['text_muted']}" stroke-width="1" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
  <text x="{nx + 116}" y="{ny + 14}" text-anchor="middle" font-family="{FONT_MONO}" font-size="8.0" fill="{t['text']}">(N)</text>
  <path d="M {nx + 129} {ny + 10} L {nx + 132} {ny + 13} L {nx + 135} {ny + 10}" stroke="{t['text_muted']}" stroke-width="1" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
  <text x="{nx + 170}" y="{ny + 14}" text-anchor="middle" font-family="{FONT_MONO}" font-size="8.0" fill="{t['text_sec']}">123456</text>

  <!-- shadcn CLI install bar -->
  <rect x="{x + 12}" y="{y + 82}" width="200" height="22" rx="6" fill="{t['surface']}" stroke="{t['border']}" stroke-width="1"/>
  <text x="{x + 22}" y="{y + 96}" font-family="{FONT_MONO}" font-size="8.5" fill="{t['text_muted']}">npx shadcn@latest add ...</text>
"""


def mini_mockup_browser(x: float, y: float, t: dict[str, str]) -> str:
    return f"""
  <rect x="{x}" y="{y}" width="224" height="114" rx="10" fill="{t['win_bg']}" stroke="{t['border_soft']}" stroke-width="1"/>
  <path d="M {x + 10} {y} H {x + 214} A 10 10 0 0 1 {x + 224} {y + 10} V {y + 24} H {x} V {y + 10} A 10 10 0 0 1 {x + 10} {y} Z" fill="{t['win_bar']}"/>
  <circle cx="{x + 12}" cy="{y + 12}" r="3" fill="#f87171"/>
  <circle cx="{x + 22}" cy="{y + 12}" r="3" fill="#fbbf24"/>
  <circle cx="{x + 32}" cy="{y + 12}" r="3" fill="#34d399"/>
  <rect x="{x + 44}" y="{y + 6}" width="168" height="12" rx="6" fill="{t['surface']}"/>
  <text x="{x + 128}" y="{y + 15}" text-anchor="middle" font-family="{FONT_MONO}" font-size="7.5" fill="{t['text_muted']}">nainghtetlinn.vercel.app</text>
  <!-- Hero wireframe -->
  <rect x="{x + 16}" y="{y + 38}" width="110" height="10" rx="5" fill="{t['text']}" opacity="0.85"/>
  <rect x="{x + 16}" y="{y + 54}" width="150" height="6" rx="3" fill="{t['text_muted']}" opacity="0.5"/>
  <rect x="{x + 16}" y="{y + 65}" width="92" height="6" rx="3" fill="{t['text_muted']}" opacity="0.35"/>
  <rect x="{x + 16}" y="{y + 82}" width="60" height="18" rx="5" fill="{t['accent']}"/>
  <rect x="{x + 84}" y="{y + 82}" width="56" height="18" rx="5" fill="{t['surface']}" stroke="{t['border']}" stroke-width="1"/>
  <rect x="{x + 152}" y="{y + 78}" width="56" height="24" rx="6" fill="{t['accent_pill_bg']}" stroke="{t['accent_pill_border']}" stroke-width="1"/>
"""


PROJECT_SPECS = [
    {
        "key": "dancefloor",
        "title": "dancefloor",
        "category": "AI · Computer Vision",
        "line1": "Full-stack rhythm-dance app where creators upload choreography & pose data,",
        "line2": "and players perform live while webcam MoveNet scoring tracks accuracy.",
        "stack": ["Next.js", "TensorFlow.js", "Neon PG", "Better Auth", "AWS S3"],
        "accent": "accent",
        "mockup": mini_mockup_dancefloor,
        "badge_text": "Featured Architecture",
    },
    {
        "key": "movie-booking-system",
        "title": "movie-booking-system",
        "category": "Full-Stack · E-Commerce",
        "line1": "Cinema ticket booking platform with showtime discovery, guest checkout,",
        "line2": "email receipts, and a role-based admin dashboard for venue management.",
        "stack": ["Next.js", "Prisma", "PostgreSQL", "AWS S3", "React Email"],
        "accent": "cyan",
        "mockup": mini_mockup_cinema,
        "badge_text": "Most Starred",
    },
    {
        "key": "naingcn",
        "title": "naingcn",
        "category": "Open Source · UI System",
        "line1": "shadcn/ui-compatible component registry installable via the shadcn CLI,",
        "line2": "paired with a Fumadocs documentation site featuring live code previews.",
        "stack": ["Next.js", "Tailwind v4", "Radix UI", "Fumadocs", "TypeScript"],
        "accent": "emerald",
        "mockup": mini_mockup_ui_kit,
        "badge_text": "Component Registry",
    },
    {
        "key": "portfolio",
        "title": "portfolio",
        "category": "Web · Showcase",
        "line1": "Personal developer portfolio highlighting shipped web & mobile projects,",
        "line2": "interactive UI experiments, technical stack, and direct contact links.",
        "stack": ["TypeScript", "Next.js", "Tailwind CSS", "Vercel"],
        "accent": "accent2",
        "mockup": mini_mockup_browser,
        "badge_text": "Live Site",
    },
]


def render_project_card(spec: dict[str, Any], data: dict[str, Any], theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 900, 144
    repo_meta = data.get("repos", {}).get(spec["key"], {})
    stars = repo_meta.get("stars", 0)
    forks = repo_meta.get("forks", 0)
    lang = repo_meta.get("language", "TypeScript")
    accent_color = t[spec["accent"]]

    px = 28.0
    stack_svg = []
    for tech in spec["stack"]:
        ps, pw = draw_pill(
            px, 99, tech,
            t["surface"], t["border_soft"], t["pill_text"],
            font_size=10.0, height=22, pad_x=9, mono=True, bold=False,
        )
        stack_svg.append(ps)
        px += pw + 7

    stats_label = f"{lang}"
    if stars > 0:
        stats_label += f"  ·  ★ {stars}"
    if forks > 0:
        fork_word = "fork" if forks == 1 else "forks"
        stats_label += f"  ·  {forks} {fork_word}"

    mockup_svg = spec["mockup"](654, 15, t)

    defs = f"""
    <clipPath id="pcClip-{spec['key']}">
      <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12"/>
    </clipPath>
    """
    body = f"""
  <g clip-path="url(#pcClip-{spec['key']})">
    <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" fill="{t['card']}"/>
    <rect x="0" y="0" width="4" height="{h}" fill="{accent_color}"/>
  </g>
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" stroke="{t['border']}" stroke-width="1"/>

  <text x="28" y="43" font-family="{FONT_SANS}" font-size="22" font-weight="800" letter-spacing="-0.3" fill="{t['text']}">{esc(spec['title'])}</text>
  <circle cx="{28 + approx_text_width(spec['title'], 22) + 18:.1f}" cy="36" r="4" fill="{LANG_COLORS.get(lang, accent_color)}"/>
  <text x="{28 + approx_text_width(spec['title'], 22) + 28:.1f}" y="40" font-family="{FONT_MONO}" font-size="11" fill="{t['text_muted']}">{esc(stats_label)}</text>

  <text x="28" y="69" font-family="{FONT_SANS}" font-size="12.8" fill="{t['text_sec']}">{esc(spec['line1'])}</text>
  <text x="28" y="87" font-family="{FONT_SANS}" font-size="12.8" fill="{t['text_sec']}">{esc(spec['line2'])}</text>

  {''.join(stack_svg)}
  {mockup_svg}
"""
    return svg_shell(w, h, f"Featured project: {spec['title']}", theme_name, defs, body)


def render_skills(theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 900, 314

    groups = [
        ("Languages", "accent", ["TypeScript", "JavaScript", "Go", "Java", "C++", "Python", "PHP", "SQL"]),
        ("Frontend & Mobile", "sky", ["React", "Next.js", "React Native", "Electron", "Tailwind CSS", "shadcn/ui", "Three.js"]),
        ("State & Forms", "amber", ["TanStack Query", "Zustand", "Redux", "Zod", "React Hook Form"]),
        ("Backend & APIs", "emerald", ["Node.js", "Bun", "Deno", "Express", "NestJS", "Spring", "GraphQL", "tRPC"]),
        ("Databases & Cloud", "accent2", ["PostgreSQL", "MySQL", "SQLite", "MongoDB", "Redis", "Vercel", "DigitalOcean", "Netlify", "Render"]),
        ("DevOps, AI & Craft", "rose", ["Docker", "Git", "GitHub", "GitHub Actions", "Linux", "Biome", "TensorFlow", "LangChain", "Figma"]),
    ]

    cw, ch = 290, 148
    gx, gy = 15, 18
    h = 314
    parts = []
    for idx, (title, color_key, items) in enumerate(groups):
        col = idx % 3
        row = idx // 3
        x = col * (cw + gx)
        y = row * (ch + gy)
        accent = t[color_key]

        parts.append(f"""
  <rect x="{x + 0.5}" y="{y + 0.5}" width="{cw - 1}" height="{ch - 1}" rx="14" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
  <rect x="{x + 18}" y="{y + 18}" width="10" height="10" rx="3" fill="{accent}"/>
  <text x="{x + 36}" y="{y + 27.5}" font-family="{FONT_SANS}" font-size="14" font-weight="700" fill="{t['text']}">{esc(title)}</text>
  <line x1="{x + 18}" y1="{y + 42}" x2="{x + cw - 18}" y2="{y + 42}" stroke="{t['border_soft']}" stroke-width="1"/>
""")
        # Wrap pills cleanly inside the card width
        px = x + 16
        py = y + 54
        max_x = x + cw - 16
        for item in items:
            pw = approx_text_width(item, 10.5, mono=False) + 18
            if px + pw > max_x and px > x + 16:
                px = x + 16
                py += 29
            ps, _ = draw_pill(
                px, py, item,
                t["surface"], t["border_soft"], t["pill_text"],
                font_size=10.5, height=22, pad_x=9, bold=False,
            )
            parts.append(ps)
            px += pw + 6

    return svg_shell(w, h, "Engineering Stack & Technical Skills", theme_name, "", "".join(parts))


def render_github_stats(data: dict[str, Any], theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 900, 464
    user = data["user"]
    stats = data["stats"]
    langs = data.get("languages", [])
    monthly = stats.get("monthly", [])
    days = stats.get("days", [])
    updated = data.get("updated_at", "")

    defs = f"""
    <linearGradient id="stGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t['accent']}"/>
      <stop offset="100%" stop-color="{t['cyan']}"/>
    </linearGradient>
    <clipPath id="langBarClip">
      <rect x="44" y="206" width="370" height="12" rx="6"/>
    </clipPath>
    <clipPath id="dashClip">
      <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="16"/>
    </clipPath>
    """

    # Header pill (right-aligned dynamically to card edge x=872)
    f_label = f"{user.get('followers', 0)} followers · Live"
    f_w = approx_text_width(f_label, 10.0) + 32.0
    followers_pill, _ = draw_pill(
        w - 28 - f_w, 18, f_label,
        t["emerald_bg"], t["emerald_border"], t["emerald"],
        font_size=10.0, height=22, pad_x=10, dot_color=t["emerald"],
    )

    # Top row: 5 KPI cards
    kpis = [
        ("CONTRIBUTIONS (1Y)", f"{stats.get('contributions_last_year', 0):,}", "Past 365 days", t["accent"]),
        ("LONGEST STREAK", f"{stats.get('longest_streak', 0)}d", "Consecutive days", t["cyan"]),
        ("CURRENT STREAK", f"{stats.get('current_streak', 0)}d", "Active run", t["emerald"] if stats.get("current_streak", 0) > 0 else t["text_muted"]),
        ("STARS EARNED", f"{user.get('total_stars', 0)}", "Across owned repos", t["amber"]),
        ("PUBLIC REPOS", f"{user.get('public_repos', 0)}", f"{user.get('owner_repos', 62)} original", t["accent2"]),
    ]
    kw = 160
    kg = 11
    kpi_svg = []
    for i, (label, val, sub, color) in enumerate(kpis):
        x = 28 + i * (kw + kg)
        kpi_svg.append(f"""
  <rect x="{x}" y="62" width="{kw}" height="82" rx="12" fill="{t['card_alt']}" stroke="{t['border']}" stroke-width="1"/>
  <rect x="{x + 14}" y="76" width="22" height="3" rx="1.5" fill="{color}"/>
  <text x="{x + 14}" y="93" font-family="{FONT_MONO}" font-size="8.7" font-weight="600" letter-spacing="0.5" fill="{t['text_muted']}">{esc(label)}</text>
  <text x="{x + 14}" y="121" font-family="{FONT_SANS}" font-size="25" font-weight="800" fill="{t['text']}">{esc(val)}</text>
  <text x="{x + 14}" y="135" font-family="{FONT_SANS}" font-size="10.2" fill="{t['text_sec']}">{esc(sub)}</text>
""")

    # Middle Left: Top Languages stacked bar + dot legend
    seg_svg = []
    sx = 44.0
    bar_total_w = 370.0
    total_pct = sum(float(l["pct"]) for l in langs) or 100.0
    for l in langs:
        sw = max(3.0, (float(l["pct"]) / total_pct) * bar_total_w)
        seg_svg.append(f'<rect x="{sx:.1f}" y="206" width="{sw:.1f}" height="12" fill="{l["color"]}"/>')
        sx += sw

    lang_rows = []
    for i, l in enumerate(langs[:6]):
        col = i % 2
        row = i // 2
        lx = 44 if col == 0 else 238
        rx = 216 if col == 0 else 414
        ly = 236 + row * 24
        pct_str = f"{l['pct']:.1f}%" if l["pct"] < 10 and l["pct"] != int(l["pct"]) else f"{round(l['pct'])}%"
        lang_rows.append(
            f'<circle cx="{lx + 5}" cy="{ly + 4}" r="4.2" fill="{l["color"]}"/>'
            f'<text x="{lx + 15}" y="{ly + 8}" font-family="{FONT_SANS}" font-size="11.5" font-weight="600" fill="{t["text"]}">{esc(l["name"])}</text>'
            f'<text x="{rx}" y="{ly + 8}" text-anchor="end" font-family="{FONT_MONO}" font-size="11" fill="{t["text_sec"]}">{esc(pct_str)}</text>'
        )

    # Middle Right: 12-Month Contribution Velocity Bar Chart
    chart_x, chart_y, chart_w, chart_h = 446, 162, 426, 146
    bars_svg = []
    peak_val = max((m["count"] for m in monthly), default=1) or 1
    peak_label = ""
    if monthly:
        peak_m = max(monthly, key=lambda m: m["count"])
        peak_label = f"Peak: {peak_m['label']} ({peak_m['count']})"
        bw = 20
        gap = (chart_w - 40 - len(monthly) * bw) / max(1, len(monthly) - 1)
        max_bar_h = 68
        base_y = chart_y + 114
        for i, m in enumerate(monthly):
            bx = chart_x + 20 + i * (bw + gap)
            bh = max(4.0, (m["count"] / peak_val) * max_bar_h) if m["count"] > 0 else 3.0
            by = base_y - bh
            if m["count"] == peak_val:
                fill = t["bar_peak"]
            elif m["count"] >= peak_val * 0.55:
                fill = t["bar_mid"]
            else:
                fill = t["bar_muted"]
            bars_svg.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw}" height="{bh:.1f}" rx="4" fill="{fill}"/>')
            if m["count"] > 0 and (m["count"] == peak_val or i in (0, len(monthly) - 1) or m["count"] >= peak_val * 0.7):
                bars_svg.append(
                    f'<text x="{bx + bw / 2:.1f}" y="{by - 4:.1f}" text-anchor="middle" '
                    f'font-family="{FONT_MONO}" font-size="8.2" fill="{t["text_sec"]}">{m["count"]}</text>'
                )
            bars_svg.append(
                f'<text x="{bx + bw / 2:.1f}" y="{base_y + 14}" text-anchor="middle" '
                f'font-family="{FONT_MONO}" font-size="8.5" fill="{t["text_muted"]}">{esc(m["label"])}</text>'
            )

    # Bottom Row: 53-week Contribution Heatmap
    hm_x, hm_y = 28, 326
    hm_w, hm_h = 844, 118
    cells_svg = []
    month_labels_svg = []
    if days:
        sorted_days = sorted(days, key=lambda d: d["date"])
        # Align start to Sunday (weekday(): Mon=0..Sun=6 -> (wd+1)%7)
        first_dt = datetime.strptime(sorted_days[0]["date"], "%Y-%m-%d")
        pad_start = (first_dt.weekday() + 1) % 7
        padded: list[dict[str, Any] | None] = [None] * pad_start + sorted_days
        num_weeks = (len(padded) + 6) // 7
        # Keep at most 53 weeks
        if num_weeks > 53:
            padded = padded[(num_weeks - 53) * 7:]
            num_weeks = 53
        cell = 11
        step = 15.2
        grid_left = hm_x + 22
        grid_top = hm_y + 46
        last_month = None
        level_colors = [t["hm0"], t["hm1"], t["hm2"], t["hm3"], t["hm4"]]
        for wi in range(num_weeks):
            col_first_date = None
            for di in range(7):
                idx = wi * 7 + di
                if idx >= len(padded) or padded[idx] is None:
                    continue
                d = padded[idx]
                if col_first_date is None:
                    col_first_date = d["date"]
                lv = max(0, min(4, int(d.get("level", 0))))
                cx = grid_left + wi * step
                cy = grid_top + di * 9.0
                cells_svg.append(
                    f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell}" height="7.0" rx="2" fill="{level_colors[lv]}"/>'
                )
            if col_first_date:
                m_num = int(col_first_date[5:7])
                if m_num != last_month and wi < num_weeks - 1:
                    last_month = m_num
                    month_labels_svg.append(
                        f'<text x="{grid_left + wi * step:.1f}" y="{grid_top - 7}" '
                        f'font-family="{FONT_MONO}" font-size="8.2" fill="{t["text_muted"]}">{MONTH_NAMES[m_num - 1]}</text>'
                    )

    body = f"""
  <g clip-path="url(#dashClip)">
    <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="16" fill="{t['card']}"/>
    <rect x="0" y="0" width="{w}" height="3" fill="url(#stGrad)"/>
  </g>
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="16" stroke="{t['border']}" stroke-width="1"/>

  <text x="28" y="34" font-family="{FONT_SANS}" font-size="16" font-weight="800" fill="{t['text']}">GitHub Engineering Activity</text>
  <text x="268" y="33" font-family="{FONT_MONO}" font-size="11" fill="{t['text_muted']}">@{esc(user.get('login', USERNAME))}  ·  auto-updated {esc(updated)}</text>
  {followers_pill}

  {''.join(kpi_svg)}

  <!-- Top Languages panel -->
  <rect x="28" y="162" width="402" height="146" rx="12" fill="{t['card_alt']}" stroke="{t['border']}" stroke-width="1"/>
  <text x="44" y="186" font-family="{FONT_SANS}" font-size="13" font-weight="700" fill="{t['text']}">Top Languages</text>
  <text x="414" y="186" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" fill="{t['text_muted']}">% of code</text>
  <rect x="44" y="206" width="370" height="12" rx="6" fill="{t['track']}"/>
  <g clip-path="url(#langBarClip)">
    {''.join(seg_svg)}
  </g>
  {''.join(lang_rows)}

  <!-- Monthly Contribution Velocity panel -->
  <rect x="{chart_x}" y="{chart_y}" width="{chart_w}" height="{chart_h}" rx="12" fill="{t['card_alt']}" stroke="{t['border']}" stroke-width="1"/>
  <text x="{chart_x + 18}" y="{chart_y + 24}" font-family="{FONT_SANS}" font-size="13" font-weight="700" fill="{t['text']}">Monthly Contribution Velocity</text>
  <text x="{chart_x + chart_w - 18}" y="{chart_y + 24}" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" fill="{t['accent']}">{esc(peak_label)}</text>
  {''.join(bars_svg)}

  <!-- 52-Week Heatmap panel -->
  <rect x="{hm_x}" y="{hm_y}" width="{hm_w}" height="{hm_h}" rx="12" fill="{t['card_alt']}" stroke="{t['border']}" stroke-width="1"/>
  <text x="{hm_x + 22}" y="{hm_y + 21}" font-family="{FONT_SANS}" font-size="11.5" font-weight="700" fill="{t['text']}">52-Week Contribution Heatmap</text>
  <text x="{hm_x + hm_w - 116}" y="{hm_y + 20}" text-anchor="end" font-family="{FONT_MONO}" font-size="8.5" fill="{t['text_muted']}">Less</text>
  <rect x="{hm_x + hm_w - 109}" y="{hm_y + 13}" width="9" height="9" rx="2" fill="{t['hm0']}"/>
  <rect x="{hm_x + hm_w - 96}" y="{hm_y + 13}" width="9" height="9" rx="2" fill="{t['hm1']}"/>
  <rect x="{hm_x + hm_w - 83}" y="{hm_y + 13}" width="9" height="9" rx="2" fill="{t['hm2']}"/>
  <rect x="{hm_x + hm_w - 70}" y="{hm_y + 13}" width="9" height="9" rx="2" fill="{t['hm3']}"/>
  <rect x="{hm_x + hm_w - 57}" y="{hm_y + 13}" width="9" height="9" rx="2" fill="{t['hm4']}"/>
  <text x="{hm_x + hm_w - 43}" y="{hm_y + 20}" font-family="{FONT_MONO}" font-size="8.5" fill="{t['text_muted']}">More</text>
  {''.join(month_labels_svg)}
  {''.join(cells_svg)}
"""
    return svg_shell(w, h, "GitHub Engineering Activity Dashboard", theme_name, defs, body)


def render_footer(theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 900, 74
    defs = f"""
    <linearGradient id="ftGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t['accent']}" stop-opacity="0.1"/>
      <stop offset="50%" stop-color="{t['accent2']}" stop-opacity="0.9"/>
      <stop offset="100%" stop-color="{t['cyan']}" stop-opacity="0.1"/>
    </linearGradient>
    """
    body = f"""
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="14" fill="{t['card']}" stroke="{t['border']}" stroke-width="1"/>
  <rect x="20" y="0.5" width="{w - 40}" height="2" rx="1" fill="url(#ftGrad)"/>
  <text x="450" y="34" text-anchor="middle" font-family="{FONT_SANS}" font-size="14" font-weight="700" fill="{t['text']}">Let&apos;s build something thoughtful, fast, and scalable together.</text>
  <text x="450" y="54" text-anchor="middle" font-family="{FONT_MONO}" font-size="10.5" fill="{t['text_muted']}">Freelance, part-time &amp; full-time roles  ·  naing.work.it@gmail.com  ·  GMT+6:30</text>
"""
    return svg_shell(w, h, "Contact Naing Htet Linn", theme_name, defs, body)


def write_svg(name: str, content: str) -> None:
    out = ASSETS_DIR / name
    out.write_text(content, encoding="utf-8")


def generate_all(data: dict[str, Any]) -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    for theme in ("dark", "light"):
        write_svg(f"hero-{theme}.svg", render_hero(data, theme))
        write_svg(f"about-{theme}.svg", render_about(data, theme))
        write_svg(f"skills-{theme}.svg", render_skills(theme))
        write_svg(f"github-stats-{theme}.svg", render_github_stats(data, theme))
        write_svg(f"footer-{theme}.svg", render_footer(theme))
        for spec in PROJECT_SPECS:
            write_svg(f"project-{spec['key']}-{theme}.svg", render_project_card(spec, data, theme))


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate GitHub profile SVG assets.")
    parser.add_argument("--fetch", action="store_true", help="Fetch live data from GitHub before rendering.")
    args = parser.parse_args()

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    existing: dict[str, Any] = {}
    if DATA_PATH.exists():
        existing = json.loads(DATA_PATH.read_text(encoding="utf-8"))

    if args.fetch or not existing:
        print(f"Fetching live GitHub data for @{USERNAME}...")
        data = fetch_all_data(existing)
        DATA_PATH.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    else:
        data = existing

    generate_all(data)
    print(f"Generated SVG assets in {ASSETS_DIR} (updated_at={data.get('updated_at')})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
