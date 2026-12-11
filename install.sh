#!/usr/bin/env bash
# 智研 Legal 一鍵安裝腳本
#
# 假設「乾淨環境」（可能沒有 Python / pip / git），逐項檢查：
#   - 已有 → 跳過
#   - 沒有 → 依平台自動安裝（Android pkg / Debian apt / macOS brew）
# 全部齊備後再安裝 zhiyan-legal 與依賴（pip 對已安裝的套件會自動跳過）。
#
# 可重複執行（idempotent）：第二次跑會全部跳過檢查、直接完成安裝。
#
# Android 若無 /usr/bin/env，可用「bash install.sh」執行。

set -euo pipefail

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'
ok()   { printf "${GREEN}✓${NC} %s\n" "$*"; }
warn() { printf "${YELLOW}⚠${NC} %s\n" "$*"; }
fail() { printf "${RED}✗${NC} %s\n" "$*"; }

echo ""
echo "════════════════════════════════════════"
echo "  智研 Legal — 一鍵安裝"
echo "════════════════════════════════════════"

# ── 1. 檢查／安裝 Python ──────────────────────────────
if command -v python3 >/dev/null 2>&1; then
  PY_VER=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")' 2>/dev/null || echo "?")
  ok "Python3 已存在（${PY_VER}）"
else
  warn "未找到 python3，嘗試自動安裝…"
  if command -v pkg >/dev/null 2>&1; then
    pkg install -y python
  elif command -v apt-get >/dev/null 2>&1; then
    sudo apt-get update -y && sudo apt-get install -y python3 python3-venv python3-pip
  elif command -v brew >/dev/null 2>&1; then
    brew install python
  else
    fail "無法自動安裝 Python。請手動安裝 Python 3.10+ 後重新執行。"
    exit 1
  fi
fi

# ── 2. 檢查／安裝 pip ─────────────────────────────────
if python3 -m pip --version >/dev/null 2>&1; then
  ok "pip 已存在"
else
  warn "未找到 pip，嘗試安裝…"
  python3 -m ensurepip --upgrade 2>/dev/null || \
    curl -sS https://bootstrap.pypa.io/get-pip.py | python3
fi

# ── 3. 檢查 git（僅 clone 需要；pip 安裝可跳過）───────
if command -v git >/dev/null 2>&1; then
  ok "git 已存在"
else
  warn "未找到 git（僅 clone 需要，不影響 pip 安裝）"
  if command -v pkg >/dev/null 2>&1; then
    pkg install -y git
  elif command -v apt-get >/dev/null 2>&1; then
    sudo apt-get install -y git
  elif command -v brew >/dev/null 2>&1; then
    brew install git
  fi
fi

# ── 4. 安裝 zhiyan-legal 與依賴 ───────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

warn "安裝建置工具（setuptools/wheel，已有會跳過）…"
python3 -m pip install --quiet setuptools wheel

warn "安裝 zhiyan-legal（pip 對已安裝的依賴會自動跳過）…"
if python3 -m pip install -e . ; then
  ok "zhiyan-legal 安裝完成"
else
  warn "完整安裝失敗，改用 --no-deps（跳過已裝依賴，適用於編譯受限環境）…"
  python3 -m pip install -e . --no-deps --no-build-isolation
fi

# ── 5. 驗證 ──────────────────────────────────────────
echo ""
echo "────────── 驗證 ──────────"
if command -v zhiyan >/dev/null 2>&1; then
  ok "zhiyan 命令可用"
else
  warn "zhiyan 命令未進 PATH（可用 python3 -m zhiyan_legal 代替）"
fi
if command -v zhiyan-legal >/dev/null 2>&1; then
  ok "zhiyan-legal 命令可用"
fi

echo ""
echo "────────── 下一步 ──────────"
echo "  zhiyan init --dir ~/zhiyan-workspace"
echo "  zhiyan auth set openai"
echo "  zhiyan-legal --verify-law \"刑法\" --pcode C0000001 --article 310"
echo ""
ok "一鍵安裝完成。"
