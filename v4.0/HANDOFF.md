# ZHIYAN LEGAL AGENT v4.0 — HANDOFF（交接）

- 更新時間：2026-12-09
- 分支：`feat/v4.0-agent`
- 工作副本：`/storage/emulated/0/Download/zhiyan-clean/`（本地 git repo，未 push）

## 目前進度

### 已完成
1. **第一階段：全面盤點**（4 個探索代理並行，讀實際程式碼）→ `v4.0/CAPABILITY-MATRIX.md` + Obsidian 盤點報告
2. **git 初始化**：本地 init + 初始 commit `13f9d0a`（main@7120c43 基準 + 先前修改）→ feature 分支 `feat/v4.0-agent`
3. **修復 6 個 BUG**（commit `13f59db`）：
   - B1 `get_recent_changes` cutoff 覆寫（近 N 天異動恒空）
   - B2 `docker/api_server.py` 改用 `ZhiyanApplicationEngine`
   - B3 `debate_engine` pass → NotImplementedError
   - B4 model 覆寫貫穿 provider 邊界（`--model` 死參數修復）
   - B5 `judicial_api` docstring 誠實化（8→4 工具）
   - B6 `graphrag` HyDE TODO → NotImplementedError
   - 新增 `tests/test_bugfix_regression.py`（4 個回歸測試）

### Commit 歷史
```
13f59db fix: 修復 v4.0 盤點發現的 6 個 BUG
13f9d0a chore: baseline zhiyan-legal v3.8.0 (main@7120c43) + local verification entry & contact email updates
```

## 測試結果（最近一次）

```
430 passed, 3 failed（皆為 test_judgment_ops_assets.py 的 Android 無 /usr/bin/env 環境問題，與修改無關）
+ tests/test_bugfix_regression.py 4 passed
```

## 下一步（P0 最小垂直切片）

依 `v4.0/GOAL.md` 與 `v4.0/TASKS.md`，BUG 修復後進入 P0 新功能。建議順序：

1. **CLI 子命令框架**（zhiyan init/auth/config/workspace/…）— 現僅 flag，改 subparser
2. **工作區系統**（建立/切換/隔離/冪等）— 從零
3. **BYOK 安全儲存 + Provider 泛化**（Ollama/任意 OpenAI-compatible + keyring）— 4 家已有需泛化
4. 任務生命週期資料模型 → 5. Agent Loop → 6. 端到端檢索串接 → 7. 上下文壓縮/記憶 → 8. MVP 端到端驗證

## 關鍵限制（不可違反，見 GOAL.md 第 3 節）

- 不得放寬法律證據與交付閘門、不得虛構能力/測試結果、不得引入強制付費
- API Key 不入 git/日誌/提示詞；不得自行合併 main/發布/部署
- 未授權不得對外提交法律文件/交易

## 未驗證項目

- 判決查證（mcp-taiwan-legal-db 未裝）— P0 只用法規查證（D-11）
- model 覆寫的「真實 provider 連線」未驗證（僅 mock 測試）
- 正式環境（司法院 API、遠端 Qdrant）未驗收

## 決策摘要（完整見 DECISIONS.md）

- D-9 git 策略：本地 init + feature 分支
- D-10 P0 優先序：先修 BUG 再衝新功能
- D-11 P0 法律工具：只用法規查證
- D-1 聯絡 email：l62665348@proton.me；D-2 授權維持 MIT
