"""趋势热词发现：Google Trends 官方 RSS（无需鉴权、无需第三方库）。

用途：把突发的 AI 相关搜索热词转成 GitHub 搜索 query，作为「发现层」——
静态 topic/关键词词表覆盖不到的新概念，可能先在搜索趋势上冒头。

设计约束：
- 热词只作为搜索输入，不作为项目评分信号（搜索量≠项目质量，噪声太大）。
- 全链路优雅降级：网络失败/格式变化/空结果都只打警告，不影响周报主流程。
- GitHub Actions（海外节点）可直连；本地在大陆网络时设 HTTPS_PROXY 即可。
- Google Trends 不支持 geo=CN（返回 400），默认用 US/GB/IN/JP。
"""

from __future__ import annotations

import re
import time
import urllib.request
import xml.etree.ElementTree as ET

from . import config

RSS_URL = "https://trends.google.com/trending/rss?geo={geo}"
NS = {"ht": "https://trends.google.com/trending/rss"}

_TRAFFIC_RE = re.compile(r"([\d,]+)")


def _traffic_to_int(s: str | None) -> int:
    m = _TRAFFIC_RE.search(s or "")
    return int(m.group(1).replace(",", "")) if m else 0


def _clean_term(raw: str) -> str | None:
    term = (raw or "").strip().strip('"').lower()
    if not (3 <= len(term) <= 80):
        return None
    if "\n" in term or "http" in term:
        return None
    return term


def fetch_geo(geo: str, timeout: int = 20) -> list[dict]:
    """拉取一个地区的每日热搜 RSS，返回 [{term, traffic, news_titles}]。失败返回空。"""
    url = RSS_URL.format(geo=geo)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ai-trending-digest"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read()
        root = ET.fromstring(data)
        out = []
        for item in root.iter("item"):
            title = _clean_term(item.findtext("title") or "")
            if not title:
                continue
            news_titles = [
                (ni.findtext("ht:news_item_title", namespaces=NS) or "")
                for ni in item.findall("ht:news_item", NS)
            ]
            out.append({
                "term": title,
                "traffic": _traffic_to_int(item.findtext("ht:approx_traffic", namespaces=NS)),
                "news_titles": news_titles,
            })
        return out
    except Exception as e:  # 网络失败/格式变化一律降级
        print(f"[warn] Google Trends({geo}) 拉取失败，跳过: {e}")
        return []


def _ai_related(term: str, news_titles: list[str]) -> bool:
    """词本身或其关联新闻命中 AI 关键词即认为相关。"""
    if config.AI_TEXT_RE.search(term):
        return True
    return any(config.AI_TEXT_RE.search(t or "") for t in news_titles)


def _is_redundant(term: str) -> bool:
    """与已有 topic/关键词重复的热词没有新增覆盖价值。"""
    if term in {t.lower() for t in config.TOPICS}:
        return True
    return term in {k.lower() for k in config.KEYWORDS}


def fetch_ai_trend_terms() -> list[tuple[str, int]]:
    """拉取各地区热搜并筛选出 AI 相关热词，按搜索热度降序。"""
    geos = [g.strip().upper() for g in config.TRENDS_GEOS.split(",") if g.strip()]
    seen: dict[str, int] = {}
    for geo in geos:
        for item in fetch_geo(geo):
            term = item["term"]
            if not _ai_related(term, item["news_titles"]):
                continue
            if _is_redundant(term):
                continue
            seen[term] = max(seen.get(term, 0), item["traffic"])
        time.sleep(0.5)  # 地区之间留间隔

    terms = sorted(seen.items(), key=lambda kv: kv[1], reverse=True)
    terms = terms[: config.TRENDS_MAX_QUERIES]
    if terms:
        print(f"[info] 谷歌趋势 AI 热词 {len(terms)} 个: {[t for t, _ in terms]}")
    else:
        print("[info] 谷歌趋势本期无可用 AI 热词（不影响主流程）。")
    return terms
