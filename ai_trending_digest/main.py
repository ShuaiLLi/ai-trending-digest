"""主入口：收集 -> 计算 delta -> 生成周报 -> （可选）发送邮件 -> 保存快照。

本地运行：
    GITHUB_TOKEN=ghp_xxx python -m ai_trending_digest.main

不带 SMTP_* 环境变量时只打印并写文件，不发送邮件。
"""

from __future__ import annotations

import sys

from . import collector, config, mailer, reporter, snapshot


def main() -> int:
    print("=" * 60)
    print("ai-trending-digest: 每周 AI 热门项目收集")
    print("=" * 60)

    token = config.github_token()
    if not token:
        print("[warn] 未设置 GITHUB_TOKEN/GH_TOKEN，将以匿名身份调用 GitHub API（配额很低）。")

    # 1. 收集候选项目
    repos = collector.collect()
    if not repos:
        print("[error] 未收集到任何项目，退出。")
        return 1

    # 2. 加载上周快照并计算 star 增量
    previous = snapshot.load_previous_snapshot()
    has_snapshot = previous is not None
    if has_snapshot:
        print(f"[info] 已加载上周快照，含 {len(previous)} 个项目，用于计算增量。")
    else:
        print("[info] 未找到上周快照（首次运行），将按总 star 数排序。")
    repos = snapshot.compute_deltas(repos, previous)

    # 3. 生成周报
    md = reporter.generate_markdown(repos, has_snapshot)
    html_body = reporter.generate_html(repos, has_snapshot)
    md_path, html_path = reporter.save_report(md, html_body)

    # 打印 Markdown 周报到标准输出
    print("\n" + "=" * 60)
    print("周报内容（Markdown）:")
    print("=" * 60)
    print(md)
    print("=" * 60 + "\n")

    # 4. 发送邮件（无 SMTP 配置时自动跳过）
    mailer.send(html_body, config.report_subject())

    # 5. 保存本周快照（供下次运行对比）
    snapshot.save_snapshot(repos)

    print("[info] 完成。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
