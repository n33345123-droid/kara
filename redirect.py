# language: Python, file: redirect.py, runtime: Python 3.11+, FastAPI + uvicorn
import os
import time
from urllib.parse import urlparse

from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import RedirectResponse, HTMLResponse
import uvicorn

app = FastAPI()

CF_URL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cf_url.txt")
_CACHE = {"target": None, "mtime": 0.0, "ts": 0.0}
_CACHE_TTL = 1.0


def read_target() -> str | None:
    now = time.time()
    if now - _CACHE["ts"] < _CACHE_TTL:
        return _CACHE["target"]
    _CACHE["ts"] = now

    try:
        if not os.path.exists(CF_URL_FILE):
            _CACHE["target"] = None
            return None

        mtime = os.path.getmtime(CF_URL_FILE)
        if mtime == _CACHE["mtime"] and _CACHE["target"]:
            return _CACHE["target"]

        with open(CF_URL_FILE, "r", encoding="utf-8") as f:
            raw = f.read().strip()
        if not raw:
            _CACHE["target"] = None
            return None

        if not raw.startswith(("http://", "https://")):
            raw = "https://" + raw
        raw = raw.rstrip("/")

        p = urlparse(raw)
        if not p.netloc:
            _CACHE["target"] = None
            return None

        _CACHE["target"] = raw
        _CACHE["mtime"] = mtime
        return raw
    except Exception:
        return _CACHE["target"]


def normalize_path(path: str) -> str:
    segments = []
    for seg in (path or "").split("/"):
        if not seg or seg in (".", ".."):
            continue
        segments.append(seg)
    return "/".join(segments)


def build_url(target: str, path: str, query: str) -> str:
    p = normalize_path(path)
    url = f"{target}/{p}" if p else f"{target}/"
    if query:
        url += "?" + query
    return url


_NOT_READY_HTML = (
    "<!doctype html><html><head><meta charset='utf-8'><title>503</title></head>"
    "<body style='background:#000;color:#fff;font-family:monospace;text-align:center;padding-top:120px'>"
    "<h1 style='color:#ff00ff;letter-spacing:3px'>503</h1>"
    "<p>Cloudflare tunnel not ready.</p>"
    "<p style='color:#888'>Retrying in 5s…</p>"
    "<script>setTimeout(function(){location.reload()},5000)</script>"
    "</body></html>"
)


@app.get("/health")
@app.head("/health")
async def health():
    t = read_target()
    return {"ok": True, "target": t or "unset"}


@app.api_route(
    "/{path:path}",
    methods=["GET", "HEAD", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
)
async def catch_all(request: Request, path: str):
    target = read_target()
    if not target:
        return HTMLResponse(
            _NOT_READY_HTML,
            status_code=503,
            headers={"Retry-After": "5", "Cache-Control": "no-store"},
        )

    url = build_url(target, path, request.url.query)
    code = 302 if request.method in ("GET", "HEAD") else 307
    return RedirectResponse(url=url, status_code=code, headers={"Cache-Control": "no-store"})


@app.websocket("/{path:path}")
async def ws_redirect(websocket: WebSocket):
    await websocket.close(code=1014)


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080, log_level="info")