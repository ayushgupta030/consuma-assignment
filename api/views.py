from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from .async_worker import submit
from .models import RequestRecord, Status, Mode
from .security import validate_callback_url
from .work import do_work


def serialize(r):
    return {
        "id": str(r.id),
        "mode": r.mode,
        "status": r.status,
        "payload": r.payload,
        "result": r.result,
        "callback_url": r.callback_url,
        "callback_attempts": r.callback_attempts,
        "callback_status": r.callback_status,
        "error": r.error,
        "created_at": r.created_at,
        "started_at": r.started_at,
        "completed_at": r.completed_at,
        "callback_at": r.callback_at,
    }


@api_view(["GET"])
def healthz(request):
    return Response({"status": "ok"})


@api_view(["POST"])
def sync_api(request):
    try:
        r = RequestRecord.objects.create(
            mode=Mode.SYNC,
            payload=request.data,
            status=Status.PROCESSING,
            started_at=timezone.now(),
        )
        r.result = do_work(
            request.data.get("input", {}), request.data.get("iterations", 1000)
        )
        r.status = Status.COMPLETED
        r.completed_at = timezone.now()
        r.save(update_fields=["result", "status", "completed_at"])
        return Response({"request_id": str(r.id), "result": r.result})
    except Exception as exc:
        return Response({"error": str(exc)}, status=400)


@api_view(["POST"])
def async_api(request):
    callback = request.data.get("callback_url")
    if not callback:
        return Response({"error": "callback_url is required"}, status=400)
    try:
        validate_callback_url(callback)
        r = RequestRecord.objects.create(
            mode=Mode.ASYNC,
            payload=request.data,
            callback_url=callback,
            status=Status.QUEUED,
        )
        submit(r.id)
        return Response({"request_id": str(r.id), "status": Status.QUEUED}, status=202)
    except ValueError as exc:
        return Response({"error": str(exc)}, status=400)


@api_view(["GET"])
def request_list(request):
    mode = request.GET.get("mode")
    limit = min(int(request.GET.get("limit", 50)), 200)
    qs = RequestRecord.objects.all()
    if mode:
        if mode not in {Mode.SYNC, Mode.ASYNC}:
            return Response({"error": "mode must be sync or async"}, status=400)
        qs = qs.filter(mode=mode)
    return Response([serialize(x) for x in qs[:limit]])


@api_view(["GET"])
def request_detail(request, request_id):
    try:
        return Response(serialize(RequestRecord.objects.get(pk=request_id)))
    except RequestRecord.DoesNotExist:
        return Response({"error": "request not found"}, status=404)
