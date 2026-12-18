"""v4.0 工作區系統：建立、列舉、切換、冪等、憑證分離。

設計原則：
- 工作區目錄結構依 v4.0 盤點去重，避免散落。
- 敏感憑證（API key）**不落工作區**，獨立存於全域 ``ZHIYAN_HOME``。
- ``init`` 冪等：重複執行不覆蓋既有使用者資料（尤其 config.toml）。
- 所有函式接受 ``home`` 參數（全域設定根目錄），測試可注入暫存目錄。
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:  # Python 3.11+
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python 3.10
    import tomli as tomllib  # type: ignore


# 工作區目錄結構（依 v4.0 盤點去重）
WORKSPACE_DIRS: tuple[str, ...] = (
    "rules",     # 使用者自訂規則
    "skills",    # 使用者自訂技能
    "agents",    # agent 定義
    "memory",    # L0–L4 記憶
    "sessions",  # 對話 session
    "tasks",     # 任務持久化
    "cases",     # 案件資料
    "data",      # 本地資料快照
)

# 敏感目錄：預設 gitignore，避免案件/記憶/快照入 git
_SENSITIVE_DIRS: frozenset[str] = frozenset({"memory", "sessions", "cases", "data"})

# 全域設定根目錄內的檔案
REGISTRY_FILENAME = "workspaces.json"
CREDENTIALS_FILENAME = "credentials.toml"

CONFIG_FILENAME = "config.toml"
GITIGNORE_FILENAME = ".gitignore"


def default_home() -> Path:
    """回傳全域設定根目錄（憑證 + 工作區註冊表），不落工作區。

    可被 ``ZHIYAN_HOME`` 覆蓋；預設 ``~/.config/zhiyan``。
    """

    env = os.environ.get("ZHIYAN_HOME", "").strip()
    if env:
        return Path(env).expanduser()
    return Path.home() / ".config" / "zhiyan"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _default_config(name: str) -> str:
    """產生初始 config.toml 內容（僅非敏感設定）。"""

    return (
        "# Zhiyan Legal Agent v4.0 — 工作區設定（非敏感）\n"
        "# 敏感憑證（API key）請勿放在此檔，改存全域 credentials.toml。\n"
        "\n"
        "[workspace]\n"
        f'name = "{name}"\n'
        f'created_at = "{_now_iso()}"\n'
        "\n"
        "[provider]\n"
        'provider = "openai"\n'
        'model = "gpt-4o-mini"\n'
        "\n"
        "[budget]\n"
        "max_steps = 20\n"
        "max_time_seconds = 3600\n"
    )


_GITIGNORE_CONTENT = "\n".join(
    ["# Zhiyan 敏感資料（不入 git）", *sorted(_SENSITIVE_DIRS), ""]
)


@dataclass(frozen=True)
class InitResult:
    """``init_workspace`` 的結果。"""

    path: Path
    name: str
    created: tuple[str, ...]          # 本次新建立的項目（相對路徑）
    already_existed: tuple[str, ...]  # 已存在而跳過的項目（相對路徑）
    config_untouched: bool            # config.toml 是否保持原樣（冪等關鍵）

    @property
    def config_path(self) -> Path:
        return self.path / CONFIG_FILENAME


@dataclass(frozen=True)
class WorkspaceRecord:
    """工作區註冊表中的一筆記錄。"""

    name: str
    path: Path
    created_at: str


def _load_registry(home: Path) -> dict[str, Any]:
    """載入工作區註冊表；不存在時回傳空結構。"""

    path = home / REGISTRY_FILENAME
    if not path.exists():
        return {"current": None, "workspaces": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"current": None, "workspaces": {}}
    if not isinstance(data, dict):
        return {"current": None, "workspaces": {}}
    return data


def _save_registry(home: Path, data: dict[str, Any]) -> None:
    home.mkdir(parents=True, exist_ok=True)
    path = home / REGISTRY_FILENAME
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def list_workspaces(home: Path | None = None) -> list[WorkspaceRecord]:
    """列出所有已註冊工作區。"""

    root = home or default_home()
    data = _load_registry(root)
    records: list[WorkspaceRecord] = []
    for name, item in data.get("workspaces", {}).items():
        if isinstance(item, dict) and isinstance(item.get("path"), str):
            records.append(
                WorkspaceRecord(
                    name=name,
                    path=Path(item["path"]),
                    created_at=str(item.get("created_at", "")),
                )
            )
    return records


def current_workspace(home: Path | None = None) -> WorkspaceRecord | None:
    """回傳目前啟用的工作區，或 ``None``。"""

    root = home or default_home()
    data = _load_registry(root)
    current = data.get("current")
    if not isinstance(current, str):
        return None
    for record in list_workspaces(root):
        if record.name == current:
            return record
    return None


def switch_workspace(name: str, home: Path | None = None) -> WorkspaceRecord:
    """切換目前啟用工作區；名稱不存在時 ``ValueError``。"""

    root = home or default_home()
    data = _load_registry(root)
    workspaces = data.setdefault("workspaces", {})
    if name not in workspaces:
        raise ValueError(f"工作區不存在：{name}")
    data["current"] = name
    _save_registry(root, data)
    item = workspaces[name]
    return WorkspaceRecord(
        name=name,
        path=Path(item["path"]),
        created_at=str(item.get("created_at", "")),
    )


def init_workspace(
    path: str | Path,
    name: str | None = None,
    *,
    home: Path | None = None,
    register: bool = True,
) -> InitResult:
    """建立工作區目錄結構，冪等（不覆蓋既有 config.toml）。

    - ``path``：工作區目錄（不存在會建立）。
    - ``name``：工作區名稱，預設為目錄名。
    - ``register``：是否寫入全域註冊表（測試可關閉）。
    """

    root = home or default_home()
    target = Path(path).expanduser().resolve()
    workspace_name = (name or target.name).strip() or "default"

    target.mkdir(parents=True, exist_ok=True)

    created: list[str] = []
    existed: list[str] = []

    for sub in WORKSPACE_DIRS:
        subpath = target / sub
        if subpath.exists():
            existed.append(sub)
        else:
            subpath.mkdir(parents=True, exist_ok=True)
            created.append(sub)

    # config.toml：冪等關鍵，已存在則不覆蓋。
    config_path = target / CONFIG_FILENAME
    config_untouched = False
    if config_path.exists():
        config_untouched = True
        existed.append(CONFIG_FILENAME)
    else:
        config_path.write_text(_default_config(workspace_name), encoding="utf-8")
        created.append(CONFIG_FILENAME)

    # .gitignore：敏感目錄不入 git（不存在才寫，避免覆蓋使用者自訂）。
    gitignore_path = target / GITIGNORE_FILENAME
    if gitignore_path.exists():
        existed.append(GITIGNORE_FILENAME)
    else:
        gitignore_path.write_text(_GITIGNORE_CONTENT, encoding="utf-8")
        created.append(GITIGNORE_FILENAME)

    if register:
        data = _load_registry(root)
        workspaces = data.setdefault("workspaces", {})
        workspaces[workspace_name] = {
            "name": workspace_name,
            "path": str(target),
            "created_at": _now_iso(),
        }
        if data.get("current") is None:
            data["current"] = workspace_name
        _save_registry(root, data)

    return InitResult(
        path=target,
        name=workspace_name,
        created=tuple(created),
        already_existed=tuple(existed),
        config_untouched=config_untouched,
    )


def read_workspace_config(path: str | Path) -> dict[str, Any]:
    """讀取工作區 config.toml，回傳 dict（不存在時回空 dict）。"""

    config_path = Path(path).expanduser().resolve() / CONFIG_FILENAME
    if not config_path.exists():
        return {}
    try:
        return tomllib.loads(config_path.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, OSError, ValueError):
        return {}


def config_checksum(path: str | Path) -> str:
    """回傳 config.toml 的 SHA-256，供冪等測試比對。"""

    import hashlib

    config_path = Path(path).expanduser().resolve() / CONFIG_FILENAME
    data = config_path.read_bytes() if config_path.exists() else b""
    return hashlib.sha256(data).hexdigest()


__all__ = [
    "WORKSPACE_DIRS",
    "REGISTRY_FILENAME",
    "CREDENTIALS_FILENAME",
    "CONFIG_FILENAME",
    "GITIGNORE_FILENAME",
    "InitResult",
    "WorkspaceRecord",
    "default_home",
    "init_workspace",
    "list_workspaces",
    "current_workspace",
    "switch_workspace",
    "read_workspace_config",
    "config_checksum",
]
