from django.conf import settings
from django.http import HttpResponse
from django.urls import include, path, re_path


def spa_index(request):
    index_path = settings.FRONTEND_DIST_DIR / "index.html"
    if index_path.exists():
        return HttpResponse(index_path.read_text(encoding="utf-8"), content_type="text/html")
    return HttpResponse(
        "Frontend not built. Run `npm run build` in frontend/ or use Vite dev server.",
        status=404,
        content_type="text/plain",
    )


urlpatterns = [
    path("api/", include("routing_app.api.urls")),
    re_path(r"^(?!api/).*$", spa_index),
]
