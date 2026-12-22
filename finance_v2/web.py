"""Unified LedgerLens dashboard and API server."""

from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from finance_v2.server import app

ROOT_DIR = Path(__file__).resolve().parent.parent
DIST_DIR = ROOT_DIR / "ledgerlens-ui" / "dist"
ASSETS_DIR = DIST_DIR / "assets"

if ASSETS_DIR.is_dir():
    app.mount(
        "/assets",
        StaticFiles(directory=ASSETS_DIR),
        name="dashboard-assets",
    )


@app.get("/dashboard", include_in_schema=False)
def dashboard():
    """Serve the production React dashboard."""

    index_file = DIST_DIR / "index.html"

    if not index_file.is_file():
        raise HTTPException(
            status_code=503,
            detail="Dashboard build is unavailable.",
        )

    return FileResponse(index_file)