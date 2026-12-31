"""``POST {p}/proposals/`` (03-CONTRACTS.md section 9.3). The buddy sends claims and evidence, nothing else."""
from rest_framework import serializers

from flobrain.sanitize import PlainTextField, PlainTextListField
from universal_memory.api.serializers.imports import _NO_ECHO, RejectUnknownFieldsMixin
from universal_memory.models.choices import MemoryKind
from universal_memory.services.domain import MAX_CATEGORY_CHARS, MAX_VALUE_CHARS

MAX_PROPOSALS = 50  # PROPOSED: the contract gives no cap
MAX_QUOTE_CHARS = 500
MAX_EVIDENCE = 10
# A suggestion that tries to set these is refused with the whole call: it is no mistake.
FORBIDDEN = frozenset({"owner", "space", "space_id", "status", "sensitivity", "data_class", "proposed_by_buddy",
                       "import_job", "requires_review", "claim_type", "reviewed_by", "created_by"})


class ProposalSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    candidates = serializers.ListField(child=serializers.DictField(), allow_empty=False, max_length=MAX_PROPOSALS)
    purpose = serializers.RegexField(r"^[a-z_]{1,48}$", required=False, default="propose_memory",
                                     error_messages={"invalid": "Use lower-case letters and _."})

    def validate_candidates(self, items):
        if any(FORBIDDEN & set(item) for item in items):
            raise serializers.ValidationError("A suggestion cannot set owner, space, status or sensitivity.")
        return items


class EvidenceRefSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    conversation_id = serializers.RegexField(r"^[\w.:/-]{1,200}$")
    message_id = serializers.RegexField(r"^[\w.:/-]{1,200}$")
    quote = PlainTextField(max_length=MAX_QUOTE_CHARS)


class ProposalClaimSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    """One suggestion. Invalid ones are counted ``rejected``; the others are still stored."""

    kind = serializers.ChoiceField(choices=MemoryKind.choices, error_messages=_NO_ECHO)
    subject = PlainTextField(max_length=255, multiline=False)
    predicate = PlainTextField(max_length=255, multiline=False)
    value = PlainTextField(max_length=MAX_VALUE_CHARS)
    language = serializers.RegexField(r"^[a-z]{2,3}(-[A-Za-z]{2,4})?$", required=False, default="en")
    confidence = serializers.FloatField(min_value=0, max_value=1, required=False, default=0.5)
    category = PlainTextField(max_length=MAX_CATEGORY_CHARS, multiline=False, required=False, default="")
    tags = PlainTextListField(item_max_length=64, max_items=20, required=False, default=list)
    evidence = EvidenceRefSerializer(many=True, allow_empty=False, max_length=MAX_EVIDENCE)


def checked_claim(item: dict, buddy_id: str) -> dict | None:
    """The candidate fields of one suggestion, or None. Evidence is kept as the buddy sent it, marked
    ``verified: false``: FloBrain has no copy of the buddy's conversation to check the quote against."""
    claim = ProposalClaimSerializer(data=item)
    if not claim.is_valid():
        return None
    data = dict(claim.validated_data)
    data["category"] = " ".join(data["category"].split())
    data["tags"] = list(dict.fromkeys(tag.strip() for tag in data["tags"] if tag.strip()))[:20]
    data["evidence"] = [
        {"record_id": f"buddy:{buddy_id}:{ref['conversation_id']}", "conversation_id": ref["conversation_id"],
         "message_id": ref["message_id"], "provider": "other", "span_start": 0, "span_end": len(ref["quote"]),
         "quote": ref["quote"], "verified": False, "buddy_id": buddy_id}
        for ref in data["evidence"]
    ]
    return data
