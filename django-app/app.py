import hashlib
import json
import os
from datetime import datetime, timezone

import django
from django.conf import settings
from django.core.cache import cache
from django.core.wsgi import get_wsgi_application
import random

from django.db import connection, connections
from django.http import HttpResponse
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import path
from django.views.decorators.csrf import csrf_exempt

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

settings.configure(
    DEBUG=False,
    SECRET_KEY="bench-secret-key-not-for-prod",
    ALLOWED_HOSTS=["*"],
    ROOT_URLCONF=__name__,
    MIDDLEWARE=[],
    INSTALLED_APPS=[],
    TEMPLATES=[
        {
            "BACKEND": "django.template.backends.django.DjangoTemplates",
            "DIRS": [os.path.join(BASE_DIR, "templates")],
            "OPTIONS": {
                "loaders": [
                    (
                        "django.template.loaders.cached.Loader",
                        ["django.template.loaders.filesystem.Loader"],
                    )
                ]
            },
        }
    ],
    DATABASES={
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": os.environ.get("BENCH_DB", "/data/bench.db"),
            "CONN_MAX_AGE": 600,
            "OPTIONS": {
                "timeout": 5,
                "init_command": "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL; PRAGMA busy_timeout=5000; PRAGMA foreign_keys=ON;",
            },
        },
        # The TechEmpower-style scenarios run on PostgreSQL.
        "pg": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("PG_DATABASE", "bench"),
            "USER": os.environ.get("PG_USER", "bench"),
            "PASSWORD": os.environ.get("PG_PASSWORD", "bench"),
            "HOST": os.environ.get("PG_HOST", "postgres"),
            "PORT": os.environ.get("PG_PORT", "5432"),
            "CONN_MAX_AGE": 600,
        },
    },
    CACHES={
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "bench-cache",
        }
    },
)

django.setup()


def ping(request):
    return JsonResponse({"ok": True, "stack": "django"})


def user_detail(request, user_id):
    if request.headers.get("X-Api-Key") != "bench-secret":
        return JsonResponse({"error": "unauthorized"}, status=401)
    with connection.cursor() as cur:
        cur.execute("SELECT id, name, email, role FROM users WHERE id = %s LIMIT 1", [user_id])
        row = cur.fetchone()
    if not row:
        return JsonResponse({"error": "not found"}, status=404)
    return JsonResponse({"id": row[0], "name": row[1], "email": row[2], "role": row[3]})


def posts_list(request):
    try:
        page = max(1, int(request.GET.get("page", 1)))
    except ValueError:
        page = 1
    try:
        limit = max(1, min(100, int(request.GET.get("limit", 20))))
    except ValueError:
        limit = 20
    tag = request.GET.get("tag", "rust")
    offset = (page - 1) * limit

    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT p.id, p.title, p.tag, p.views, u.name AS author
            FROM posts p
            INNER JOIN users u ON u.id = p.user_id
            WHERE p.tag = %s
            ORDER BY p.id DESC
            LIMIT %s OFFSET %s
            """,
            [tag, limit, offset],
        )
        items = [
            {"id": r[0], "title": r[1], "tag": r[2], "views": r[3], "author": r[4]}
            for r in cur.fetchall()
        ]
    return JsonResponse({"page": page, "limit": limit, "tag": tag, "count": len(items), "items": items})


@csrf_exempt
def create_order(request):
    if request.method != "POST":
        return JsonResponse({"error": "method not allowed"}, status=405)
    try:
        body = json.loads(request.body)
    except Exception:
        return JsonResponse({"error": "invalid json"}, status=400)

    user_id = body.get("user_id")
    item = body.get("item")
    quantity = body.get("quantity")
    total = body.get("total")

    if (
        not isinstance(user_id, int) or user_id < 1
        or not isinstance(item, str) or not item.strip()
        or not isinstance(quantity, int) or quantity < 1
        or not isinstance(total, (int, float)) or total < 0
    ):
        return JsonResponse({"error": "validation failed"}, status=422)

    now = datetime.now(timezone.utc).isoformat()
    with connection.cursor() as cur:
        cur.execute(
            "INSERT INTO orders (user_id, item, quantity, total, created_at) VALUES (%s, %s, %s, %s, %s)",
            [user_id, item, quantity, total, now],
        )
        order_id = cur.lastrowid
    return JsonResponse({"id": order_id, "status": "created"}, status=201)


def compute_stats():
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT tag, COUNT(*) AS post_count, SUM(views) AS total_views, ROUND(AVG(views), 2) AS avg_views
            FROM posts
            GROUP BY tag
            ORDER BY total_views DESC
            """
        )
        return [
            {"tag": r[0], "post_count": r[1], "total_views": r[2], "avg_views": r[3]}
            for r in cur.fetchall()
        ]


def stats(request):
    nocache = request.GET.get("nocache") == "1"
    if nocache:
        data = compute_stats()
    else:
        data = cache.get("bench:stats")
        if data is None:
            data = compute_stats()
            cache.set("bench:stats", data, 60)
    return JsonResponse({"cached": not nocache, "stats": data})


@csrf_exempt
def hash_payload(request):
    if request.method != "POST":
        return JsonResponse({"error": "method not allowed"}, status=405)
    try:
        body = json.loads(request.body)
        records = body.get("records")
        if not isinstance(records, list):
            raise ValueError("not list")
    except Exception:
        return JsonResponse({"error": "invalid payload"}, status=400)

    acc = ""
    for rec in records:
        s = f"{acc}{rec.get('id', '')}:{rec.get('payload', '')}".encode("utf-8")
        acc = hashlib.sha256(s).hexdigest()
    return JsonResponse({"count": len(records), "digest": acc})


def ssr_page(request):
    try:
        limit = max(1, min(100, int(request.GET.get("limit", 50))))
    except ValueError:
        limit = 50
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT p.id, p.title, p.tag, p.views, u.name AS author
            FROM posts p
            INNER JOIN users u ON u.id = p.user_id
            ORDER BY p.id DESC
            LIMIT %s
            """,
            [limit],
        )
        posts = [
            {"id": r[0], "title": r[1], "tag": r[2], "views": r[3], "author": r[4]}
            for r in cur.fetchall()
        ]
    return render(
        request,
        "ssr.html",
        {"title": "Django SSR Benchmark", "total": len(posts), "posts": posts},
    )



# ---- TechEmpower-style scenarios, on PostgreSQL ----

def te_plaintext(request):
    return HttpResponse("Hello, World!", content_type="text/plain")


def te_json(request):
    return JsonResponse({"message": "Hello, World!"})


def _te_count(request):
    try:
        n = int(request.GET.get("queries", 1))
    except ValueError:
        return 1
    return min(max(n, 1), 500)


def te_db(request):
    wid = random.randint(1, 10000)
    with connections["pg"].cursor() as cur:
        cur.execute("SELECT randomnumber FROM world WHERE id = %s", [wid])
        (num,) = cur.fetchone()
    return JsonResponse({"id": wid, "randomNumber": num})


def te_queries(request):
    out = []
    with connections["pg"].cursor() as cur:
        for _ in range(_te_count(request)):
            wid = random.randint(1, 10000)
            cur.execute("SELECT randomnumber FROM world WHERE id = %s", [wid])
            out.append({"id": wid, "randomNumber": cur.fetchone()[0]})
    return JsonResponse(out, safe=False)


def te_fortunes(request):
    with connections["pg"].cursor() as cur:
        cur.execute("SELECT id, message FROM fortune")
        rows = [{"id": r[0], "message": r[1]} for r in cur.fetchall()]
    rows.append({"id": 0, "message": "Additional fortune added at request time."})
    rows.sort(key=lambda r: r["message"])
    return render(request, "te_fortunes.html", {"fortunes": rows})


def te_updates(request):
    out = []
    with connections["pg"].cursor() as cur:
        for _ in range(_te_count(request)):
            wid = random.randint(1, 10000)
            cur.execute("SELECT randomnumber FROM world WHERE id = %s", [wid])
            cur.fetchone()
            num = random.randint(1, 10000)
            cur.execute("UPDATE world SET randomnumber = %s WHERE id = %s", [num, wid])
            out.append({"id": wid, "randomNumber": num})
    return JsonResponse(out, safe=False)


urlpatterns = [
    path("api/ping", ping),
    path("api/users/<int:user_id>", user_detail),
    path("api/posts", posts_list),
    path("api/orders", create_order),
    path("api/stats", stats),
    path("api/hash", hash_payload),
    path("ssr", ssr_page),
    path("te/plaintext", te_plaintext),
    path("te/json", te_json),
    path("te/db", te_db),
    path("te/queries", te_queries),
    path("te/fortunes", te_fortunes),
    path("te/updates", te_updates),
]

application = get_wsgi_application()
