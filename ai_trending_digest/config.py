"""配置：关注的 AI 方向、搜索主题/关键词、各类阈值。

所有阈值都做成环境变量可覆盖，方便在 GitHub Actions 里调整而无需改代码。
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

# ---------------------------------------------------------------------------
# 关注的 AI 方向（主题 / 关键词）
# ---------------------------------------------------------------------------
# 主题（GitHub topic，精确匹配）
TOPICS: list[str] = [
    "ai",
    "llm",
    "ai-agent",
    "agent",
    "ai-gateway",
    "llm-framework",
    "mcp",
    "rag",
    "ai-engineering",
]

# 关键词（在仓库名 / 描述里模糊匹配）
KEYWORDS: list[str] = [
    "ai gateway",
    "llm agent",
    "mcp server",
    "rag framework",
    "agent framework",
    "llm gateway",
]

# ---------------------------------------------------------------------------
# 搜索参数
# ---------------------------------------------------------------------------
# 单次搜索每页返回数（GitHub Search API 单页最多 100）
SEARCH_PER_PAGE = int(os.getenv("SEARCH_PER_PAGE", "40"))

# 最终周报展示的项目数量
TOP_N = int(os.getenv("TOP_N", "30"))

# 候选池最小 star 阈值（避免噪声小项目）
MIN_STARS = int(os.getenv("MIN_STARS", "100"))

# "近期新建" 项目的回看天数（用于补充发现增长快的新项目）
RECENT_CREATED_DAYS = int(os.getenv("RECENT_CREATED_DAYS", "30"))


def _now() -> datetime:
    return datetime.now(timezone.utc)


def recent_created_date() -> str:
    """返回 RECENT_CREATED_DAYS 天前的 ISO 日期（YYYY-MM-DD），用于 created:> 过滤。"""
    return (_now() - timedelta(days=RECENT_CREATED_DAYS)).strftime("%Y-%m-%d")


# ---------------------------------------------------------------------------
# 运行参数（环境变量）
# ---------------------------------------------------------------------------
def github_token() -> str | None:
    """优先使用 GH_TOKEN（更高配额），其次 GITHUB_TOKEN。"""
    return os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN")


def snapshot_dir() -> str:
    return os.getenv("SNAPSHOT_DIR", os.path.join(os.getcwd(), "data", "snapshots"))


def output_dir() -> str:
    return os.getenv("OUTPUT_DIR", os.path.join(os.getcwd(), "output"))


def smtp_config() -> dict | None:
    """返回 SMTP 配置字典；缺少任一必需项时返回 None（只打印不发送）。"""
    keys = ("SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASS", "TO_EMAIL")
    vals = {k: os.getenv(k) for k in keys}
    if not all(vals.values()):
        return None
    return vals


def report_subject() -> str:
    today = _now().strftime("%Y-%m-%d")
    return os.getenv("REPORT_SUBJECT", f"AI 热门项目周报 - {today}")


def sender_email() -> str:
    """发件人地址，默认用 SMTP_USER。"""
    return os.getenv("FROM_EMAIL") or os.getenv("SMTP_USER", "ai-trending-digest@localhost")
