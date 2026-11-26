"""Room booking prototype - MULTI-SERVICE variant: the FRONTEND.

Serves only the browser page (HTML, CSS, JavaScript). It holds no data
and no rules. config.js tells the page where the two APIs live.

Run:  uv run uvicorn server:app --port 8100   (from this folder)
Open: http://localhost:8100
"""
import json
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

HERE = Path(__file__).parent
BOOKING_URL = os.environ.get("BOOKING_URL", "http://localhost:8101")
NOTIFY_URL = os.environ.get("NOTIFY_URL", "http://localhost:8102")

app = FastAPI(title="Room booking - frontend")


@app.get("/static/config.js")
def config():
    cfg = {"variant": "Multi-service: frontend + booking API + notification API",
           "api": f"{BOOKING_URL}/api", "feed": f"{NOTIFY_URL}/confirmations"}
    return Response(f"window.APP_CONFIG = {json.dumps(cfg)};\n",
                    media_type="application/javascript")


app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")


@app.get("/")
def page():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/health")
def health():
    return {"status": "ok", "component": "frontend"}
