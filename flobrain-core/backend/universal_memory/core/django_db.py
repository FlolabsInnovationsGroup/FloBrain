"""``core.database.Database`` over Django's own connection (seat M3 wiring for M2's library).

Values always travel as parameters (``%(name)s``), never inside the SQL text.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from django.db import connections, transaction


class DjangoDatabase:
    def __init__(self, using: str = "default") -> None:
        self.using = using

    def query(self, sql: str, params: Mapping[str, Any]) -> Sequence[Mapping[str, Any]]:
        with connections[self.using].cursor() as cursor:
            cursor.execute(sql, dict(params))
            columns = [column[0] for column in cursor.description or ()]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def execute(self, sql: str, params: Mapping[str, Any]) -> int:
        with connections[self.using].cursor() as cursor:
            cursor.execute(sql, dict(params))
            return cursor.rowcount

    def atomic(self):
        return transaction.atomic(using=self.using)
