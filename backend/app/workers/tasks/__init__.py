"""Celery task modules.

Each worker process holds one event loop and one container so async services can be reused.
"""

import asyncio
from collections.abc import Coroutine
from typing import Any, TypeVar

from celery.signals import worker_process_init, worker_process_shutdown

from app.core.config import get_settings
from app.core.container import Container, build_container

T = TypeVar("T")

_loop: asyncio.AbstractEventLoop | None = None
_container: Container | None = None


def _ensure() -> tuple[asyncio.AbstractEventLoop, Container]:
    global _loop, _container
    if _loop is None:
        _loop = asyncio.new_event_loop()
    if _container is None:
        _container = build_container(get_settings())
    return _loop, _container


@worker_process_init.connect
def _init(**_: Any) -> None:
    from app.core.telemetry import instrument_celery

    instrument_celery(get_settings())
    _ensure()


@worker_process_shutdown.connect
def _shutdown(**_: Any) -> None:
    if _loop and _container:
        _loop.run_until_complete(_container.aclose())


def run_async(factory: "type[Any] | Any", *args: Any) -> Any:
    loop, container = _ensure()
    coro: Coroutine[Any, Any, Any] = factory(container, *args)
    return loop.run_until_complete(coro)


from app.workers.tasks import ai, maintenance, media  # noqa: E402,F401
