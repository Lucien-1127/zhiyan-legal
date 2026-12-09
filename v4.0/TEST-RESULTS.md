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

## 後續任務測試結果（待補）
