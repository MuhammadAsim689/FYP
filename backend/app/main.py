import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import CORS_LOCALHOST_REGEX, CORS_ORIGINS, RISK_THRESHOLD, THRESHOLD_NOTE
from .ml import registry
from .routers import (academics, alerts, attendance_sheet, auth, feedback, imports, models, placements, predict,
                      records, reports, students)

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    registry.load_all()  # fail fast if the XGBoost file is missing/incompatible; Random Forest is optional
    yield


app = FastAPI(title="AI Student Performance API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_origin_regex=CORS_LOCALHOST_REGEX,
    allow_credentials=False,  # auth uses a Bearer header, not cookies
    allow_methods=["*"],
    allow_headers=["*"],
)


# The React app reads `error` from failed responses.
@app.exception_handler(HTTPException)
async def http_error(_: Request, exc: HTTPException):
    return JSONResponse({"error": exc.detail}, status_code=exc.status_code, headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError):
    problems = []
    for e in exc.errors():
        field = ".".join(str(p) for p in e["loc"] if p not in ("body", "query", "path"))
        problems.append(f"{field}: {e['msg']}" if field else e["msg"])
    return JSONResponse({"error": "; ".join(problems) or "Invalid request."}, status_code=422)


@app.get("/api/health")
def health():
    return {"status": "ok", "model_loaded": registry.ready, "models_available": registry.available_keys(), "threshold": RISK_THRESHOLD, "threshold_note": THRESHOLD_NOTE}


for module in (auth, students, academics, records, attendance_sheet, reports, predict, alerts, models, feedback,
               placements, imports):
    app.include_router(module.router)
