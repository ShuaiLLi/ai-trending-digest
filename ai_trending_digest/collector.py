"""GitHub Search API 收集器。

策略（目标是「发现新兴项目」而非「大项目排行」）：
1. 宽撒网：多 topic 变体 + 关键词 + 按创建时间的低门槛窗口查询
   （新项目往往还没打 topic，所以名字/描述关键词也要搜）。
2. 逐仓库回访上周快照成员（见 refetch），保证增速连续性。
3. AI 相关性过滤，滤掉 topic:ai 混入的非 AI 大库。

纯标准库实现（urllib），无外部依赖。
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from . import config

GITHUB_API = "https://api.github.com"

# Search API 鉴权后限制 30 次/分钟；2.2s 间隔 ≈ 27 次/分钟，留出余量。
SEARCH_RATE_SLEEP = 2.2


class GitHubAPIError(RuntimeError):
    def __init__(self, message: str, status: int = 0, body: str = ""):
        super().__init__(message)
        self.status = status
        self.body = body


def _headers(token: str | None) -> dict:
    h = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "ai-trending-digest",
    }
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _request(url: str, token: str | None) -> Any:
    """发起一次 GET 请求并返回解析后的 JSON。带限流退避重试。"""
    headers = _headers(token)
    last_err: Exception | None = None
    for attempt in range(3):
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read().decode("utf-8", errors="replace")
            except Exception:
                pass
            if e.code in (403, 429) and attempt < 2:
                wait = 2 ** attempt * 5
                print(f"  [warn] {e.code} 触发限流，等待 {wait}s 后重试：{body[:120]}")
                time.sleep(wait)
                last_err = GitHubAPIError(f"HTTP {e.code}", e.code, body)
                continue
            raise GitHubAPIError(f"HTTP {e.code}: {body[:200]}", e.code, body)
        except urllib.error.URLError as e:
            last_err = e
            if attempt < 2:
                time.sleep(2 ** attempt * 3)
                continue
            raise GitHubAPIError(f"网络错误: {e}")
    raise last_err or GitHubAPIError("未知错误")


def _build_queries(trend_terms: list[str], extra_keywords: list[str]) -> list[tuple[str, str | None]]:
    """构造全部搜索 query，返回 [(query, 来源标记)]；主查询来源为 None。"""
    queries: list[tuple[str, str | None]] = []
    min_stars = config.MIN_STARS

    # 1. 按主题（覆盖单复数/同义变体）
    for topic in config.TOPICS:
        queries.append((f"topic:{topic} stars:>{min_stars}", None))

    # 2. 关键词
    for kw in config.KEYWORDS:
        queries.append((f"{kw} stars:>{min_stars}", None))

    # 3. 按创建时间窗口抓"新开源"项目（低 star 门槛）
    for days, floor in config.YOUNG_TOPIC_WINDOWS:
        since = config.days_ago_iso(days)
        for topic in config.YOUNG_TOPICS:
            queries.append((f"topic:{topic} created:>{since} stars:>{floor}", None))

    days, floor = config.YOUNG_KEYWORD_WINDOW
    since = config.days_ago_iso(days)
    for kw in config.YOUNG_KEYWORDS:
        queries.append((f"{kw} created:>{since} stars:>{floor}", None))

    # 4. 谷歌趋势热词 / 外部热词（发现层）：转成 GitHub 搜索
    for term, tag in [(t, f"趋势:{t}") for t in trend_terms] + [
        (k, f"热词:{k}") for k in extra_keywords
    ]:
        queries.append((f'"{term}" stars:>{min_stars // 2}', tag))

    return queries


def _search_repositories(query: str, token: str | None) -> list[dict]:
    """执行一次 search/repositories（可分页），返回 items 列表。"""
    items: list[dict] = []
    for page in range(1, config.PAGES_PER_QUERY + 1):
        params = {
            "q": query,
            "sort": "stars",
            "order": "desc",
            "per_page": str(config.SEARCH_PER_PAGE),
            "page": str(page),
        }
        url = f"{GITHUB_API}/search/repositories?{urllib.parse.urlencode(params)}"
        try:
            data = _request(url, token)
        except GitHubAPIError as e:
            print(f"  [error] 搜索失败（已跳过）: {e}")
            return items
        page_items = data.get("items", [])
        items.extend(page_items)
        if len(page_items) < config.SEARCH_PER_PAGE:
            break
        if page < config.PAGES_PER_QUERY:
            time.sleep(SEARCH_RATE_SLEEP)
    return items


def _normalize(item: dict) -> dict:
    """从 search item 提取我们关心的字段。"""
    return {
        "full_name": item.get("full_name", ""),
        "html_url": item.get("html_url", ""),
        "description": item.get("description") or "",
        "language": item.get("language") or "未指定",
        "stars": item.get("stargazers_count", 0),
        "topics": item.get("topics", []) or [],
        "created_at": item.get("created_at", ""),
        "pushed_at": item.get("pushed_at", ""),
    }


def collect(trend_terms: list[str] | None = None, extra_keywords: list[str] | None = None) -> tuple[list[dict], dict]:
    """收集 AI 相关项目，去重 + AI 相关性过滤后返回 (列表, 统计)。

    trend_terms / extra_keywords：来自谷歌趋势或手动注入的热词，
    只命中它们的项目会带上 via_trend 标记。
    """
    token = config.github_token()
    if not token:
        print("[warn] 未检测到 GITHUB_TOKEN / GH_TOKEN，将以匿名方式调用（配额极低，可能失败）。")

    trend_terms = trend_terms or []
    extra_keywords = extra_keywords or []
    queries = _build_queries(trend_terms, extra_keywords)
    print(f"[info] 共 {len(queries)} 条搜索 query（每页 {config.SEARCH_PER_PAGE} 条，"
          f"其中趋势/热词 {len(trend_terms) + len(extra_keywords)} 条）。")

    merged: dict[str, dict] = {}
    sources: dict[str, str] = {}
    for i, (q, tag) in enumerate(queries, 1):
        print(f"[info] ({i}/{len(queries)}) 搜索: {q}")
        for item in _search_repositories(q, token):
            norm = _normalize(item)
            if norm["full_name"]:
                merged.setdefault(norm["full_name"], norm)
                if tag:
                    sources.setdefault(norm["full_name"], tag)
        time.sleep(SEARCH_RATE_SLEEP)

    total = len(merged)
    # AI 相关性过滤
    filtered = {
        name: r
        for name, r in merged.items()
        if config.is_ai_relevant(name, r["description"], r["topics"])
    }
    # 附加趋势来源标记
    for name in filtered:
        filtered[name]["via_trend"] = sources.get(name)

    trend_hits = sum(1 for r in filtered.values() if r.get("via_trend"))
    stats = {
        "queries": len(queries),
        "candidates": total,
        "after_filter": len(filtered),
        "trend_hits": trend_hits,
    }
    print(f"[info] 去重后候选 {total} 个，AI 相关性过滤后 {len(filtered)} 个（滤掉 {total - len(filtered)} 个）；"
          f"经趋势/热词发现的 {trend_hits} 个。")
    return list(filtered.values()), stats


def refetch_previous_pool(
    previous: dict[str, Any] | None, token: str | None
) -> tuple[dict[str, dict], int]:
    """逐个回访上周快照中的项目，刷新 star 等字段。

    返回 (full_name -> 最新数据, 实际回访数)。404（改名/删除）的仓库会被跳过。
    """
    if not previous or not config.REFETCH_ENABLED:
        return {}, 0

    # 按 star 降序挑前 REFETCH_MAX 个回访（控制请求量）
    names = sorted(
        (n for n, v in previous.items() if v.get("stars", 0) >= config.REFETCH_MIN_STARS),
        key=lambda n: previous[n].get("stars", 0),
        reverse=True,
    )[: config.REFETCH_MAX]

    refreshed: dict[str, dict] = {}
    for i, name in enumerate(names, 1):
        try:
            data = _request(f"{GITHUB_API}/repos/{name}", token)
        except GitHubAPIError as e:
            print(f"  [warn] 回访 {name} 失败: {e}")
            time.sleep(config.REFETCH_SLEEP)
            continue
        refreshed[name] = _normalize(data)
        if i % 50 == 0:
            print(f"[info] 回访进度 {i}/{len(names)}")
        time.sleep(config.REFETCH_SLEEP)

    print(f"[info] 回访完成：{len(refreshed)}/{len(names)} 个成功刷新。")
    return refreshed, len(refreshed)
