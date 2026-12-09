# ZHIYAN LEGAL AGENT v4.0 — 能力矩陣（盤點結果）

> 基準：main@7120c43（v3.8.0）｜盤點方式：讀實際程式碼，非依 README／註解
> 狀態：4 組代理盤點，全部完成（證據/閘門、CLI/引擎、工具/檢索、代理/技能/介面）

## 核心結論（已收斂，兩組獨立盤點高度一致）

現況 = **「受控單次問答的法律分析引擎」**，不是自主 Agent。

- 9 道確定性 gate（純函式、fail-closed、無檢索、無模型）+ 單一 provider 呼叫 + 選配多模型合議。
- **缺 Agent Loop**（tool-call loop／任務規劃／記憶／workspace／session 持久化）。
- **缺端到端檢索串接**（retrieval → binder → GatePipeline 未連線）。

## 能力矩陣（EXISTING / PARTIAL / MISSING / BROKEN / UNVERIFIED）

### A. 領域模型（domain）
| 元件 | 等級 | 證據 |
|---|---|---|
| Claim / Evidence / Citation（frozen pydantic） | EXISTING | `domain/claims.py:30`、`evidence.py:36-64` |
| 三組 enum（SourceType/EvidenceLevel/VerificationStatus） | EXISTING | `evidence.py:12-33` |
| TemporalVerifier（時效/過期/撤下） | EXISTING | `domain/temporal.py:31-102` |
| 支撐判定 matches_citation/assess_support | **PARTIAL** | `support.py:38-85`，純字串比對，明言「無語意判決器」 |
| Citation 帶版本/時點快照 | MISSING | `evidence.py:55-64` 無 version/effective_at |

### B. 閘門（pipeline）
| 元件 | 等級 | 證據 |
|---|---|---|
| 9 gate（Safety/Jurisdiction/Facts/Source/Support/Temporal/Conflict/HighImpact/Output） | EXISTING | `pipeline/gates.py:64-385`，純函式無 I/O |
| GatePipeline runner + DecisionReducer | EXISTING | `pipeline/runner.py:77-174`、`domain/decision.py:63-78` |
| 語意支撐（paraphrase/negation/推論） | **MISSING** | 零 NLI/embedding，僅字串 |

### C. 查證與檢索
| 元件 | 等級 | 證據 |
|---|---|---|
| Tool Adapter fail-closed（ToolResult） | EXISTING | `tools/base.py:28-168` |
| retrieve_law_articles / retrieve_judgments 入口 | EXISTING | `application/retriever.py:51-77`（旁路，未入 pipeline） |
| ClaimEvidenceBinder 綁定 | **EXISTING 但零 runtime 呼叫** | `verification/binder.py`，全專案僅 tests 呼叫 |
| 端到端 retrieval→binder→gate | **MISSING** | 無 orchestrator 串接 |
| 來源有效性訊號流入 Evidence（withdrawn/valid_until） | **MISSING** | adapter 丟棄 tracker 的廢止資訊；判決撤下無實作 |

### D. Provider（供應商）
| 供應商 | 等級 | 證據 |
|---|---|---|
| OpenAI / DeepSeek / Gemini（OpenAI-compat）/ OpenRouter | EXISTING（真實 HTTP） | `providers/registry.py:59-74`、`adapters.py:51-106` |
| fallback 鏈 | EXISTING | `registry.py:176-207` |
| Anthropic native | MISSING | 無 adapter |
| Ollama／本地模型 | MISSING | 無程式碼 |
| 泛用 OpenAI-compatible（任意 base_url） | MISSING | `from_env()` 只認 4 家硬編碼 |
| 免費模型 | MISSING | 僅 `.env.example` 註解 |
| **兩套 Provider registry 未整合** | **BROKEN（技術債）** | canonical `providers/registry.py` vs legacy `config.py`+`sdk/provider_registry.py` |

### E. CLI 與引擎
| 元件 | 等級 | 證據 |
|---|---|---|
| CLI 入口 + dry-run + verify | EXISTING | `cli.py:82,97,109` |
| `--model` 參數 | **BROKEN（死參數）** | `cli.py:98` 定義但從未使用 |
| init/auth/config/workspace/resume 子命令 | MISSING | 無 subparser |
| Application Engine | EXISTING（單次問答） | `application/engine.py:77` |
| Agent Loop / tool-call loop / 規劃 / 記憶 | **MISSING** | 無 while、無 function calling |
| BYOK 安全儲存 | **MISSING** | 明文 env/.env，無 keyring/getpass |

### F. 安全與治理
| 元件 | 等級 | 證據 |
|---|---|---|
| API key repr 遮罩 | PARTIAL | `registry.py:31`（repr=False，記憶體仍明文） |
| 提示詞注入防護／路徑隔離／Shell 權限 | MISSING | 未見實作 |

### G. 工具與檢索（tools / regulation_tracker / judicial / judgment_rag / graphrag）
| 元件 | 等級 | 證據 |
|---|---|---|
| ToolResult 七欄契約 + BaseToolAdapter fail-closed | EXISTING | `tools/base.py:28-168` |
| RegulationApiAdapter（本地法規） | EXISTING | `tools/regulation.py`，接本地 SQLite+JSON 快照 |
| JudicialApiAdapter（司法院 MCP） | EXISTING 但後端 PARTIAL | `tools/judicial.py`，仰賴未安裝 `mcp-taiwan-legal-db` |
| regulation_tracker（法規追蹤/異動） | EXISTING 但 1 處 BROKEN | `get_recent_changes` cutoff 覆寫 bug（近 N 天異動恒空，`regulation_tracker.py:649-653`） |
| judicial_api | **PARTIAL** | docstring 宣稱 8 工具只實作 4；釋憲（interpretation）/引用圖（citations）MISSING |
| judgment_rag（官方 API + 本地 Qdrant） | EXISTING 程式完整但資料/索引空 | 需申請司法院開放資料帳密；qdrant/pypdf/sentence-transformers 未安裝 |
| graphrag | **PARTIAL（scaffolding 未接線）** | HyDE TODO stub；KG 為手寫靜態種子；Qdrant 從未寫入 |
| 原文回填（法規） | EXISTING | `_article_evidence` 回填 original_text（真實 JSON 快照） |
| 原文回填（判決） | PARTIAL／UNVERIFIED | RAG 有存未經 adapter；MCP 路徑未驗證 |
| **兩套判決系統未互通** | **BROKEN（技術債）** | judicial_api(MCP) vs judgment_rag(官方 API) 平行，adapter 只接前者 |
| **兩套 Qdrant 設定互不相容** | **BROKEN** | graphrag(dim384/all-MiniLM/search) vs judgment_rag(paraphrase/query_points) |

**工具/檢索層關鍵發現**：
- 法規追蹤是唯一「有真實離線資料」的模組（22 個條文快照），但 DB 索引未同步、異動報告有 bug。
- 判決檢索「程式完整但資料/索引皆空」，仰賴未安裝的 MCP/Qdrant/嵌入模型。
- 缺依賴（未進 pyproject.toml）：`networkx`、`mcp-taiwan-legal-db`；未安裝：`qdrant-client`、`sentence-transformers`、`pypdf`、`python-docx`。
- GraphRAG 是展示型 scaffolding，HyDE 未做、KG 靜態種子，v4.0 需從頭設計來源抽取與增量更新。

### H. 代理／技能／介面（committee / sub_agent / sdk / interfaces / skills / tests / CI）
| 元件 | 等級 | 證據 |
|---|---|---|
| committee vNext（真多模型） | EXISTING | `committee/engine.py:31`，經 ProviderRegistry 發現獨立供應商 |
| committee legacy | EXISTING（弱） | 同模型雙 key＝偽獨立（agnes-k1/k2 皆 agnes-2.0-flash） |
| debate_engine | **BROKEN（pass stub）** | `committee/reasoning/debate_engine.py:12-14` |
| sub_agent | **PARTIAL** | Hermes 下真調度，否則提示詞組裝＋循序 fallback |
| SDK | EXISTING | v1.0.0，但 provider 層與 canonical 重複 |
| backend/main.py | EXISTING | 主 SaaS API（/api/chat 等） |
| docker/api_server.py | **BROKEN** | `ZhiyanRunner` 不存在，/query 恆 501 |
| doc_generator | EXISTING（窄） | 泛用 docx 撰寫器，無 schema/引用綁定 |
| judgment_answer | EXISTING | fail-closed 判決上下文建構 |
| skills（打包） | EXISTING（1 個） | 與根 SKILL 版本分歧確認（根 v3.09 Hermes vs skills/ 無版本號 Claude） |
| agents/ | **MISSING** | 僅 .gitkeep 空殼 |
| 測試 | EXISTING | unit＋contract 扎實（contract 11 檔）；**無 e2e**、integration 不進 CI |
| CI | EXISTING | test/review/docs 四條 pipeline |

**代理/技能/介面層關鍵發現**：
- 兩套 committee、兩套 engine、兩套 provider registry、多個 FastAPI 入口——重複架構嚴重，v4.0 前需收斂。
- SKILL.md 版本分歧確認（任務書缺陷 #4）。
- 無獨立審查「人/流程」層（僅模型間標示，無外部 reviewer 憑證鏈）。

## 可重用資產（v4.0 直接沿用）
1. GatePipeline 9 gates（確定性、fail-closed、可重放）
2. ProviderRegistry fallback 鏈 + 不可變 ProviderConfig
3. CommitteeEngine 多模型合議
4. Tool Adapter（RegulationApiAdapter/JudicialApiAdapter）+ ToolResult
5. 領域模型（ExecutionContext/Claim/Evidence/Citation/DeliveryDecision）
6. TemporalVerifier（時效判定）
7. Prompt 組裝（loader/manifest/router）

## 最大缺口（優先序，待另 2 組補齊後確認）
1. **語意支撐判定**（NLI/embedding）— 目前純字串，v4.0 核心
2. **端到端 orchestration**（retrieval→binder→gate 串接）
3. **來源有效性訊號**（法規廢止/判決撤下 → Evidence.withdrawn）
4. **Agent Loop + 記憶 + workspace**（自主執行基石）
5. **Provider 泛化 + BYOK 安全儲存**（本地/免費/任意 endpoint）
