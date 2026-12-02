from fastapi import FastAPI

from app.api.routes.auth_router import auth_router
from app.api.routes.module_a import router as module_a_router
from app.api.routes.module_b import router as module_b_router
from app.api.routes.production import router as production_router
from app.api.routes.production_sessions import router as production_sessions_router
from app.api.routes.quality_control import router as quality_control_router

app = FastAPI(
    title="KRAFT 3D Manager API",
    version="0.1.0",
)

app.include_router(auth_router, prefix="/api/v1")
app.include_router(module_a_router, prefix="/api/v1")
app.include_router(module_b_router, prefix="/api/v1")
app.include_router(production_router, prefix="/api/v1")
app.include_router(production_sessions_router, prefix="/api/v1")
app.include_router(quality_control_router, prefix="/api/v1")


@app.get("/health", tags=["system"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/v1", tags=["system"])
def api_version() -> dict[str, str]:
    return {"name": "KRAFT 3D Manager API", "version": "0.1.0"}
