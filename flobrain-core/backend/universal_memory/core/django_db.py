"""``core.database.Database`` over Django's own connection (seat M3 wiring for M2's library).

Values always travel as parameters (``%(name)s``), never inside the SQL text.
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any
from uuid import UUID

from django.db import connections, transaction


_UUID_TEXT = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")


def _for_sqlite(value: Any) -> Any:
    """On SQLite Django stores a UUID as 32 hex characters; M2's SQL sends ``str(uuid)`` with dashes.

    Only values that are exactly a UUID are changed, so M2's files stay as they are.
    """
    if isinstance(value, UUID):
        return value.hex
    if isinstance(value, str) and _UUID_TEXT.fullmatch(value):
        return UUID(value).hex
    return value


class DjangoDatabase:
    def __init__(self, using: str = "default") -> None:
        self.using = using

    def _params(self, params: Mapping[str, Any]) -> dict:
        if connections[self.using].vendor != "sqlite":
            return dict(params)
        return {name: _for_sqlite(value) for name, value in params.items()}

    def query(self, sql: str, params: Mapping[str, Any]) -> Sequence[Mapping[str, Any]]:
        with connections[self.using].cursor() as cursor:
            cursor.execute(sql, self._params(params))
            columns = [column[0] for column in cursor.description or ()]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def execute(self, sql: str, params: Mapping[str, Any]) -> int:
        with connections[self.using].cursor() as cursor:
            cursor.execute(sql, self._params(params))
            return cursor.rowcount

    def atomic(self):
        return transaction.atomic(using=self.using)
