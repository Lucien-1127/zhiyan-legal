# Zhiyan Legal v4.0 — 安裝測試指南

在電腦上安裝並測試 Zhiyan Legal v4.0（自主執行、可查證的法律代理）。

## 需求

- Python 3.10 或以上
- 網路（首次安裝需下載依賴）

## 安裝

### 方式 A：pip 直接安裝（最快）

```bash
pip install "git+https://github.com/Lucien-1127/zhiyan-legal.git@feat/v4.0-agent"
```

### 方式 B：clone + 虛擬環境（推薦，乾淨隔離）

```bash
git clone https://github.com/Lucien-1127/zhiyan-legal.git
cd zhiyan-legal
git checkout feat/v4.0-agent
python3 -m venv .venv
source .venv/bin/activate      # Windows 用 .venv\Scripts\activate
pip install -e .
```

## 驗證安裝

```bash
zhiyan --help              # 應看到 init / workspace / auth 子命令
zhiyan-legal --list-tasks
```

## 測試核心功能

```bash
# 1. 建立工作區（冪等，重複執行不覆蓋既有資料）
zhiyan init --dir ~/zhiyan-workspace

# 2. 設定 API key（getpass 安全輸入，輸出遮罩）
zhiyan auth set openai

# 3. 查證法規（端到端查證鏈，開箱可用）
zhiyan-legal --verify-law "刑法" --pcode C0000001 --article 310
# 預期：decision=DELIVER, verified=true，含 evidence 與 citations

# 4. 列出工作區
zhiyan workspace list
```

## 功能範圍（誠實說明）

- ✅ 法規查證（`--verify-law`）：用 repo 內建 `data/articles/*.json` 快照（22 個），開箱可用
- ✅ 工作區（`zhiyan init/workspace`）、BYOK 憑證（`zhiyan auth`）、Agent Loop、記憶、權限/預算
- ⚠️ 判決查證：P0 未做（只做法規查證）
- ⚠️ 真 LLM 規劃需自設 provider（Ollama 或雲端 API key）
- ⚠️ 法規異動追蹤（`regulation_check --status`）需先重建本地索引（`regulation_tracker.db` 未入 repo）
