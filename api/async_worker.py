import time
from concurrent.futures import ThreadPoolExecutor

import requests
from django.conf import settings
from django.db import close_old_connections
from django.utils import timezone

from .models import CallbackStatus, RequestRecord, Status
from .work import do_work

executor = ThreadPoolExecutor(max_workers=settings.ASYNC_MAX_WORKERS)


def submit(record_id):
    executor.submit(process_request, record_id)


def process_request(record_id):
    close_old_connections()

    try:
        record = RequestRecord.objects.get(pk=record_id)

        # --------------------------------------------------
        # 1. Start processing
        # --------------------------------------------------

        record.status = Status.PROCESSING
        record.started_at = timezone.now()

        record.save(
            update_fields=[
                "status",
                "started_at",
            ]
        )

        # --------------------------------------------------
        # 2. Execute shared work
        # --------------------------------------------------

        result = do_work(
            record.payload.get("input", {}),
            record.payload.get("iterations", 1000),
        )

        # --------------------------------------------------
        # 3. Work completed successfully
        # --------------------------------------------------

        record.result = result
        record.completed_at = timezone.now()
        record.status = Status.COMPLETED

        if record.callback_url:
            record.callback_status = CallbackStatus.PENDING

        record.save(
            update_fields=[
                "result",
                "completed_at",
                "status",
                "callback_status",
            ]
        )

        # --------------------------------------------------
        # 4. Deliver callback
        # --------------------------------------------------

        if record.callback_url:
            deliver_callback(record)

    except Exception as exc:
        RequestRecord.objects.filter(pk=record_id).update(
            status=Status.FAILED,
            error=str(exc),
        )

    finally:
        close_old_connections()


def deliver_callback(record):
    last_error = None

    for attempt in range(
        1,
        settings.CALLBACK_MAX_RETRIES + 1,
    ):
        record.callback_attempts = attempt
        record.callback_status = CallbackStatus.RETRYING

        record.save(
            update_fields=[
                "callback_attempts",
                "callback_status",
            ]
        )

        try:
            response = requests.post(
                record.callback_url,
                json={
                    "request_id": str(record.id),
                    "result": record.result,
                },
                timeout=settings.CALLBACK_TIMEOUT_SECONDS,
            )

            response.raise_for_status()

            # Callback successfully delivered.
            record.callback_status = CallbackStatus.DELIVERED
            record.callback_at = timezone.now()

            record.save(
                update_fields=[
                    "callback_status",
                    "callback_at",
                ]
            )

            return

        except requests.RequestException as exc:
            last_error = str(exc)

            if attempt < settings.CALLBACK_MAX_RETRIES:
                time.sleep(settings.CALLBACK_BACKOFF_SECONDS * (2 ** (attempt - 1)))

    # ------------------------------------------------------
    # All callback attempts failed.
    #
    # IMPORTANT:
    # The work itself succeeded, so:
    #
    #     status = COMPLETED
    #
    # Only callback delivery failed:
    #
    #     callback_status = FAILED
    # ------------------------------------------------------

    record.callback_status = CallbackStatus.FAILED
    record.error = last_error or "callback delivery failed"

    record.save(
        update_fields=[
            "callback_status",
            "error",
        ]
    )
