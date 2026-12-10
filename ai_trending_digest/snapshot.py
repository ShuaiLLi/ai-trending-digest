"""快照管理：保存/加载每周 star 快照，用于计算 7 天 star 增量。

快照文件存于 data/snapshots/ 目录，命名为 snapshot-YYYY-MM-DD.json。
内容：{"snapshot_at": ISO, "repos": {full_name: {"stars", "created_at", ...}}}
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any

from . import config


def _today_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _list_snapshots() -> list[str]:
    d = config.snapshot_dir()
    if not os.path.isdir(d):
        return []
    return sorted(
        f for f in os.listdir(d)
        if f.startswith("snapshot-") and f.endswith(".json")
    )


def load_previous_snapshot(today: str | None = None) -> dict[str, Any] | None:
    """加载最近一次（且不是今天）的快照，返回其 repos 映射；无则返回 None。"""
    today = today or _today_str()
    files = _list_snapshots()
    # 从新到旧找第一个非今天的
    for fname in reversed(files):
        if fname == f"snapshot-{today}.json":
            continue
        path = os.path.join(config.snapshot_dir(), fname)
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            return data.get("repos", {})
        except (OSError, json.JSONDecodeError) as e:
            print(f"[warn] 读取快照 {fname} 失败: {e}")
            continue
    return None


def save_snapshot(repos: list[dict]) -> str:
    """保存今天的快照（按 star 截断到 SNAPSHOT_MAX_REPOS），返回写入路径。"""
    d = config.snapshot_dir()
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, f"snapshot-{_today_str()}.json")

    trimmed = sorted(repos, key=lambda r: r["stars"], reverse=True)[: config.SNAPSHOT_MAX_REPOS]
    payload = {
        "snapshot_at": datetime.now(timezone.utc).isoformat(),
        "repos": {
            r["full_name"]: {
                "stars": r["stars"],
                "language": r.get("language"),
                "created_at": r.get("created_at"),
                "pushed_at": r.get("pushed_at"),
            }
            for r in trimmed
        },
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"[info] 快照已保存: {path}（{len(trimmed)} 个项目，超出部分按 star 截断）")
    return path


def compute_deltas(repos: list[dict], previous: dict[str, Any] | None) -> list[dict]:
    """为每个 repo 计算并写入 star_delta（None=上周不在池中，是新面孔）。"""
    for r in repos:
        if previous and r["full_name"] in previous:
            r["star_delta"] = r["stars"] - previous[r["full_name"]].get("stars", r["stars"])
        else:
            r["star_delta"] = None
    return repos
