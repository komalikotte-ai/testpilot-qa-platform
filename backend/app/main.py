from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.db.session import Base, engine
from app.models import entities  # noqa: F401 - register models
from app.api.routes import health, suites, cases, runs, analytics, failure_analysis, case_health, quality_gates

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.app_name,
    description="Manage QA suites, browser smoke tests, and execution results.",
    version="1.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(health.router)
app.include_router(suites.router)
app.include_router(cases.router)
app.include_router(runs.router)
app.include_router(analytics.router)
app.include_router(failure_analysis.router)
app.include_router(case_health.router)
app.include_router(quality_gates.router)


@app.get("/")
def root():
    return {"message": "Welcome to TestPilot QA Platform", "status": "running", "version": app.version}
