"""周报生成：对项目排序并生成中文 Markdown / HTML 周报。"""

from __future__ import annotations

import html
import os
from datetime import datetime, timezone
from typing import Any

from . import config


def rank(repos: list[dict]) -> list[dict]:
    """排序：有 star_delta 时按增量降序（None 视为 0）；无快照时按总 star 降序。"""
    has_delta = any(r.get("star_delta") is not None for r in repos)

    def delta_val(r: dict) -> int:
        return r.get("star_delta") if r.get("star_delta") is not None else 0

    if has_delta:
        repos.sort(key=lambda r: (delta_val(r), r["stars"]), reverse=True)
    else:
        repos.sort(key=lambda r: r["stars"], reverse=True)
    return repos


def _fmt_delta(r: dict) -> str:
    d = r.get("star_delta")
    if d is None:
        return "—（首次运行）"
    if d > 0:
        return f"+{d}"
    return str(d)


def _today_cn() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def generate_markdown(repos: list[dict], has_snapshot: bool) -> str:
    top = rank(repos)[: config.TOP_N]
    basis = "对比上周快照的 star 增量" if has_snapshot else "首次运行，按总 star 数排序"

    lines = [
        f"# AI 热门项目周报 ({_today_cn()})",
        "",
        f"> 本周共收录 {len(repos)} 个候选项目，展示前 {len(top)} 个。",
        f"> 排序依据：{basis}。",
        "",
        "| # | 项目 | 7天⭐增量 | 总⭐ | 主要语言 | 一句话描述 |",
        "| ---: | --- | ---: | ---: | --- | --- |",
    ]
    for i, r in enumerate(top, 1):
        desc = r["description"] or "（无描述）"
        desc = desc.replace("|", "\\|").replace("\n", " ")
        name = f"[{r['full_name']}]({r['html_url']})"
        lines.append(
            f"| {i} | {name} | {_fmt_delta(r)} | {r['stars']} | {r['language']} | {desc} |"
        )

    lines.append("")
    lines.append("## 关注方向")
    lines.append("")
    lines.append("AI 网关、Agent 应用与框架、LLM 工具链、AI 工程类（可观测、RAG、MCP 等）。")
    lines.append("")
    lines.append("---")
    lines.append("*由 [ai-trending-digest](https://github.com/ShuaiLLi/ai-trending-digest) 自动生成。*")
    return "\n".join(lines)


def _esc(s: str) -> str:
    return html.escape(s or "", quote=True)


def generate_html(repos: list[dict], has_snapshot: bool) -> str:
    top = rank(repos)[: config.TOP_N]
    basis = "对比上周快照的 star 增量" if has_snapshot else "首次运行，按总 star 数排序"

    rows = []
    for i, r in enumerate(top, 1):
        delta = _fmt_delta(r)
        desc = _esc(r["description"] or "（无描述）")
        name = f'<a href="{_esc(r["html_url"])}">{_esc(r["full_name"])}</a>'
        rows.append(
            "<tr>"
            f"<td style=\"text-align:right\">{i}</td>"
            f"<td>{name}</td>"
            f"<td style=\"text-align:right\">{_esc(delta)}</td>"
            f"<td style=\"text-align:right\">{r['stars']}</td>"
            f"<td>{_esc(r['language'])}</td>"
            f"<td>{desc}</td>"
            "</tr>"
        )

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AI 热门项目周报 {_today_cn()}</title>
<style>
  body {{ font-family: -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif;
         color: #24292f; max-width: 960px; margin: 24px auto; padding: 0 16px; }}
  h1 {{ font-size: 22px; }}
  table {{ border-collapse: collapse; width: 100%; font-size: 14px; }}
  th, td {{ border: 1px solid #d0d7de; padding: 6px 8px; vertical-align: top; }}
  th {{ background: #f6f8fa; text-align: left; }}
  td a {{ color: #0969da; text-decoration: none; }}
  .meta {{ color: #57606a; font-size: 13px; margin: 8px 0 16px; }}
</style>
</head>
<body>
<h1>AI 热门项目周报 ({_today_cn()})</h1>
<div class="meta">本周共收录 {len(repos)} 个候选项目，展示前 {len(top)} 个。排序依据：{basis}。</div>
<table>
<thead><tr>
<th style="width:32px">#</th><th>项目</th><th>7天⭐增量</th><th>总⭐</th><th>主要语言</th><th>一句话描述</th>
</tr></thead>
<tbody>
{"".join(rows)}
</tbody>
</table>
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
