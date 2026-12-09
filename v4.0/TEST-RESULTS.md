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

## 後續任務測試結果（待補）
