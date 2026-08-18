from django.urls import path
from api.views import healthz, sync_api, async_api, request_list, request_detail

urlpatterns = [
    path("healthz", healthz),
    path("sync", sync_api),
    path("async", async_api),
    path("requests", request_list),
    path("requests/<uuid:request_id>", request_detail),
]
