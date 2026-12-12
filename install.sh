#!/usr/bin/env bash
# 智研 Legal — 互動式安裝（轉接 install.py）
#
# install.sh 只負責確認 python3 存在，實際的互動式安裝流程在 install.py。
# 用法：bash install.sh  或  python3 install.py

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if ! command -v python3 >/dev/null 2>&1; then
  echo "✗ 未找到 python3。請先安裝 Python 3.10+，再執行："
  echo "    python3 install.py"
  exit 1
fi

exec python3 "$SCRIPT_DIR/install.py" "$@"
