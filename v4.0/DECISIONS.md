# ZHIYAN LEGAL AGENT v4.0 — DECISIONS

> 記錄已確認的決策，避免重複討論。更新時加日期與原因。

## 2026-12-09

| # | 決策 | 原因／備註 |
|---|---|---|
| D-1 | 聯絡 email 統一為 `l62665348@proton.me` | 老闆指定；取代舊 `Lucien127@proton.me` 與 `ysga1127@gmail.com`；`protom.me` 為筆誤 |
| D-2 | 授權維持 MIT，補強版權聲明＋聯絡資訊 | 老闆指定「補強版權聲明＋聯絡資訊，維持 MIT」 |
| D-3 | 查證入口（retriever）放 `application/` 層 | 架構守衛 Rule E：頂層不得 import tools/pipeline/verification |
| D-4 | 查證入口 fail-closed | 工具不可用／逾時／壞格式 → status 非 AVAILABLE、evidence 空，不偽造成功 |
| D-5 | dry-run 與 verify 明確區分 | dry-run 只組 prompt；`--verify-law/--verify-judgment` 實際查證回 Evidence |
| D-6 | 本地工作副本為 tarball 下載（非 git repo） | 開發基準以 GitHub main@7120c43 為準；git 操作受 OpenCode 權限層限制 |
| D-7 | 版本現為 3.8.0；v4.0 為轉型目標版本 | 轉型完成前不 bump 正式版本號 |
| D-8 | 不自評代替獨立驗證 | 審查、測試、驗收均需標記來源與獨立性 |

## 待決（盤點後再定）

- ~~開發分支策略~~ → 已定 D-9
- ~~v4.0 是否拆分為多個可合併的小 PR~~ → 已定 D-9
- 收斂重複架構（7 處）的執行時機與方式

## 2026-12-09（盤點後決策）

| # | 決策 | 原因／備註 |
|---|---|---|
| D-9 | Git 策略：本地 init git + v4.0 feature 分支；先前未合併修改（查證入口 retriever、email 更新）作為第一個 commit | 老闆指定；基準 main@7120c43 |
| D-10 | P0 優先序：先修 6 個 BUG，再衝 P0 新功能 | 老闆指定「先修 BUG 再衝新功能」 |
| D-11 | P0 法律工具範圍：只用法規查證（真實離線資料），判決查證 P1 再補 | 老闆指定；mcp-taiwan-legal-db 未安裝 |
| D-12 | 6 個 BUG 清單（盤點確認）：B1 `get_recent_changes` cutoff 覆寫、B2 `docker/api_server.py` ZhiyanRunner 不存在、B3 `debate_engine` pass stub、B4 `--model` 死參數、B5 `judicial_api` 8→4 工具、B6 `graphrag` HyDE TODO | 見 CAPABILITY-MATRIX.md |
