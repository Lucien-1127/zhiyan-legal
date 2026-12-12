# 案件延續與實務決策（第一階段）

## 實作範圍

沿用 Case、CaseRepository、ZhiyanApplicationEngine 與既有九道閘門，不新增第二套案件倉儲或繞過引用驗證。新增版本化觀察紀錄、顯式修正、未解矛盾及保守的整案分析失效機制；修正「如果」單詞造成的模擬路由誤判。此階段為記憶體、可信任的 Python 呼叫者介面，不是已部署的多輪聊天功能。

- `FactObservation` 保存 key、value、來源類型、來源定位、記錄時間；來源類型只描述取得方式，不能直接授予 VERIFIED。
- 不同來源對同一 key 有不同值時，保留兩者；只有明示 supersedes 及理由才能停用指定舊紀錄。原紀錄不刪除。人工仍須判斷真正衝突及證據效力。
- `CaseRepository.record_fact` 必須提供 expected_revision，避免舊版覆蓋；`snapshot` 提供獨立副本。一般 update 不得改寫事實歷史。
- `execute_case(repository, snapshot, context)` 是明確選用入口：呼叫方必須先取快照再重新提取事實、查法、建立命題及引用。進入及離開既有 engine 時核對同一快照；任一異動均丟棄舊分析。未解衝突進入 missing_facts，沿用原有 gate；不得自動把觀察紀錄計入已知事實或轉為引用。
- 尚未實作自動跨輪文字抽取、資料庫持久化、Web/CLI 綁定、跨程序併發、細粒度命題依賴；不可宣稱全系統已具備這些能力。既有 execute/query_async 保持相容。呼叫方不得將舊 context 貼上新快照假稱已重新驗證。

## 呼叫範例（完全合成資料）

```python
from zhiyan_legal.application.case_repository import CaseRepository
from zhiyan_legal.domain.case import Case
from zhiyan_legal.domain.case_state import FactObservation, FactSource

repo = CaseRepository()
repo.create(Case(case_id="demo", title="合成案例"))
repo.record_fact("demo", FactObservation(
    key="vehicle_type", value="car",
    source=FactSource.USER_REPORTED, locator="turn-1",
), expected_revision=0)
snapshot = repo.snapshot("demo")
# 呼叫方依 snapshot 建立全新 ExecutionContext 並取得必要法源及證據。
# await engine.execute_case(repo, snapshot, context)
```

## CORE_GATE 與交付品質待整合契約

1. 以來源、主體、原文位置及時點區分陳述、文件所載、員警意見、正式認定與模型推論。代名詞或簡短確認若會改變法律結論，不得擅自確認。
2. 個案需雙向列出義務、權利、第三人責任；分辨請求權基礎、和解範圍、時效、金額、證據、抵銷要件；不得把估價或未成立債權當作確定金額。
3. 推薦前檢查法律、證據、程序、期限、經濟和身心可行性。已被排除的新增支出方案不得無理由再次推薦。未知支付能力保持未知。
4. 判決研究須驗證裁判字號、日期、原文、發言主體（當事人主張或法院判斷）、結果、事實及適用法差異。摘要不能冒稱完整原文，引用存在不等於個案適用成立。
5. 對外草稿須符合受眾與口語/正式需求，不新增未證實事實或承諾。執行、查證、測試狀態應由回執支持，不使用無依據的勝率或證據百分比。
6. 新事實應重新盤點風險、權利、金額、期限與方案；不得僅在原答案後加一段補充。此階段保守地失效整份分析，後續才考慮依賴圖局部重算。

以上為後續實作及獨立驗收要求，不等同自動化功能已完成。不得將真實案件對話、姓名、醫療資訊、日期地點或附件提交至公開 repo。測試僅採合成資料。

## 回歸測試

`python -m pytest tests/test_case_continuity.py tests/test_case_management.py tests/test_routing.py tests/application/test_application_engine.py -q`

已新增測試：文件衝突、顯式修正/無效引用、來源隔離、版本競爭/回滾阻擋、案件隔離、新權利及支付限制使分析失效、執行前/執行中失效、既有閘門承接與真實條件句路由。完整 CI、前端與端到端驗收須以實際工作流程回執為準；本文不宣稱測試已通過。
