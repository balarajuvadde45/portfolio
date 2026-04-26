"""
Portfolio Agent V3 — Main Application Entry Point

An AI agent that transforms resumes into unique, interactive portfolio websites.
Pipeline: Extract → Design → Render Jinja2 template → Save to disk.
Generated portfolios are served as real websites from /portfolio/{id}/.
"""

import logging
from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router as api_router
from app.config import settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

logger = logging.getLogger(__name__)

# Ensure generated directory exists
settings.ensure_generated_dir()

# Create FastAPI app
app = FastAPI(
    title="Portfolio Agent",
    description="AI agent that generates unique, interactive portfolio websites from resumes",
    version="3.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files for the upload UI
app.mount("/static", StaticFiles(directory="static"), name="static")

# Mount generated portfolios — serves /portfolio/{id}/index.html, style.css, main.js
# html=True means /portfolio/{id}/ will serve index.html automatically
app.mount("/portfolio", StaticFiles(directory=str(settings.GENERATED_DIR), html=True), name="portfolios")

# Include API routes
app.include_router(api_router)


@app.get("/", response_class=FileResponse)
async def serve_ui():
    """Serve the upload UI."""
    return FileResponse("static/index.html")


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "Portfolio Agent",
        "version": "3.0.0",
        "generated_dir": str(settings.GENERATED_DIR)
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8001, reload=True)
