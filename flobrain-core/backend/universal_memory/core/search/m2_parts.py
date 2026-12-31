"""Two pieces of M2's library that the search needs, copied unchanged from multi-modal-perception #44
(commit 0ac16048): ``clean`` from ``memory/imports/files.py`` and ``RankItem`` from ``memory/ranking/rerank.py``.

The rest of those two files is the AI service's part (file import, the reranker model) and stays there.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

_UNSTORABLE = re.compile("[\x00\ud800-\udfff]")  # not valid in UTF-8 text columns


def clean(text: str) -> str:
    return _UNSTORABLE.sub("\ufffd", text).strip()


@dataclass(frozen=True)
class RankItem:
    key: str
    text: str
    may_leave: bool  # False for private-only or regulated text: it is never sent to the model
