# ZHIYAN LEGAL AGENT v4.0 — ROADMAP（任務契約）

- 建立日期：2026-12-09
- 分支：`feat/v4.0-agent`
- 基準：main@6bd9cb2（SKILL.md 已 sync）＋本地實作

> 每個任務定義「目標／完成標準（DoD）／驗收標準（可測試）／交付物」。
> 「何時完成」以 **DoD 全數滿足** 為準，不以日期虛構進度。
> 完成狀態：PASS / FAIL / PARTIAL / BLOCKED / NOT_RUN / DEFERRED / INCONCLUSIVE

---

## 已完成（P0 前置）

| 任務 | 狀態 | Commit |
|---|---|---|
| 全面盤點（能力矩陣） | PASS | `13f9d0a` |
| 修復 6 個 BUG | PASS | `13f59db` |
| SKILL.md sync 到 main@6bd9cb2 | PASS | `ac23f29` |
| 端到端法律查證鏈 | PASS | `ae9aed9` |
| T1 工作區系統＋CLI 子命令框架 | PASS | `f9af8b3` |
| T2 BYOK 安全＋Provider 泛化 | PASS | `dc803ba` |
| T3 任務生命週期＋Agent Loop | PASS | `3ce31f1` + `5ef1c12` |
| T4 記憶＋上下文壓縮 | PASS | `9e2595f` |
| T5 權限＋成本控制 | PASS | `2371771` |
| T6 MVP 端到端驗收 | PASS | `scripts/verify_mvp.py` |

---

## 任務 T1：工作區系統 ＋ CLI 子命令框架　✅ PASS（`f9af8b3`）

**目標**：陌生使用者可 `zhiyan init` 建立個人工作區，重複執行冪等，多工作區隔離。

**完成標準（DoD）**：
- `zhiyan init`／`zhiyan workspace` 等子命令存在（argparse subparser，維持舊 `zhiyan-legal <query> --dry-run` 相容）
- 工作區目錄結構（workspace/config.toml/rules/skills/agents/memory/sessions/tasks/cases/data/…）依盤點去重建立
- 冪等：重複 `init` 不覆蓋既有使用者資料
- 憑證（API key）獨立安全儲存，**不落工作區、不入 git**

**驗收標準（可測試）**：
1. `zhiyan init --dir <空目錄>` 乾淨目錄執行成功，回傳建立的目錄清單
2. 對同一目錄重複 `init`，既有 config.toml 內容不變（checksum 相等）
3. `zhiyan workspace list/switch` 切換後，讀取的 config 隨工作區變化
4. `git status` 在 init 後無 API key 相關檔案被追蹤

**交付物**：`src/zhiyan_legal/workspace.py`、CLI subparser 架構、`tests/test_workspace.py`

---

## 任務 T2：BYOK 安全 ＋ Provider 泛化　✅ PASS（`dc803ba`）

**目標**：支援 Ollama、任意 OpenAI-compatible endpoint、本地模型；API key 安全輸入不入 git。

**完成標準（DoD）**：
- ProviderRegistry 支援「任意 base_url 的 OpenAI-compatible」與「Ollama」來源
- API key 以 getpass/keyring 安全輸入，`repr=False` 遮罩，不入日誌/提示詞/摘要
- 未實作或未測試的供應商**不得顯示為已支援**

**驗收標準（可測試）**：
1. 設定 `OPENAI_COMPAT_BASE_URL`＋`OPENAI_COMPAT_API_KEY` 後，registry 出現該 provider（單元測試）
2. 設定 Ollama 後可連本地模型（若環境可裝；否則標 DEFERRED＋理由）
3. 測試：API key 不出現在任何 repr/log 輸出（斷言）
4. 測試：provider 泛化 fallback 鏈照常運作

**交付物**：`providers/registry.py` 泛化、`tests/providers/test_provider_generic.py`

---

## 任務 T3：任務生命週期 ＋ Agent Loop（最高難度）　✅ PASS（`3ce31f1` + `5ef1c12`）

> **已完成**：Task 模型＋狀態機、AgentLoop 骨架、工具執行記錄、max_steps 停止、
> 中斷 resume、規則式規劃（結構化目標→plan）、真實法規查證 integration、
> LLM 意圖理解（自然語言→plan）、重規劃（`5ef1c12`）。
> **移交 T5**：單一工具重試／時間／費用預算的細化控制（T5 成本控制範疇）。

**目標**：從「單次問答」升級為「多步驟自主代理」：規劃→工具→檢查→重規劃→交付，中斷可恢復。

**完成標準（DoD）**：
- Task 持久化模型（task_id/objective/deliverables/constraints/permissions/plan/subtasks/evidence_refs/execution_history/blockers/status/next_action）
- 狀態機 PENDING→PLANNING→RUNNING→PAUSED→BLOCKED→REVIEWING→VERIFYING→COMPLETED/FAILED/CANCELLED
- Agent Loop：意圖理解→規劃→工具選擇→執行→檢查→重規劃→閘門→交付
- 每次工具呼叫記錄 tool_id/task_id/execution_id/輸入輸出摘要/狀態/權限判定/時間/證據定位/錯誤副作用
- 無進展停止（最大步數/重試/時間/費用預算）

**驗收標準（可測試）**：
1. 輸入自然語言法律任務 → 自主多步驟 → 查證 → 交付（integration 測試）
2. COMPLETED 必須有實際完成證據（無證據不得標 COMPLETED）
3. 中斷（模擬）後可 resume 恢復進度
4. 超步數/重試限制自動停止，不無限循環

**交付物**：`application/agent.py`（或 runtime）、`domain/task.py`、`tests/test_agent_loop.py`

---

## 任務 T4：記憶 ＋ 上下文壓縮　✅ PASS（`9e2595f`）

**目標**：持久化記憶（L0–L4），重啟後恢復；上下文壓縮不遺失關鍵資訊。

**完成標準（DoD）**：
- 記憶分層 L0（安全/權限）／L1（偏好）／L2（工作區案件）／L3（任務進度）／L4（對話）
- 壓縮保留：目標、驗收條件、授權/禁止、鎖定決策、已查證證據定位、已執行工具、失敗/阻塞、下一步
- 原始案件文件/引註/證據**不被摘要取代**
- 記憶欄位：來源/建立時間/更新時間/範圍/版本/敏感度/授權狀態
- 不把模型推論當已驗證事實寫入記憶

**驗收標準（可測試）**：
1. 重啟後恢復持久化案件與任務狀態（integration 測試）
2. 壓縮後，目標/證據定位/授權仍在（斷言）
3. 原始證據原文不被摘要覆蓋（斷言）

**交付物**：`application/memory.py`、`application/compaction.py`、`tests/test_memory.py`

---

## 任務 T5：權限 ＋ 成本控制　✅ PASS（`2371771`）

**目標**：工具權限檢查、免費額度/步數/時間預算、機敏遮蔽、高風險阻擋。

**完成標準（DoD）**：
- 工具註冊含：名稱/描述/輸入輸出 schema/所需權限/副作用/逾時/成本/可用狀態
- 免費額度耗盡 → 停止或已核准備援
- 高風險行為（寫外部、交易、通知）需授權，未授權阻擋
- 稽核紀錄可追溯

**驗收標準（可測試）**：
1. 超費用/步數/時間預算自動停止（單元測試）
2. 未授權外部寫入/交易被阻擋（測試）
3. 機敏資料（API key、個資）在輸出遮蔽（斷言）

**交付物**：`application/permissions.py`、`application/budget.py`、`tests/test_permissions.py`

---

## 任務 T6：MVP 端到端驗收（A–T 流程）　✅ PASS（離線驗收，`scripts/verify_mvp.py`）

**目標**：乾淨環境跑通完整 A–T 流程，任務不遺失關鍵狀態。

**完成標準（DoD）**：
- A 安裝 → B 首次啟動 → C 選供應商 → D 設 API/本地 → E 建工作區 → F 環境檢查 → G 進 Agent → H 自然語言任務 → I 建目標計畫 → J 實際查證 → K 結構化 Evidence → L 過閘門 → M 保存 → N /summary → O /compact → P /new → Q 切換模型 → R 關閉 → S 重啟 → T 恢復繼續

**驗收標準（可測試）**：
1. A–T 每步記錄 PASS/FAIL，不得跳過或偽造
2. 流程中不遺失：目標、驗收條件、證據、進度、安全限制、授權
3. 離線測試**不得冒充正式環境驗收**（標明）

**交付物**：`v4.0/TEST-RESULTS.md`、驗收腳本

---

## 依賴關係

```
T1（工作區+CLI）→ T2（BYOK+Provider）→ T3（Agent Loop）→ T6（MVP 驗收）
                                          ↘ T4（記憶）
                                          ↘ T5（權限成本）
```

- T1、T2 是地基（可部分並行）
- T3 依賴 T1（工作區）與 T2（Provider）與端到端查證鏈（已完成）
- T4、T5 可與 T3 部分並行
- T6 是最終整合驗收

## 進度追蹤

每完成一個任務，更新本檔狀態 + `TEST-RESULTS.md` 記錄測試命令與結果。
上下文接近耗盡時更新 `HANDOFF.md`。
