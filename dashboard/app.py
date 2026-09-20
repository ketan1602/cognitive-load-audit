from __future__ import annotations

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from dashboard.routes.demo import router as demo_router
from dashboard.routes.eval import router as eval_router
from dashboard.routes.home import router as home_router
from dashboard.routes.metrics import router as metrics_router

app = FastAPI(title="Cognitive Load Audit — Article 08")

app.include_router(home_router)
app.include_router(demo_router)
app.include_router(metrics_router)
app.include_router(eval_router)

app.mount("/", StaticFiles(directory="dashboard/static", html=True), name="static")
