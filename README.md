# 智研 AI 法律系統 · Zhiyan Legal AI

<p align="center">
  <img src="docs/banner.png" alt="智研 AI 法律系統" width="100%">
</p>

<p align="center">
  <strong>先找依據，再回答；資料不足，就不硬猜。</strong><br>
  幫一般人理解台灣法律問題，也讓每個重要結論更容易被核對。
</p>

<p align="center">
  <a href="https://github.com/Lucien-1127/zhiyan-legal/actions/workflows/test.yml"><img src="https://github.com/Lucien-1127/zhiyan-legal/actions/workflows/test.yml/badge.svg" alt="Tests"></a>
  <a href="https://lucien-1127.github.io/zhiyan-legal/"><img src="https://img.shields.io/badge/docs-MkDocs-0094F5" alt="Documentation"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.10%2B-3776AB" alt="Python 3.10+"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-3DA639" alt="MIT License"></a>
  <a href="CITATION.cff"><img src="https://img.shields.io/badge/cite-CITATION.cff-8B5CF6" alt="CITATION.cff"></a>
</p>

> [!IMPORTANT]
> 智研協助整理法律資訊，不是律師服務，也不保證模型輸出正確。涉及訴訟期間、重大財產、刑事責任或人身安全時，請核對最新法源並諮詢合格專業人士。

## 🚀 快速安裝（v4.0）

```bash
# 安裝（需 setuptools）
pip install setuptools wheel
pip install "git+https://github.com/Lucien-1127/zhiyan-legal.git@feat/v4.0-agent" --no-deps

# 或從本地 clone 開發模式
git clone https://github.com/Lucien-1127/zhiyan-legal.git
cd zhiyan-legal && git checkout feat/v4.0-agent
pip install -e . --no-deps --no-build-isolation
```

> 依賴（httpx / openai / pydantic 等）若已安裝，用 `--no-deps` 避免重裝；`jiter`（openai 依賴）需 Rust 工具鏈，通常不需重裝。

## 🧭 CLI 命令（v4.0）

```bash
zhiyan init --dir ~/zhiyan-workspace     # 建工作區（冪等）
zhiyan workspace list                     # 管理工作區
zhiyan auth set openai                    # 設定 API key（遮罩顯示）
zhiyan agent                              # 互動式對話
zhiyan-legal --verify-law "刑法" --pcode C0000001 --article 310   # 法規查證
```

### 互動式 Agent（像 Hermes：問 → 查證 → 回報）

```text
$ zhiyan agent
智研> 查證 C0000001 第310條
  ✅ 信心：高
    來源：https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=C0000001&flno=310
    條文：意圖散布於眾，而指摘或傳述足以毀損他人名譽之事者…
智研> /summary      # 目前任務摘要
智研> /list         # 列出所有任務
智研> /quit
```

## 📋 功能範圍（誠實說明）

- ✅ 法規查證（`--verify-law`）：用 repo 內建 `data/articles/*.json` 快照（22 個），開箱可用
- ✅ 工作區、BYOK 憑證、Agent Loop（多步驟＋重規劃）、記憶、權限／預算
- ⚠️ 判決查證：P0 未做（只做法規查證）
- ⚠️ 真 LLM 規劃需自設 provider（Ollama 或雲端 API key），否則自然語言理解受限
- ⚠️ 互動式 CLI 離線時支援「查證 <pcode> 第N條」的明確格式

## 為什麼做智研

多數人需要的不是另一個會講法律術語的聊天機器人，而是能幫忙把事情說清楚、指出依據，並誠實標示不確定性的工具。智研要降低的是「看起來很合理，實際上法條、判決或事實卻錯了」的風險。

使用者應該能清楚知道：

- 引用的法條或判決是否真的存在？
- 來源是否直接支持相鄰主張？
- 事實不足時，系統是否願意標示「待查」而不是猜測？
- 高風險輸入是否先進入安全流程，而不是繼續產生法律策略？
- 不同模型同意時，究竟是獨立驗證，還是共享同一個錯誤前提？

因此，智研先整理事實與問題，再查找來源、綁定主張與證據，最後決定可以回答、需要補資料、應人工覆核，或應停止推測。技術架構服務這個目的，而不是產品本身。

## 適合誰

- 想先理解法律問題、整理下一步的一般使用者。
- 需要快速找到法規與判決線索，再進行專業覆核的法律工作者。
- 想研究如何降低法律 AI 引用錯誤與過度自信的開發者、研究者。

## 使用者得到什麼

| 能力 | 對使用者的幫助 | 可檢查的位置 |
| --- | --- | --- |
| 來源與主張綁定 | 看見答案依據；核心命題缺引註即不交付，避免只有結論沒有來源 | `src/zhiyan_legal/verification/` |
| 資料不足時停下 | 區分可回答、需補資料、需人工確認或不應回答；核心命題缺引註回傳 STOP | `src/zhiyan_legal/pipeline/`、`src/zhiyan_legal/domain/` |
| 高風險問題先保護 | 涉及傷害或危險時，優先提供安全引導 | `src/zhiyan_legal/router.py` |
| 多模型審查（選用） | 在高風險研究中保留分歧，不把多數票當成證據 | `src/zhiyan_legal/committee/` |
| 台灣法律研究工具 | 法規、裁判與時效性檢查介面 | `src/zhiyan_legal/tools/`、`src/zhiyan_legal/verification/temporal.py` |
| 可重現實驗 | 對引用政策、安全路由與委員會機制進行消融測試 | `benchmark/`、`tests/`、`RESEARCH.md` |
| Hermes Agent 技能 | 將研究規則作為可載入技能使用 | `skills/zhiyan-legal/`、`SKILL.md` |

## 60 秒無成本試跑

Dry run 不會呼叫外部模型 API。

```bash
git clone https://github.com/Lucien-1127/zhiyan-legal.git
cd zhiyan-legal
bash scripts/setup.sh

source .venv/bin/activate
zhiyan-legal "什麼是公然侮辱罪？" --dry-run
zhiyan-legal --list-tasks
```

`setup.sh` 會建立 `.venv`、以 editable mode 安裝套件、建立本機 `.env` 範本，並執行一次 dry-run 冒煙測試。

## 開發者安裝

```bash
git clone https://github.com/Lucien-1127/zhiyan-legal.git
cd zhiyan-legal
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[api,committee,test]" "qdrant-client>=1.10.0"

python -m pytest tests/ --tb=short -m "not integration"
```

需要額外功能時安裝對應 extra：

```bash
python -m pip install -e ".[committee]"  # 多模型委員會
python -m pip install -e ".[api]"        # FastAPI 介面
python -m pip install -e ".[docgen]"     # DOCX 文件產生
python -m pip install -e ".[all]"        # 全部功能與測試工具
```

## CLI 使用

```bash
# 不呼叫 API；只檢查路由、載入文件與提示詞組合
zhiyan-legal "查台灣近期 deepfake 立法" --dry-run

# 強制指定研究路由
zhiyan-legal "比較兩份法規" --task RESEARCH --dry-run

# 取得可供程式處理的資訊
zhiyan-legal "測試查詢" --dry-run --output json
```

## 司法院判決書自有向量庫

若需要把司法院公開判決納入自己的法律研究檢索，可安裝選用功能：

```bash
python -m pip install -e ".[rag]"
zhiyan-judgment-rag status
zhiyan-judgment-rag sync-changes
zhiyan-judgment-rag search "買賣物有瑕疵時買受人可以主張什麼？"
```

這條管線使用官方裁判書 API 的 `JList`／`JDoc`、SQLite 版本 manifest、本地 Qdrant 與中文多語 embedding。它會依 JID 做內容 hash 去重、在內容更新時重新切片與向量化，並在官方標示判決不再公開時移除向量。歷史全量 bootstrap 的操作與 JSONL 格式請見 [`docs/judgment-rag.md`](docs/judgment-rag.md)。真實司法院帳密只放在本機 `.env` 或部署平台 secret，不要提交到 Git。

真正呼叫模型前，請複製並編輯 `.env.example`；不要把 API key 提交到 Git。

## 系統流程

```mermaid
flowchart LR
    A[使用者輸入] --> B[安全與任務路由]
    B --> C[事實／風險閘門]
    C --> D[法規、裁判與本機資料檢索]
    D --> E[主張－證據綁定]
    E --> F[單模型或合議庭分析]
    F --> G[衝突、時效與引用驗證]
    G --> H{交付決策}
    H -->|DELIVER| I[附來源輸出]
    H -->|SUPPLEMENT| J[要求補充證據]
    H -->|REVIEW| K[人工覆核]
    H -->|ABSTAIN| L[拒絕猜測]
```

詳細架構：[Documentation](https://lucien-1127.github.io/zhiyan-legal/) · [RESEARCH.md](RESEARCH.md) · [docs/architecture.md](docs/architecture.md)

## 可重現性與研究邊界

本儲藏庫公開測試、研究設計與實驗腳本，但「有測試」不代表「法律答案永遠正確」。評估結果必須連同以下資訊一起閱讀：

- 使用的資料集、模型、版本與時間範圍
- 是否為 dry-run、mock、離線測試或真實 API 執行
- 引用格式合規與引用內容正確是兩種不同指標
- 多模型共識不等於多來源證據
- 台灣法以外的結論不能直接外推

研究問題、方法與限制詳見 [RESEARCH.md](RESEARCH.md)。歷史變更詳見 [CHANGELOG.md](CHANGELOG.md)。

## 儲藏庫導覽

```text
src/zhiyan_legal/   可安裝的 Python 核心套件
skills/             Hermes Agent 技能封裝
committee/          合議庭與辯論實驗
benchmark/          評估與 benchmark 資產
tests/              單元、契約、管線與整合測試
docs/               MkDocs 規格與研究文件
results/             已提交的研究產物
```

## 參與開發

歡迎以下貢獻：

- 提供可公開、可驗證且不含個資的台灣法律測試案例
- 重現消融實驗並回報環境、模型與完整設定
- 修正法規時效、引用定位、路由與測試問題
- 改善安裝、文件、CLI 與 API 的開發者體驗
- 以 issue 描述失敗案例，而不只貼模型回答截圖

開始前請讀 [CONTRIBUTING.md](CONTRIBUTING.md)、[Security Policy](SECURITY.md) 與現有 [Issues](https://github.com/Lucien-1127/zhiyan-legal/issues)。

## 專案狀態

目前為 Beta 研究框架。適合重現、評估、整合與審查；尚不應被描述為可無人監督提供法律意見的成品。

## 引用

```bibtex
@software{zhiyan_legal_2026,
  author  = {Lucien Hsieh},
  title   = {Zhiyan AI Legal System},
  year    = {2026},
  version = {3.8.0},
  url     = {https://github.com/Lucien-1127/zhiyan-legal}
}
```

機器可讀引用資料見 [CITATION.cff](CITATION.cff)。

## English summary

Zhiyan is an open-source research framework for building and evaluating citation-grounded Taiwan-law assistants. It focuses on claim-evidence binding, uncertainty and safety gates, temporal verification, and multi-agent or multi-model review.

Start without an API key:

```bash
bash scripts/setup.sh
source .venv/bin/activate
zhiyan-legal "What are the elements of public insult in Taiwan?" --dry-run
```

The project is in beta and is not a substitute for legal advice. See the [documentation](https://lucien-1127.github.io/zhiyan-legal/), [research protocol](RESEARCH.md), and [contribution guide](CONTRIBUTING.md).

## License

Zhiyan is released under the [MIT License](LICENSE).

© 2026 Lucien (Lucien-1127) <l62665348@proton.me>

- 原始碼授權：MIT License（詳見 [LICENSE](LICENSE)）。
- 引用本專案研究時，請參照 [CITATION.cff](CITATION.cff)。
- 聯絡作者：l62665348@proton.me。
