"""周报生成：三个板块，聚焦「发现新兴项目」。

- 🚀 七日增速榜：有上周基线的项目，按精确 star 增量排序
- 🌟 新上榜黑马：上周不在池中（发现即信号），按 star/天 动量排序
- 🐣 新开源项目：创建 ≤7 天，总 star ≈ 周增量，直接排序
"""

from __future__ import annotations

import html
import os
from datetime import datetime, timezone

from . import config


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _today_cn() -> str:
    return _now().strftime("%Y-%m-%d")


def _parse_dt(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


def age_days(repo: dict) -> int | None:
    dt = _parse_dt(repo.get("created_at"))
    if not dt:
        return None
    return max(0, (_now() - dt).days)


def partition(repos: list[dict]) -> tuple[list[dict], list[dict], list[dict]]:
    """把项目分进三个板块：增速榜 / 新上榜黑马 / 新开源。"""
    movers: list[dict] = []
    new_faces: list[dict] = []
    new_repos: list[dict] = []

    for r in repos:
        d = r.get("star_delta")
        age = age_days(r)
        if d is not None and d > 0:
            movers.append(r)
        elif d is None:
            # 新面孔：按创建时间分流
            if age is not None and age <= config.NEW_REPO_DAYS:
                new_repos.append(r)
            else:
                new_faces.append(r)
        # d <= 0：本周无增长，不上榜

    movers.sort(key=lambda r: r["star_delta"], reverse=True)

    # 动量 = star / 开源至今天数（新面孔无基线时的热度启发式）
    def momentum(r: dict) -> float:
        age = age_days(r)
        if age is None:
            return -1.0  # 无 created_at 的排在最后
        return r["stars"] / max(age, 1)

    new_faces = [r for r in new_faces if r["stars"] >= config.NEW_FACE_MIN_STARS]
    new_faces.sort(key=momentum, reverse=True)

    new_repos.sort(key=lambda r: r["stars"], reverse=True)

    return movers, new_faces, new_repos


def _esc_desc(s: str) -> str:
    return (s or "（无描述）").replace("|", "\\|").replace("\n", " ")

def _trend_header(stats: dict) -> list[str]:
    """报告头部的热词说明。"""
    lines = []
    if stats.get("trend_terms"):
        lines.append(f"> 🔥 谷歌趋势 AI 热词（本期发现层）：{', '.join(stats['trend_terms'])}")
    if stats.get("extra_keywords"):
        lines.append(f"> 📌 外部热词：{', '.join(stats['extra_keywords'])}")
    if stats.get("trend_hits"):
        lines.append(f"> 经热词发现的项目 {stats['trend_hits']} 个，榜单中以 🔥 标记。")
    return lines


def _name_cell(r: dict) -> str:
    badge = f"🔥{r['via_trend']} " if r.get("via_trend") else ""
    return f"{badge}[{r['full_name']}]({r['html_url']})"


def generate_markdown(repos: list[dict], stats: dict) -> str:
    movers, new_faces, new_repos = partition(repos)
    movers = movers[: config.TOP_MAIN]
    new_faces = new_faces[: config.TOP_NEW_FACES]
    new_repos = new_repos[: config.TOP_NEW_REPOS]

    lines = [
        f"# AI 热门项目周报 ({_today_cn()})",
        "",
        f"> 本期候选池 {stats.get('after_filter', len(repos))} 个项目"
        f"（搜索候选 {stats.get('candidates', '?')}，AI 相关性过滤掉 {stats.get('filtered', '?')}）。",
        f"> 目标：发现**新兴起的 AI 项目**——包括刚开源、star 起飞的新面孔。",
        *_trend_header(stats),
        "",
    ]

    # 🚀 七日增速榜
    lines += ["## 🚀 七日增速榜（对比上周快照，精确增量）", ""]
    if movers:
        lines += [
            "| # | 项目 | 7天⭐增量 | 总⭐ | 主要语言 | 一句话描述 |",
            "| ---: | --- | ---: | ---: | --- | --- |",
        ]
        for i, r in enumerate(movers, 1):
            lines.append(
                f"| {i} | {_name_cell(r)} | +{r['star_delta']} "
                f"| {r['stars']} | {r['language']} | {_esc_desc(r['description'])} |"
            )
    else:
        lines.append("（本期无——首次运行尚无上周基线，请看下面两个板块）")
    lines.append("")

    # 🌟 新上榜黑马
    lines += [
        "## 🌟 新上榜黑马（上周未收录；按 star/天 动量排序）",
        "",
        "*这些项目上周不在候选池中——第一次被收录本身就是信号。动量 = 总star ÷ 开源至今天数。*",
        "",
    ]
    if new_faces:
        lines += [
            "| # | 项目 | 总⭐ | 开源至今 | 日均⭐ | 主要语言 | 一句话描述 |",
            "| ---: | --- | ---: | ---: | ---: | --- | --- |",
        ]
        for i, r in enumerate(new_faces, 1):
            age = age_days(r)
            age_s = f"{age}天" if age is not None else "—"
            mom_s = f"{r['stars'] / max(age, 1):.0f}" if age else "—"
            lines.append(
                f"| {i} | {_name_cell(r)} | {r['stars']} "
                f"| {age_s} | {mom_s} | {r['language']} | {_esc_desc(r['description'])} |"
            )
    else:
        lines.append("（本期无）")
    lines.append("")

    # 🐣 新开源项目
    lines += [
        f"## 🐣 新开源项目（创建 ≤{config.NEW_REPO_DAYS} 天，按总 star 排序）",
        "",
        "*总 star 即本周增量（全部 star 都是这几天攒的）。*",
        "",
    ]
    if new_repos:
        lines += [
            "| # | 项目 | 总⭐ | 开源天数 | 主要语言 | 一句话描述 |",
            "| ---: | --- | ---: | ---: | --- | --- |",
        ]
        for i, r in enumerate(new_repos, 1):
            age = age_days(r)
            age_s = f"{age}天" if age is not None else "—"
            lines.append(
                f"| {i} | {_name_cell(r)} | {r['stars']} "
                f"| {age_s} | {r['language']} | {_esc_desc(r['description'])} |"
            )
    else:
        lines.append("（本期无）")
    lines.append("")

    lines += [
        "---",
        "*由 [ai-trending-digest](https://github.com/ShuaiLLi/ai-trending-digest) 自动生成。*",
    ]
    return "\n".join(lines)


def _esc(s: str) -> str:
    return html.escape(s or "", quote=True)


def _row(cells: list[str]) -> str:
    return "<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"


def _link(r: dict) -> str:
    badge = f"🔥{_esc(r['via_trend'])} " if r.get("via_trend") else ""
    return f"{badge}<a href=\"{_esc(r['html_url'])}\">{_esc(r['full_name'])}</a>"


def generate_html(repos: list[dict], stats: dict) -> str:
    movers, new_faces, new_repos = partition(repos)
    movers = movers[: config.TOP_MAIN]
    new_faces = new_faces[: config.TOP_NEW_FACES]
    new_repos = new_repos[: config.TOP_NEW_REPOS]

    def table(headers: list[str], rows: list[str]) -> str:
        head = "<thead><tr>" + "".join(f"<th>{h}</th>" for h in headers) + "</tr></thead>"
        body = "<tbody>" + "".join(rows) + "</tbody>"
        return f"<table>{head}{body}</table>"

    sections = []

    # 🚀
    if movers:
        rows = [
            _row([str(i), _link(r), f"+{r['star_delta']}", str(r["stars"]), _esc(r["language"]), _esc(r["description"])])
            for i, r in enumerate(movers, 1)
        ]
        sections.append(
            "<h2>🚀 七日增速榜（对比上周快照，精确增量）</h2>"
            + table(["#", "项目", "7天⭐增量", "总⭐", "主要语言", "一句话描述"], rows)
        )
    else:
        sections.append(
            "<h2>🚀 七日增速榜</h2><p>（本期无——首次运行尚无上周基线，请看下面两个板块）</p>"
        )

    # 🌟
    if new_faces:
        rows = []
        for i, r in enumerate(new_faces, 1):
            age = age_days(r)
            age_s = f"{age} 天" if age is not None else "—"
            mom_s = f"{r['stars'] / max(age, 1):.0f}" if age else "—"
            rows.append(_row([str(i), _link(r), str(r["stars"]), age_s, mom_s, _esc(r["language"]), _esc(r["description"])]))
        sections.append(
            "<h2>🌟 新上榜黑马（上周未收录；按 star/天 动量排序）</h2>"
            "<p class='note'>这些项目上周不在候选池中——第一次被收录本身就是信号。动量 = 总star ÷ 开源至今天数。</p>"
            + table(["#", "项目", "总⭐", "开源至今", "日均⭐", "主要语言", "一句话描述"], rows)
        )

    # 🐣
    if new_repos:
        rows = []
        for i, r in enumerate(new_repos, 1):
            age = age_days(r)
            age_s = f"{age} 天" if age is not None else "—"
            rows.append(_row([str(i), _link(r), str(r["stars"]), age_s, _esc(r["language"]), _esc(r["description"])]))
        sections.append(
            f"<h2>🐣 新开源项目（创建 ≤{config.NEW_REPO_DAYS} 天，按总 star 排序）</h2>"
            "<p class='note'>总 star 即本周增量（全部 star 都是这几天攒的）。</p>"
            + table(["#", "项目", "总⭐", "开源天数", "主要语言", "一句话描述"], rows)
        )

    trend_bits = []
    if stats.get("trend_terms"):
        trend_bits.append(f"🔥 谷歌趋势 AI 热词（本期发现层）：{_esc(', '.join(stats['trend_terms']))}")
    if stats.get("extra_keywords"):
        trend_bits.append(f"📌 外部热词：{_esc(', '.join(stats['extra_keywords']))}")
    if stats.get("trend_hits"):
        trend_bits.append(f"经热词发现的项目 {stats['trend_hits']} 个，榜单中以 🔥 标记")
    trend_html = ('<div class="meta">' + "；".join(trend_bits) + "</div>") if trend_bits else ""

    empty = [
        "<h2>🌟 新上榜黑马</h2><p>（本期无）</p>",
        "<h2>🐣 新开源项目</h2><p>（本期无）</p>",
    ]

    content = "".join(sections)
    if len(sections) == 1 and movers:
        content += "".join(empty)

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AI 热门项目周报 {_today_cn()}</title>
<style>
  body {{ font-family: -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif;
         color: #24292f; max-width: 1080px; margin: 24px auto; padding: 0 16px; }}
  h1 {{ font-size: 22px; }} h2 {{ font-size: 17px; margin-top: 28px; }}
  table {{ border-collapse: collapse; width: 100%; font-size: 13px; }}
  th, td {{ border: 1px solid #d0d7de; padding: 5px 8px; vertical-align: top; }}
  th {{ background: #f6f8fa; text-align: left; }}
  td:nth-child(3), td:nth-child(4) {{ text-align: right; white-space: nowrap; }}
  td a {{ color: #0969da; text-decoration: none; }}
  .meta, .note {{ color: #57606a; font-size: 12.5px; margin: 6px 0 12px; }}
</style>
</head>
<body>
<h1>AI 热门项目周报 ({_today_cn()})</h1>
<div class="meta">本期候选池 {stats.get('after_filter', len(repos))} 个项目（搜索候选 {stats.get('candidates', '?')}，AI 相关性过滤掉 {stats.get('filtered', '?')}）。目标：发现新兴起的 AI 项目，包括刚开源、star 起飞的新面孔。</div>
{trend_html}
{content}
<p style="color:#57606a;font-size:12px;margin-top:24px">由
<a href="https://github.com/ShuaiLLi/ai-trending-digest">ai-trending-digest</a> 自动生成。</p>
</body>
</html>"""


def save_report(md: str, html_body: str) -> tuple[str, str]:
    d = config.output_dir()
    os.makedirs(d, exist_ok=True)
    date = _today_cn()
    md_path = os.path.join(d, f"weekly-digest-{date}.md")
    html_path = os.path.join(d, f"weekly-digest-{date}.html")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md)
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_body)
    print(f"[info] Markdown 周报已保存: {md_path}")
    print(f"[info] HTML 周报已保存: {html_path}")
    return md_path, html_path
