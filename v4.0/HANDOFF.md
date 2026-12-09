# ZHIYAN LEGAL AGENT v4.0 — HANDOFF（交接）

- 更新時間：2026-12-09
- 分支：`feat/v4.0-agent`
- 工作副本：`/storage/emulated/0/Download/zhiyan-clean/`（本地 git repo，未 push）

## 目前進度：v4.0 六任務全部完成

| 任務 | 狀態 | Commit |
|---|---|---|
| 前置：全面盤點（能力矩陣） | PASS | `13f9d0a` |
| 前置：修復 6 BUG | PASS | `13f59db` |
| 前置：SKILL.md sync 到 main@6bd9cb2 | PASS | `ac23f29` |
| 前置：端到端法律查證鏈 | PASS | `ae9aed9` |
| T1 工作區 + CLI 子命令 | PASS | `f9af8b3` |
| T2 BYOK + Provider 泛化 | PASS | `dc803ba` |
| T3 任務生命週期 + Agent Loop | PASS | `3ce31f1` + `5ef1c12` |
| T4 記憶 + 上下文壓縮 | PASS | `9e2595f` |
| T5 權限 + 成本控制 | PASS | `2371771` |
| T6 MVP 端到端驗收（A–T 離線） | PASS | `94af60f` |

## 核心交付物（新增）

- `application/verify_chain.py` — 端到端查證鏈（查證→驗證→綁定→閘門→交付）
- `workspace.py` + `workspace_cli.py` — 工作區 + `zhiyan init/workspace`
- `credentials.py` + `auth_cli.py` — BYOK 憑證（0600）+ `zhiyan auth`
- `providers/` — 泛化（openai_compat / ollama，維持 ZHIYAN-F-0010）
- `domain/task.py` + `application/task_repository.py` — 任務模型 + 狀態機 + 持久化
- `application/agent.py` — AgentLoop（多步驟 + 重規劃 + 權限/預算整合）
- `application/planner.py` — LLMPlanner（意圖理解 + 重規劃，防注入）
- `application/memory.py` + `compaction.py` — 記憶 L0–L4 + 壓縮
- `application/permissions.py` + `budget.py` — 權限 + 預算
- `scripts/verify_mvp.py` + `v4.0/acceptance.json` — A–T 驗收

## 測試結果（最近一次全庫）

```
523 passed, 3 failed, 10 skipped
（3 failed 皆為 test_judgment_ops_assets.py 的 Android 無 /usr/bin/env 環境問題，與 v4.0 修改無關）
```

## 剩餘事項（未做，誠實標記）

1. **真 LLM 規劃的正式環境驗收**（未做）：T6 為離線驗收（mock LLM 規劃 + 本地快照查證）。
   T2 已驗證 Ollama 實機連線（transport），但「真 LLM 做自然語言→plan」的端到端未驗證，
   需 Ollama serve + 較大模型（qwen2.5:0.5b 對 JSON 規劃不穩定）。
2. **版本號未 bump**：pyproject 仍 `3.8.0`，v4.0 功能已完成，留待發布時處理。
3. **未 push**：本地 commit 全在 `feat/v4.0-agent` 分支，未 push 到 GitHub。
4. **判決查證**：P0 只用法規查證（D-11），判決查證（mcp-taiwan-legal-db）未做。
5. **互動式 REPL**：`zhiyan agent` 互動模式（`/summary` 等斜線命令）未實現，
   目前以程式化 API（AgentLoop）驗證 A–T 本質。

## 關鍵限制（不可違反，見 GOAL.md 第 3 節）

- 不得放寬法律證據與交付閘門、不得虛構能力/測試結果、不得引入強制付費
- API Key 不入 git/日誌/提示詞；不得自行合併 main/發布/部署
- 未授權不得對外提交法律文件/交易

## 決策摘要（完整見 DECISIONS.md）

- D-9 git 策略：本地 init + feature 分支；D-10 P0 先修 BUG；D-11 P0 只用法規查證
- D-1 聯絡 email：l62665348@proton.me；D-2 授權維持 MIT

## 老闆 main 相關（獨立線，已收尾）

- PR #21（`review/prompt-persona-hardening-20261209`）：CI 已轉綠、mergeable clean，
  已標回 draft（`draft: true`），**未 merge**，待老闆人工驗收。
