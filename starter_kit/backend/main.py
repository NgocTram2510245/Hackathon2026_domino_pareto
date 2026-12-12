from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError

from .ai_service import analyze, gemini_key
from .database import check_database, engine, initialize_database
from .schemas import AnalysisResult, DemoRecord

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    try:
        yield
    finally:
        engine.dispose()


app = FastAPI(title="Hackathon Starter Kit", version="0.1.0", lifespan=lifespan)


@app.get("/health")
def health() -> dict[str, str]:
    try:
        check_database()
    except SQLAlchemyError as error:
        raise HTTPException(status_code=503, detail="SQLite unavailable") from error
    return {
        "status": "ok",
        "database": "sqlite",
        "ai_mode": "gemini_configured" if gemini_key() else "fallback",
    }


@app.post("/api/ai/demo", response_model=AnalysisResult)
async def ai_demo(record: DemoRecord, offline: bool = False) -> AnalysisResult:
    return await analyze(record, force_offline=offline)


app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
