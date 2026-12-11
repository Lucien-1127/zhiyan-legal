"""Task 持久化：工作區 ``tasks/`` 目錄的 JSON 序列化。

依賴 T1 的工作區結構（``tasks`` 子目錄）。序列化採 pydantic JSON
（datetime→ISO、Enum→值），反序列化用 ``Task.model_validate_json``。
損壞的任務檔載入時 fail-closed（跳過，不抛例外中斷整體列出）。
"""

from __future__ import annotations

from pathlib import Path

from ..domain import Task


class TaskRepository:
    """讀寫工作區 ``tasks/`` 目錄中的任務 JSON。"""

    def __init__(self, workspace_path: str | Path) -> None:
        self._tasks_dir = Path(workspace_path).expanduser().resolve() / "tasks"

    def _path(self, task_id: str) -> Path:
        return self._tasks_dir / f"{task_id}.json"

    def save(self, task: Task) -> Task:
        self._tasks_dir.mkdir(parents=True, exist_ok=True)
        self._path(task.task_id).write_text(
            task.model_dump_json(indent=2), encoding="utf-8"
        )
        return task

    def load(self, task_id: str) -> Task:
        path = self._path(task_id)
        if not path.exists():
            raise KeyError(task_id)
        return Task.model_validate_json(path.read_text(encoding="utf-8"))

    def exists(self, task_id: str) -> bool:
        return self._path(task_id).exists()

    def list(self) -> list[Task]:
        if not self._tasks_dir.exists():
            return []
        tasks: list[Task] = []
        for path in sorted(self._tasks_dir.glob("*.json")):
            try:
                tasks.append(Task.model_validate_json(path.read_text(encoding="utf-8")))
            except Exception:
                # 損壞的任務檔：fail-closed，跳過而不中斷整體列出。
                continue
        return tasks


__all__ = ["TaskRepository"]
