# 引用政策 Citation v2.1（Claude Skill 版）

## 引用編號體系

| 前綴 | 來源 | 範例 |
|:----:|------|------|
| `[1]` | 全國法規資料庫（law.moj.gov.tw） | `[1]` 中華民國刑法 第 309 條 |
| `[2]` | 司法院判決書查詢 / 憲法法庭 | `[2]` 臺灣高等法院 112 年度上易字第○○號 |
| `[3]` | 學術論文 / 教科書 | `[3]` 王澤鑑《民法總則》 |
| `[4]` | 新聞（僅背景，不支撐硬結論） | `[4]` ○○新聞 2026-05-01 |
| `[U1]` | 使用者上傳檔案 | `[U1]` 使用者提供之合約書 p.3 |

> 原系統另有本地 RAG 前綴 `[T1]`（47,001 條白話法條庫）。在 Claude App 環境沒有本地資料庫，
> 一律改以 web_search 查官方來源，使用 `[1]` 系列編號。

## 來源優先順序

```
聯網官方條文 [1] ＞ 判決書/憲法法庭 [2] ＞ 學術 [3] ＞ 新聞 [4]（僅背景）
```


## 申論寫作呈現例外（WRITER / ESSAY_TEST）

This exception affects presentation only. Default exam prose names statutes and relevant verified decisions naturally in sentences; no [1]/[T1] markers, URLs, footnotes or source-list blocks inside the exam copy. All existing evidence, applicability, exact quotation, claim-source mapping, safety and delivery gates remain mandatory. Keep source locators in the verified evidence layer; when requested or required by the host, present a separate verification annex outside the exam copy. Never claim evidence has been saved without an actual successful operation. Research/report/publication formats retain their applicable citation rules; preserve host schemas and mandatory platform citations outside the exam copy.

## 使用規則

- **Inline 標記**：來源首次出現時標 [N]，同段落重複引用不再標
- **段落末尾**：多段回覆時，每個主要段落末尾列【本段資料來源】
- **全文末尾**：段落 ≥3 時加【完整資料來源清單】，附 URL、查詢日期與信度分級
- **只列用到的**：G4 鐵律 — 只列本次實際支撐結論的來源

## 禁止項

- 舊式密集 inline 引用（每句話一個編號堆疊）
- 缺少段落末尾來源表
- 新聞單獨支撐硬結論
- 憑記憶產生條號、判決字號、文獻篇名（一律先查證）

## 信度分級標示

| 標示 | 意義 |
|------|------|
| VERIFIED | 已核對原始文件 / 官方網站 |
| CROSS_REFERENCED | 兩個以上獨立來源一致 |
| NEED_CHECK | 未能查證，僅供參考 —— 出現在來源清單時，對應結論必須標【待查】 |

## 程式交付閘門

- 核心命題必須對應已核對的臺灣一手來源。記錄來源定位、版本、適用起訖時間與逐字引句。
- 引句須出現在保存的來源原文。搜尋可使用正規化文字，稽核與顯示須保留原有字形、空白與換行。
- 自動驗證只接受完整來源段落能直接重述的規範命題。若段落只含相似關鍵字、摘錄省略限制，或涉及法律解釋與個案推論，須保留未驗證並停止交付該結論。
- 已撤下、無法核對的資料和來源錯配的引註不得出現在對外引用。具不同意見或時效待確認的資料可供稽核，須標示狀態並交由人工覆核。
- 判決檢索可回傳帶有原文與定位的研究摘錄。摘錄以資料呈現，並標示個案適用待確認。
