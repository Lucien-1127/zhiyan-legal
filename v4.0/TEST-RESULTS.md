# ZHIYAN LEGAL AGENT v4.0 — 測試結果記錄

> 每個任務完成後，記錄「測試命令 + 結果 + 驗收標準對應」。
> 離線／模擬測試明確標示，不得冒充正式環境驗收。
> 環境：Android ARM64（Python 3.14.10，`$PREFIX/tmp` 為暫存目錄）。

---

## T1 工作區系統＋CLI 子命令框架（`f9af8b3`）

### 測試命令

```bash
PYTHONPATH=src python3 -m pytest tests/test_workspace.py -v
```

### 結果：9 passed

| 驗收標準 | 對應測試 | 結果 |
|---|---|---|
| 1. init --dir 建立目錄清單 | `test_init_creates_directory_structure`、`test_init_reports_created_list` | PASS |
| 2. 重複 init 冪等（config checksum 不變） | `test_init_is_idempotent` | PASS |
| 3. switch 後 config 隨工作區變化 | `test_switch_changes_active_config`、`test_switch_unknown_raises`、`test_list_workspaces` | PASS |
| 4. git status 無 API key 檔案 | `test_credentials_not_in_workspace`、`test_gitignore_covers_sensitive_dirs`、`test_git_status_tracks_no_secrets` | PASS |

### CLI 手動 smoke test（實測輸出）

```bash
ZHIYAN_HOME=$TMPDIR/zhiyan-smoke PYTHONPATH=src python3 -m zhiyan_legal init --dir $TMPDIR/smoke-ws
# → created: [rules, skills, agents, memory, sessions, tasks, cases, data, config.toml, .gitignore]

# 重複 init → created: [], config_untouched: true（冪等）
# workspace list → 正確標記目前啟用（*）
# workspace switch ws2 + current → 正確切換
# legacy 查證鏈 --verify-law 仍 DELIVER（相容）
```

### 全庫回歸

```bash
PYTHONPATH=src python3 -m pytest tests/ -q \
  --ignore=tests/interfaces --ignore=tests/test_c54_validation.py \
  --ignore=tests/run_ablation_v8_committee.py \
  --ignore=tests/test_judgment_answer_citations.py
```

**446 passed, 3 failed, 10 skipped**（3 失敗為既有 `test_judgment_ops_assets.py` 的 Android `/usr/bin/env` 環境問題，與 T1 無關，未回歸新增）。

### 誠實標記

- T1 DoD 第 4 條「憑證獨立安全儲存」達成**分離 + 不入 git**（憑證不落工作區、`.gitignore` 防護敏感目錄）。
- 「安全**輸入**機制」（`getpass`/`keyring`、0600 權限、遮罩）屬 **T2 BYOK** 範圍，尚未實作。

---

## T2 BYOK 安全＋Provider 泛化（`dc803ba`）

### 測試命令

```bash
PYTHONPATH=src python3 -m pytest tests/providers/test_provider_generic.py tests/test_credentials.py -q
```

### 結果：21 passed

| 驗收標準 | 對應測試 | 結果 |
|---|---|---|
| 1. OPENAI_COMPAT_* → registry 出現 provider | `test_from_env_discovers_openai_compat`、`test_from_env_skips_openai_compat_without_base_url` | PASS |
| 2. Ollama 連本地模型 | `test_from_env_discovers_ollama_without_key`、`test_ollama_adapter_uses_native_chat_endpoint` + **實機端到端**（見下） | PASS |
| 3. API key 不出現 repr/log | `test_provider_config_repr_hides_api_key`、`test_mask_secret_*` | PASS |
| 4. fallback 鏈照常運作 | `test_generic_adapter_uses_its_own_endpoint` + 既有 `test_registry_falls_back_on_transient_*`（4 例全過） | PASS |

### Ollama 實機端到端（非模擬，真連線）

- `pkg install ollama`（0.40.21，14.5MB，aarch64 原生）
- `ollama serve`（127.0.0.1:11434，CPU 推理）
- `ollama pull qwen2.5:0.5b`（397MB）
- 經 `ProviderRegistry.from_env()` + `OllamaProviderAdapter` 走原生 `/api/chat`：

```
發現的 provider: ['ollama']
model: qwen2.5:0.5b, tokens_used: 35
content: 公然侮辱罪的構成要件之一是：…
```

**結論**：驗收標準 2 以「真實連線」通過（非 DEFERRED）。老闆確認暫不需 gemma 4 nano。

### CLI 手動 smoke test

```bash
zhiyan auth set openai --key sk-...   # 輸出遮罩 sk-s*************2345
zhiyan auth set openai_compat --base-url https://gw.example/v1 --key ...
zhiyan auth list                       # 遮罩顯示，原始 key 未洩漏
# credentials.toml 權限 = 0600（-rw-------）
```

### 全庫回歸

**467 passed, 3 failed, 10 skipped**（3 失敗為既有 `test_judgment_ops_assets.py` Android 環境問題，無新增回歸）。

### 誠實標記

- `ProviderRegistry.from_env()` 維持 **ZHIYAN-F-0010** 契約：只讀標準環境變數，不掃描 home profile。credentials.toml 是「明確呼叫」的 `zhiyan auth` 子命令寫入，非自動掃描。
- `openai_compat` 與 `ollama` 皆採「需明確設定 `*_BASE_URL` 才啟用」，避免 `from_env` 假設一個可能不存在的本地服務。

---

## T3 任務生命週期＋Agent Loop（`3ce31f1` + `5ef1c12`）　✅ PASS

### 測試命令

```bash
PYTHONPATH=src python3 -m pytest tests/test_task.py tests/test_agent_loop.py -q
```

### 結果：21 passed

| 驗收標準 | 對應測試 | 結果 |
|---|---|---|
| 1. 自然語言→多步驟→查證→交付 | `test_loop_multi_step_with_mock_tools`、`test_loop_real_verification_integration`、`test_end_to_end_llm_planning_to_delivery` | PASS（LLM 意圖理解補上） |
| 2. COMPLETED 需完成證據 | `test_completed_requires_evidence`、`test_loop_fails_when_no_evidence` | PASS |
| 3. 中斷可 resume | `test_resume_continues_from_pending_subtask`、`test_repository_resume_across_instances` | PASS |
| 4. 超步數停止 | `test_exceeded_step_limit`、`test_stop_on_step_limit`、`test_replan_exhausts_and_fails` | PASS（max_steps＋max_replans 保證不無限循環；重試/時間/費用移交 T5） |

### 端到端 smoke（真實多步驟查證）

```
查證刑法 310 + 309 → status: COMPLETED, step_count: 2
evidence_refs:
  - https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=C0000001&flno=310
  - https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=C0000001&flno=309
```

### 全庫回歸

**507 passed, 3 failed, 10 skipped**（3 失敗為既有 Android 環境問題，無新增回歸）。

### LLM 規劃補完（`5ef1c12`）

`tests/test_planner.py`：10 passed（意圖理解／重規劃／防注入／fail-closed／端到端整合）。

| 補完項 | 結果 |
|---|---|
| LLM 意圖理解（自然語言→plan） | PASS（`test_plan_parses_natural_language_to_subtasks` 等） |
| 重規劃（失敗→新 plan→完成） | PASS（`test_replan_after_failure_reaches_completion`） |
| 重規劃耗盡 fail-closed | PASS（`test_replan_exhausts_and_fails`） |
| 防提示詞注入 | PASS（`test_objective_with_injection_is_treated_as_data`） |
| 未知工具/壞 JSON fail-closed | PASS（3 測試） |

### 誠實標記

- T3 核心（意圖理解/規劃/執行/檢查/重規劃/閘門/交付/記錄/無進展停止/中斷恢復）完整。
- 「單一工具重試／時間／費用預算」的細化控制**移交 T5**（成本控制範疇）；
  不無限循環已由 max_steps + max_replans 保證。

---

## T4 記憶＋上下文壓縮（`9e2595f`）

### 測試命令

```bash
PYTHONPATH=src python3 -m pytest tests/test_memory.py -q
```

### 結果：9 passed

| 驗收標準 | 對應測試 | 結果 |
|---|---|---|
| 1. 重啟後恢復案件/任務狀態 | `test_memory_store_recovers_across_instances`、`test_snapshot_task_to_memory` | PASS |
| 2. 壓縮後目標/證據定位/授權仍在 | `test_compaction_keeps_objective_evidence_permissions`、`test_compaction_keeps_executed_tools_and_next_action` | PASS |
| 3. 原始證據原文不被摘要覆蓋 | `test_compaction_does_not_embed_evidence_text`、`test_compaction_preserves_evidence_in_source` | PASS |

### 整合 smoke（AgentLoop → 記憶快照 → 重啟恢復）

```
任務 COMPLETED → snapshot L3 + L2 案件記憶 → 新 MemoryStore 恢復成功
壓縮摘要 9 個關鍵欄位全保留（objective/permissions/evidence_locators/...）
```

### 全庫回歸

**497 passed, 3 failed, 10 skipped**（3 失敗為既有 Android 環境問題，無新增回歸）。

---

## T5 權限＋成本控制（`2371771`）

### 測試命令

```bash
PYTHONPATH=src python3 -m pytest tests/test_permissions.py -q
```

### 結果：16 passed

| 驗收標準 | 對應測試 | 結果 |
|---|---|---|
| 1. 超費用/步數/時間預算停止 | `test_budget_stops_on_cost/steps/time` | PASS |
| 2. 未授權外部寫入/交易阻擋 | `test_high_risk_tool_requires_permission`、`test_transaction_requires_permission`、`test_agent_loop_blocks_unauthorized_tool` | PASS |
| 3. 機敏資料遮蔽 | `test_redact_api_key/email/phone/id_card` | PASS |

### 整合驗證（AgentLoop 執行時生效）

- 未授權高風險工具 → `ToolCallStatus.BLOCKED` + `PermissionDecision.DENIED`
- 超預算 → `BLOCKED` + 具體超額原因（成本/步數/時間）

### 全庫回歸

**523 passed, 3 failed, 10 skipped**（3 失敗為既有 Android 環境問題，無新增回歸）。

---

## T6 MVP 端到端驗收（A–T 流程，離線）

### 測試命令

```bash
PYTHONPATH=src python3 scripts/verify_mvp.py
```

### 結果：26 步全 PASS（0 FAIL）

A–T 20 步 + 驗收標準 2（5 項狀態不遺失）+ 總結，全 PASS。驗收報告 `v4.0/acceptance.json`。

| 驗收標準 | 結果 |
|---|---|
| 1. A–T 每步記錄 PASS/FAIL，不跳過不偽造 | PASS（26 步逐一記錄） |
| 2. 不遺失目標/驗收條件/證據/進度/安全限制/授權 | PASS（5 項狀態不遺失全保留） |
| 3. 離線測試不冒充正式環境 | PASS（腳本標記「離線：mock LLM + 本地快照」） |

### 誠實標記（重要）

- **本驗收為「離線驗收」**：LLM 規劃用 mock ``complete``（未真連 LLM）；
  法規查證用**本地快照**（真實 ``verify_law``，非司法院即時 API）。
- **未驗證**：真 LLM 規劃（Ollama/雲端模型做自然語言→plan 的正式環境端到端）。
  此項為「後續可選驗證」，需 Ollama serve + 較大模型（qwen2.5:0.5b 對 JSON 規劃不穩定）。
- 版本號仍為 `3.8.0`（pyproject），v4.0 功能已完成但版本號未 bump（留待發布時處理）。

---

## 後續任務測試結果（待補）
