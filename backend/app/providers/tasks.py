"""Background task queue port (Celery in deployed environments)."""

from dataclasses import dataclass, field
from typing import Any, Protocol


class TaskQueue(Protocol):
    def enqueue(self, task_name: str, **kwargs: Any) -> None: ...


class CeleryTaskQueue:
    def __init__(self, celery_app: Any) -> None:
        self._app = celery_app

    def enqueue(self, task_name: str, **kwargs: Any) -> None:
        self._app.send_task(task_name, kwargs=kwargs)


@dataclass
class RecordingTaskQueue:
    """Test double: records tasks so tests can run them explicitly."""

    tasks: list[tuple[str, dict[str, Any]]] = field(default_factory=list)

    def enqueue(self, task_name: str, **kwargs: Any) -> None:
        self.tasks.append((task_name, kwargs))
