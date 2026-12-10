"""配置：关注的 AI 方向、搜索主题/关键词、各类阈值。

目标：快速发现「新兴起的 AI 项目」——可能昨天才开源、star 增速飞快，
而不仅仅是总 star 排行榜上的常客。所有阈值均可用环境变量覆盖。
"""

from __future__ import annotations

import os
import re
from datetime import datetime, timedelta, timezone

# ---------------------------------------------------------------------------
# 关注的 AI 方向（主题 / 关键词）
# ---------------------------------------------------------------------------
# 主题（GitHub topic，精确匹配；注意 GitHub 不做单复数/同义词归一，
# 所以 ai-agent 与 ai-agents 是两个不同 topic，必须都覆盖）
TOPICS: list[str] = [
    "ai",
    "llm",
    "ai-agent",
    "ai-agents",
    "agent",
    "agents",
    "agentic",
    "agentic-ai",
    "agent-ide",
    "ai-gateway",
    "ai-gateways",
    "llm-gateway",
    "llm-router",
    "llm-framework",
    "mcp",
    "mcp-server",
    "mcp-servers",
    "model-context-protocol",
    "rag",
    "ai-engineering",
    "ai-tools",
    "ai-coding",
]

# 关键词（在仓库名 / 描述里模糊匹配）
KEYWORDS: list[str] = [
    "ai gateway",
    "llm agent",
    "agent framework",
    "llm framework",
    "mcp server",
    "rag framework",
    "ai ide",
    "coding agent",
]

# ---------------------------------------------------------------------------
# 抓"新开源"项目的低门槛查询
# ---------------------------------------------------------------------------
# 新项目常常还没打 topic，因此同时用 topic 与 名字/描述关键词两条路抓。
YOUNG_TOPICS: list[str] = ["llm", "ai-agent", "ai-agents", "agent", "mcp", "rag"]
# (回看天数, 最低 star)
YOUNG_TOPIC_WINDOWS: list[tuple[int, int]] = [
    (7, 5),
    (30, 20),
    (90, 100),
]
YOUNG_KEYWORDS: list[str] = ["llm", "ai agent", "mcp", "gpt", "rag", "ai ide"]
YOUNG_KEYWORD_WINDOW: tuple[int, int] = (14, 5)  # (天数, 最低 star)

# ---------------------------------------------------------------------------
# 搜索参数
# ---------------------------------------------------------------------------
# 候选池基础 star 门槛（主查询用；"新开源"窗口查询用各自更低的门槛）
MIN_STARS = int(os.getenv("MIN_STARS", "100"))

SEARCH_PER_PAGE = int(os.getenv("SEARCH_PER_PAGE", "100"))  # 单页上限 100
PAGES_PER_QUERY = int(os.getenv("PAGES_PER_QUERY", "1"))

# 周报各板块条数
TOP_MAIN = int(os.getenv("TOP_MAIN", "25"))       # 七日增速榜
TOP_NEW_FACES = int(os.getenv("TOP_NEW_FACES", "15"))  # 新上榜黑马
TOP_NEW_REPOS = int(os.getenv("TOP_NEW_REPOS", "15"))  # 新开源项目

# 新上榜黑板的最低总 star（过滤噪声）
NEW_FACE_MIN_STARS = int(os.getenv("NEW_FACE_MIN_STARS", "300"))

# "新开源" 板块的创建时间窗口（天）
NEW_REPO_DAYS = int(os.getenv("NEW_REPO_DAYS", "7"))

# 对比窗口（天）：计算 star 增量
WEEK_DAYS = int(os.getenv("WEEK_DAYS", "7"))

# ---------------------------------------------------------------------------
# 回访旧池（保证增速连续性）
# ---------------------------------------------------------------------------
# 上周快照中的项目本周逐个 GET /repos 刷新 star，即使它跌出某 topic
# 搜索前 100 也不会丢失增量数据。
REFETCH_ENABLED = os.getenv("REFETCH_ENABLED", "1") not in ("0", "false", "no")
REFETCH_MAX = int(os.getenv("REFETCH_MAX", "500"))          # 最多回访数
REFETCH_MIN_STARS = int(os.getenv("REFETCH_MIN_STARS", "150"))  # 低于此 star 不回访
REFETCH_SLEEP = float(os.getenv("REFETCH_SLEEP", "0.3"))    # 每次请求间隔秒

# 快照最多保留的项目数（按总 star 截断，控制文件体积）
SNAPSHOT_MAX_REPOS = int(os.getenv("SNAPSHOT_MAX_REPOS", "2000"))

# ---------------------------------------------------------------------------
# 谷歌趋势热词（发现层）
# ---------------------------------------------------------------------------
# Google Trends 官方 RSS 每日热搜 -> AI 相关热词 -> 转成 GitHub 搜索 query。
# 热词只作发现输入，不作评分信号；拉取失败自动降级，不影响主流程。
TRENDS_ENABLED = os.getenv("TRENDS_ENABLED", "1") not in ("0", "false", "no")
# Google Trends 不支持 geo=CN（400），默认用英语区+亚洲区
TRENDS_GEOS = os.getenv("TRENDS_GEOS", "US,GB,IN,JP")
TRENDS_MAX_QUERIES = int(os.getenv("TRENDS_MAX_QUERIES", "10"))

# 外部热词（手动注入）：逗号分隔，可填从抖音热榜/微博热搜等任意渠道看到的新词，
# 会与谷歌趋势热词走同一管道（转成 GitHub 搜索 query）。
EXTRA_KEYWORDS = [k.strip() for k in os.getenv("EXTRA_KEYWORDS", "").split(",") if k.strip()]

# ---------------------------------------------------------------------------
# AI 相关性过滤（把 topic:ai 混进来的非 AI 大库滤掉，如 UI 组件库/面试指南）
# ---------------------------------------------------------------------------
# 命中任一 topic 即视为 AI 相关（TOPICS 全集 + 常见变体）
AI_TOPICS: set[str] = set(TOPICS) | {
    "genai",
    "generative-ai",
    "chatbot",
    "chatbots",
    "copilot",
    "gpt",
    "llm-inference",
    "llm-training",
    "multi-agent",
    "autonomous-agents",
    "agent-framework",
    "agent-harness",
    "prompt-engineering",
    "prompt",
    "prompts",
    "vector-database",
    "embeddings",
    "openai",
    "anthropic",
    "claude",
    "gemini",
    "deepseek",
    "qwen",
    "ollama",
    "transformers",
    "nlp",
    "stable-diffusion",
    "diffusion",
    "text-to-image",
    "speech-to-text",
    "voice-ai",
    "computer-vision",
}

# 名字+描述兜底：无 AI topic 时用关键词匹配（单词边界，避免 "maintain" 误伤）
AI_TEXT_RE = re.compile(
    r"\b("
    r"ai|a\.i\.|artificial.intelligence|llms?|agent(s|ic)?|agentic|"
    r"gpt|chatgpt|openai|anthropic|claude|gemini|deepseek|llama|qwen|"
    r"mcp|model.context.protocol|rag|retrieval.augmented|"
    r"prompt|copilot|chatbot|genai|"
    r"inference|embedding|transformer|fine.tun|"
    r"大模型|人工智能|智能体|智能代理"
    r")\b",
    re.IGNORECASE,
)


def is_ai_relevant(full_name: str, description: str, topics: list[str]) -> bool:
    """判断一个仓库是否与 AI 相关。"""
    if set(topics or []) & AI_TOPICS:
        return True
    text = f"{full_name} {description or ''}"
    return bool(AI_TEXT_RE.search(text))


# ---------------------------------------------------------------------------
# 运行参数（环境变量）
# ---------------------------------------------------------------------------
def _now() -> datetime:
    return datetime.now(timezone.utc)


def days_ago_iso(days: int) -> str:
    """返回 days 天前的 ISO 日期（YYYY-MM-DD）。"""
    return (_now() - timedelta(days=days)).strftime("%Y-%m-%d")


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
