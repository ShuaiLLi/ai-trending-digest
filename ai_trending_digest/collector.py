"""GitHub Search API 收集器。

使用 GitHub REST Search API 按主题/关键词收集 AI 相关项目。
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

# Search API 鉴权后 30 次/分钟；这里保守地在每次请求间留一点间隔。
SEARCH_RATE_SLEEP = 1.0


class GitHubAPIError(RuntimeError):
    def __init__(self, message: str, status: int = 0, body: str = ""):
        super().__init__(message)
        self.status = status
        self.body = body


def _request(url: str, token: str | None) -> Any:
    """发起一次 GET 请求并返回解析后的 JSON。带简单的重试。"""
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "ai-trending-digest",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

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
            # 403 可能是 rate limit / abuse detection -> 等待重试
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


def _build_queries() -> list[str]:
    """构造搜索 query 列表（不含排序与分页参数）。"""
    queries: list[str] = []
    min_stars = config.MIN_STARS

    # 按主题（热门整体）
    for topic in config.TOPICS:
        queries.append(f"topic:{topic} stars:>{min_stars}")

    # 关键词
    for kw in config.KEYWORDS:
        queries.append(f"{kw} stars:>{min_stars}")

    # 近期新建的高星项目（增长可能很快）
    since = config.recent_created_date()
    for topic in ("llm", "ai-agent", "mcp", "rag"):
        queries.append(f"topic:{topic} created:>{since} stars:>{max(50, min_stars // 2)}")

    return queries


def _search_repositories(query: str, token: str | None) -> list[dict]:
    """执行一次 search/repositories，返回 items 列表。"""
    params = {
        "q": query,
        "sort": "stars",
        "order": "desc",
        "per_page": str(config.SEARCH_PER_PAGE),
    }
    url = f"{GITHUB_API}/search/repositories?{urllib.parse.urlencode(params)}"
    data = _request(url, token)
    return data.get("items", [])


def _normalize(item: dict) -> dict:
    """从 search item 提取我们关心的字段。"""
    return {
        "full_name": item.get("full_name", ""),
        "name": item.get("name", ""),
        "html_url": item.get("html_url", ""),
        "description": item.get("description") or "",
        "language": item.get("language") or "未指定",
        "stars": item.get("stargazers_count", 0),
        "topics": item.get("topics", []) or [],
        "created_at": item.get("created_at", ""),
        "pushed_at": item.get("pushed_at", ""),
        "open_issues": item.get("open_issues_count", 0),
        "forks": item.get("forks_count", 0),
    }


def collect() -> list[dict]:
    """收集 AI 相关项目，去重后返回标准化列表。"""
    token = config.github_token()
    if not token:
        print("[warn] 未检测到 GITHUB_TOKEN / GH_TOKEN，将以匿名方式调用（配额极低，可能失败）。")

    queries = _build_queries()
    print(f"[info] 共 {len(queries)} 条搜索 query。")

    merged: dict[str, dict] = {}
    for i, q in enumerate(queries, 1):
        print(f"[info] ({i}/{len(queries)}) 搜索: {q}")
        try:
            items = _search_repositories(q, token)
        except GitHubAPIError as e:
            print(f"  [error] 搜索失败，跳过: {e} (body={e.body[:120]})")
            time.sleep(SEARCH_RATE_SLEEP)
            continue
        for item in items:
            norm = _normalize(item)
            if norm["full_name"]:
                # 保留首次出现的（已按 stars 排序），并合并来自多条 query 的命中
                merged.setdefault(norm["full_name"], norm)
        time.sleep(SEARCH_RATE_SLEEP)

    print(f"[info] 去重后候选项目数: {len(merged)}")
    return list(merged.values())
