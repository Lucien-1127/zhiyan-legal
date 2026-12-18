"""法規差異比對引擎測試（Stage 6：法規監控中心 E）。

驗證 regulation_diff 的兩個核心純函式：diff_articles（條文級比對）與
lcs_diff（逐字元差異）。皆為離線可測的純函式。
"""

from zhiyan_legal.regulation_diff import diff_articles, lcs_diff


def test_diff_articles_detects_modified():
    old = {"1": "第一條內容", "2": "第二條內容"}
    new = {"1": "第一條內容", "2": "第二條內容改"}
    result = diff_articles(old, new)
    assert result["modified"] == [{"no": "2", "old": "第二條內容", "new": "第二條內容改"}]
    assert result["changed_count"] == 1


def test_diff_articles_detects_added():
    old = {"1": "第一條"}
    new = {"1": "第一條", "2": "新增條文"}
    result = diff_articles(old, new)
    assert result["added"] == [{"no": "2", "new": "新增條文"}]
    assert result["changed_count"] == 1


def test_diff_articles_detects_removed():
    old = {"1": "第一條", "2": "刪除條文"}
    new = {"1": "第一條"}
    result = diff_articles(old, new)
    assert result["removed"] == [{"no": "2", "old": "刪除條文"}]
    assert result["changed_count"] == 1


def test_diff_articles_is_whitespace_insensitive():
    old = {"1": "甲 乙 丙"}
    new = {"1": "甲乙丙"}
    result = diff_articles(old, new)
    assert result["unchanged_count"] == 1
    assert result["changed_count"] == 0


def test_lcs_diff_identical():
    assert lcs_diff("abc", "abc") == [{"t": "=", "s": "abc"}]


def test_lcs_diff_insert():
    ops = lcs_diff("ac", "abc")
    assert ops == [
        {"t": "=", "s": "a"},
        {"t": "+", "s": "b"},
        {"t": "=", "s": "c"},
    ]


def test_lcs_diff_delete():
    ops = lcs_diff("abc", "ac")
    assert ops == [
        {"t": "=", "s": "a"},
        {"t": "-", "s": "b"},
        {"t": "=", "s": "c"},
    ]


def test_lcs_diff_empty_old():
    assert lcs_diff("", "abc") == [{"t": "+", "s": "abc"}]


def test_lcs_diff_empty_new():
    assert lcs_diff("abc", "") == [{"t": "-", "s": "abc"}]
