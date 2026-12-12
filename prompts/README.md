# Prompts — 智研提示詞系統

此目錄收納 zhiyan-legal 各人格與工作流程的提示詞（Prompt），按用途分類：

| 目錄 | 用途 |
|:-----|:-----|
| `personas/` | 各人格提示詞（助教、顧問、教學等） |
| `workflows/` | 工作流程提示詞（法庭模擬、申論批改等） |
| `modes/` | 模式路由提示詞（QC、RESEARCH、REPORT 等） |

> 當前提示詞系統內建於 `docs/40_模組與人格層/`，此目錄為未來獨立拆分預留。

## 使用與維護

- 執行時文件以 `src/zhiyan_legal/manifest.py` 的載入順序為準；`modes/router.json` 是文件路由對照，不假設它是所有 Runtime 的實際路由器。
- 共同證據契約位於 `docs/10_核心控制層/09_AGENT_SYSTEM_PROMPT_v1.0.0.md`，角色層只補充職責，不重設引用或安全門檻。
- 修改後執行 `PYTHONPATH=src pytest tests/test_manifest.py tests/test_loader.py tests/test_sub_agent.py -q`，再以固定模型與工具驗證正常、缺證據、錯誤路由、提示注入及工具缺席情境；靜態測試不能取代真實行為驗收。
