"""
Portfolio Agent — Main Application Entry Point

An AI-powered agent that transforms resumes into stunning portfolio websites.
Upload a resume (PDF, DOCX, or TXT), and the agent will parse it using OpenAI,
extract structured data, and generate a modern, responsive portfolio site.
"""

import logging
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router as api_router

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="Portfolio Agent",
    description="AI-powered resume-to-portfolio generator",
    version="1.0.0"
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

# Include API routes
app.include_router(api_router)


@app.get("/", response_class=FileResponse)
async def serve_ui():
    """Serve the upload UI."""
    return FileResponse("static/index.html")


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "Portfolio Agent"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
