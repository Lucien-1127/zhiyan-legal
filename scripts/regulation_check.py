#!/usr/bin/env python3
"""
regulation_check.py — 法規異動每日排程腳本

模式（互斥）：
    預設（無參數）  每日查核：sync_index + check_all（同步索引並寫入比對紀錄）
    --status        純查詢：只讀取本機狀態與近期異動，不同步索引、不寫入持久化資料
    --report        報告：讀取近 7 日異動紀錄（唯讀，不寫入）

回傳值：
    0 = 全部無異動
    1 = 有異動
    2 = 錯誤

可從 Hermes cron job 呼叫：
    python3 ~/zhiyan-legal/scripts/regulation_check.py
"""

import argparse
import os
import sys

# 加入專案路徑
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PROJECT_DIR, "src"))

from zhiyan_legal.regulation_tracker import RegulationTracker


def _report_changes(changes) -> int:
    if not changes:
        print("[法規異動] ✓ 近 7 日無異動紀錄")
        return 0
    print(f"[法規異動] ⚠ 近 7 日 {len(changes)} 筆異動：")
    for r in changes:
        name = r.get("name", r.get("pcode"))
        old_v = r.get("old_version", "")
        new_v = r.get("new_version", "")
        print(f"  ⚠ {name}  v{old_v} → v{new_v}")
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="法規異動每日排程腳本")
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--status",
        action="store_true",
        help="純查詢：只讀取本機狀態與近期異動，不同步索引、不寫入持久化資料",
    )
    group.add_argument(
        "--report",
        action="store_true",
        help="產出近期異動報告（讀取本機紀錄，唯讀不寫入）",
    )
    args = parser.parse_args()

    tracker = RegulationTracker()

    # ── 純查詢：status_summary / get_recent_changes 皆為唯讀，不寫入 ──
    if args.status:
        summary = tracker.status_summary()
        print(
            f"[法規異動狀態] 追蹤 {summary['total_tracked']} 部，"
            f"近 7 日異動 {summary['changed_recent_7d']} 部，"
            f"索引 {summary['index_size']} 筆，"
            f"上次同步 {summary.get('last_sync') or '（尚未同步）'}"
        )
        return 0

    if args.report:
        changes = tracker.get_recent_changes(days=7)
        return _report_changes(changes)

    # ── 預設：每日查核（同步索引 + 比對，會寫入持久化資料）──
    tracker.sync_index(force=False)
    results = tracker.check_all()

    changed = [r for r in results if r.get("changed")]
    errors = [r for r in results if r.get("status") == "error"]

    if errors:
        print(f"[法規異動] 錯誤 ({len(errors)} 部)：")
        for r in errors:
            print(f"  ❌ {r['name']}: {r.get('error')}")
        return 2

    if changed:
        print(f"[法規異動] ⚠ 發現 {len(changed)} 部法規異動！")
        for r in changed:
            print(f"  ⚠ {r['name']}  v{r['old_version']} → v{r['new_version']}")
            meta = tracker.law_meta(r["pcode"])
            if meta:
                print(
                    f"     全國法規資料庫："
                    f"https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode={r['pcode']}"
                )
        return 1

    print(f"[法規異動] ✓ 全部無異動（{len(results)} 部）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
