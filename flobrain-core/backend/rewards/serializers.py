
from rest_framework import serializers

from flobrain.sanitize import PlainTextField

from .models import FloCashTransaction, MerchItem, Recognition, Redemption

# Mirrored by the nomination form (website src/lib/api/rewards.ts).
RECOGNITION_TITLE_MAX = 100
RECOGNITION_MESSAGE_MAX = 500


class FloCashTransactionSerializer(serializers.ModelSerializer):
    date = serializers.DateTimeField(source="created_at", read_only=True)
    description = serializers.CharField(source="reason", read_only=True)

    class Meta:
        model = FloCashTransaction
        fields = ["id", "date", "description", "amount"]
        read_only_fields = fields


class MerchItemSerializer(serializers.ModelSerializer):
    imageUrl = serializers.URLField(source="image", read_only=True)

    class Meta:
        model = MerchItem
        fields = ["id", "name", "category", "price", "imageUrl"]
        read_only_fields = fields


class RedemptionSerializer(serializers.ModelSerializer):
    item_name = serializers.CharField(source="item.name", read_only=True)

    class Meta:
        model = Redemption
        fields = [
            "id",
            "item",
            "item_name",
            "price_paid",
            "status",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "item_name",
            "price_paid",
            "status",
            "created_at",
        ]


class NominationSerializer(serializers.Serializer):
    """Body of POST /api/recognitions/. Text is stored as plain text."""

    nominee_id = serializers.UUIDField()
    category = serializers.ChoiceField(choices=Recognition.CATEGORY_CHOICES)
    title = PlainTextField(max_length=RECOGNITION_TITLE_MAX, multiline=False)
    message = PlainTextField(max_length=RECOGNITION_MESSAGE_MAX)
