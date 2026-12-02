from fastapi import FastAPI

app = FastAPI(
    title="KRAFT 3D Manager API",
    version="0.1.0",
)


@app.get("/health", tags=["system"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/v1", tags=["system"])
def api_version() -> dict[str, str]:
    return {"name": "KRAFT 3D Manager API", "version": "0.1.0"}
