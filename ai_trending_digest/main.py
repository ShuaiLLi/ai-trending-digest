"""主入口：宽撒网收集 -> 回访旧池 -> 计算增量 -> 生成三板块周报 -> （可选）发邮件 -> 保存快照。

本地运行：
    GITHUB_TOKEN=ghp_xxx python -m ai_trending_digest

不带 SMTP_* 环境变量时只打印并写文件，不发送邮件。
"""

from __future__ import annotations

import sys

from . import collector, config, mailer, reporter, snapshot, trends


def main() -> int:
    print("=" * 60)
    print("ai-trending-digest: 每周 AI 热门项目收集（发现新兴项目导向）")
    print("=" * 60)

    token = config.github_token()
    if not token:
        print("[warn] 未设置 GITHUB_TOKEN/GH_TOKEN，将以匿名身份调用 GitHub API（配额很低）。")

    # 1. 谷歌趋势热词（发现层，失败自动降级）
    trend_terms = trends.fetch_ai_trend_terms() if config.TRENDS_ENABLED else []
    trend_names = [t for t, _ in trend_terms]

    # 2. 宽撒网收集候选项目（含"新开源"低门槛窗口查询 + 趋势/外部热词）
    repos, stats = collector.collect(trend_names, config.EXTRA_KEYWORDS)
    if not repos:
        print("[error] 未收集到任何项目，退出。")
        return 1

    # 2. 加载上周快照
    previous = snapshot.load_previous_snapshot()
    if previous:
        print(f"[info] 已加载上周快照，含 {len(previous)} 个项目。")

        # 3. 回访旧池成员，刷新 star（保证增速连续性）
        refreshed, n = collector.refetch_previous_pool(previous, token)
        print(f"[info] 回访旧池 {n} 个项目。")
        by_name = {r["full_name"]: r for r in repos}
        for name, r in refreshed.items():
            if name in by_name:
                # 搜索结果可能不是最新，用详情接口的数据覆盖
                by_name[name].update({k: v for k, v in r.items() if k != "full_name"})
            else:
                # 跌出本周搜索结果的项目，靠回访保住它在池中的位置
                repos.append(r)
        print(f"[info] 回访找回 {len(refreshed) - len(set(refreshed) & set(by_name))} 个跌出搜索结果的项目，"
              f"当前池子 {len(repos)} 个。")
    else:
        print("[info] 未找到上周快照（首次运行），本周将建立基线。")

    # 4. 计算精确增量（上周在池中的项目）
    repos = snapshot.compute_deltas(repos, previous)

    # 5. 生成三板块周报
    stats["filtered"] = stats.get("candidates", 0) - stats.get("after_filter", 0)
    stats["trend_terms"] = trend_names
    stats["extra_keywords"] = config.EXTRA_KEYWORDS
    md = reporter.generate_markdown(repos, stats)
    html_body = reporter.generate_html(repos, stats)
    reporter.save_report(md, html_body)

    print("\n" + "=" * 60)
    print("周报内容（Markdown）:")
    print("=" * 60)
    print(md)
    print("=" * 60 + "\n")

    # 6. 发送邮件（无 SMTP 配置时自动跳过）
    mailer.send(html_body, config.report_subject())

    # 7. 保存本周快照（含 created_at，供下次计算增量与动量）
    snapshot.save_snapshot(repos)

    print("[info] 完成。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
