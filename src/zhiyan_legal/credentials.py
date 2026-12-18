"""BYOK 憑證安全儲存（credentials.toml，0600 權限）。

與 ``ProviderRegistry.from_env`` 明確區分：

- ``from_env`` 只讀「標準環境變數」（見 audit ZHIYAN-F-0010），不掃描檔案。
- 本模組提供「明確呼叫」的憑證持久化：由 ``zhiyan auth`` 子命令呼叫，
  寫入全域 ``ZHIYAN_HOME/credentials.toml``（0600），從不落工作區、不入 git。

格式為最簡 TOML：``[section]`` + ``key = "value"``，值皆為字串。
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

try:  # Python 3.11+
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python 3.10
    import tomli as tomllib  # type: ignore

from .workspace import CREDENTIALS_FILENAME, default_home


def credentials_path(home: Path | None = None) -> Path:
    """回傳憑證檔路徑（全域，不落工作區）。"""

    return (home or default_home()) / CREDENTIALS_FILENAME


def load_credentials(home: Path | None = None) -> dict[str, dict[str, str]]:
    """讀取 credentials.toml；不存在或損壞時回傳空 dict（fail-closed）。"""

    path = credentials_path(home)
    if not path.exists():
        return {}
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, OSError, ValueError):
        return {}
    result: dict[str, dict[str, str]] = {}
    for section, values in data.items():
        if isinstance(values, dict):
            result[str(section)] = {
                str(k): str(v) for k, v in values.items() if isinstance(v, str)
            }
    return result


def _toml_string(value: str) -> str:
    # json.dumps 產出雙引號字串，其 escape 規則與 TOML basic string 相容。
    return json.dumps(value, ensure_ascii=False)


def _toml_dumps(data: dict[str, dict[str, str]]) -> str:
    lines: list[str] = []
    for section, values in data.items():
        lines.append(f"[{section}]")
        for key, value in values.items():
            lines.append(f"{key} = {_toml_string(value)}")
        lines.append("")
    return "\n".join(lines)


def save_credentials(
    section: str,
    values: dict[str, str],
    *,
    home: Path | None = None,
) -> Path:
    """寫入（或合併）單一 provider 的憑證區段，並確保檔案權限 0600。

    - 只增改指定 section，不動其他 section。
    - 寫入後 chmod 0600（僅所有者可讀寫）。
    """

    root = home or default_home()
    root.mkdir(parents=True, exist_ok=True)
    current = load_credentials(root)
    merged = current.get(section, {})
    merged.update(values)
    current[section] = merged

    path = credentials_path(root)
    path.write_text(_toml_dumps(current), encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:  # pragma: no cover - 某些檔案系統不支援 chmod
        pass
    return path


def mask_secret(value: str) -> str:
    """遮罩機敏字串：保留前 4 後 4，其餘以 ``*`` 取代。

    短於等於 8 字元時全遮。空字串回傳空字串。
    """

    if not value:
        return ""
    if len(value) <= 8:
        return "*" * len(value)
    return value[:4] + "*" * (len(value) - 8) + value[-4:]


__all__ = [
    "credentials_path",
    "load_credentials",
    "save_credentials",
    "mask_secret",
]
