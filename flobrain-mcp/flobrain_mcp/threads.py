"""Worker threads for signing in and for checking credentials.

Tools run in anyio's default threads and can wait minutes for the backend. With threads of their own, sign-ins and
credential checks keep working while all of those are busy.
"""

from collections.abc import Callable
from typing import TypeVar

import anyio
import anyio.to_thread

_T = TypeVar("_T")
_LIMITER = anyio.CapacityLimiter(40)


async def run_in_thread(function: Callable[..., _T], *args: object) -> _T:
    return await anyio.to_thread.run_sync(function, *args, limiter=_LIMITER)
