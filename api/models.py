import uuid
from django.db import models


class Mode(models.TextChoices):
    SYNC = "sync", "Sync"
    ASYNC = "async", "Async"


class Status(models.TextChoices):
    QUEUED = "queued", "Queued"
    PROCESSING = "processing", "Processing"
    COMPLETED = "completed", "Completed"
    FAILED = "failed", "Failed"


class CallbackStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    RETRYING = "retrying", "Retrying"
    DELIVERED = "delivered", "Delivered"
    FAILED = "failed", "Failed"


class RequestRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    mode = models.CharField(max_length=10, choices=Mode.choices)
    payload = models.JSONField()
    callback_url = models.URLField(blank=True, null=True)
    status = models.CharField(
        max_length=32, choices=Status.choices, default=Status.QUEUED
    )
    result = models.JSONField(blank=True, null=True)
    error = models.TextField(blank=True, null=True)
    callback_attempts = models.PositiveIntegerField(default=0)
    callback_status = models.CharField(
        max_length=16,
        choices=CallbackStatus.choices,
        blank=True,
        null=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(blank=True, null=True)
    completed_at = models.DateTimeField(blank=True, null=True)
    callback_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ["-created_at"]
