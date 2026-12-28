"""Value sets shared by more than one model (03-CONTRACTS.md section 3)."""
from django.db import models


class Provider(models.TextChoices):
    CHATGPT = "chatgpt"
    CLAUDE = "claude"
    GEMINI = "gemini"
    FLOBRAIN = "flobrain"
    OTHER = "other"


class Sensitivity(models.TextChoices):
    NORMAL = "normal"
    SENSITIVE = "sensitive"
    PRIVATE_ONLY = "private_only"


class MemoryKind(models.TextChoices):
    PREFERENCE = "preference"
    DECISION = "decision"
    GOAL = "goal"
    PROJECT = "project"
    FACT = "fact"
    RELATIONSHIP = "relationship"
    CONSTRAINT = "constraint"
    SKILL = "skill"
    ACTIVITY = "activity"
    OTHER = "other"
