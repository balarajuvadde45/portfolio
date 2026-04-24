"""
API routes for the Portfolio Agent.
Handles resume upload, processing, preview, and download.
"""

import logging
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import HTMLResponse, Response

from app.config import settings
from app.services.file_parser import parse_file
from app.services.ai_extractor import extract_resume_data
from app.services.portfolio_generator import generate_portfolio_html, generate_portfolio_zip

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["Portfolio"])


@router.post("/preview", response_class=HTMLResponse)
async def preview_portfolio(
    file: UploadFile = File(..., description="Resume file (PDF, DOCX, or TXT)"),
    context: str = Form(default="", description="Additional context or preferences from the user")
):
    """
    Upload a resume and get an HTML preview of the generated portfolio.
    The HTML is fully self-contained with inline CSS and JS.
    """
    try:
        # Validate file type
        if not file.filename:
            raise HTTPException(status_code=400, detail="No file uploaded")

        ext = "." + file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
        if ext not in settings.ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(settings.ALLOWED_EXTENSIONS)}"
            )

        # Read file
        file_bytes = await file.read()
        if len(file_bytes) > settings.max_file_size_bytes:
            raise HTTPException(
                status_code=400,
                detail=f"File too large. Maximum size is {settings.MAX_FILE_SIZE_MB}MB"
            )

        logger.info(f"Processing file: {file.filename} ({len(file_bytes)} bytes)")

        # Step 1: Extract text from file
        resume_text = parse_file(file.filename, file_bytes)
        if not resume_text.strip():
            raise HTTPException(
                status_code=400,
                detail="Could not extract any text from the uploaded file. Please ensure it contains readable text."
            )
        logger.info(f"Extracted {len(resume_text)} characters from resume")

        # Step 2: AI extraction to structured data
        resume_data = await extract_resume_data(resume_text, context)
        logger.info(f"Successfully extracted data for: {resume_data.contact.name}")

        # Step 3: Generate portfolio HTML (inline CSS/JS for preview)
        html = generate_portfolio_html(resume_data)

        return HTMLResponse(content=html)

    except HTTPException:
        raise
    except ValueError as e:
        logger.error(f"Validation error: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error generating portfolio: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to generate portfolio: {str(e)}")


@router.post("/generate")
async def generate_portfolio(
    file: UploadFile = File(..., description="Resume file (PDF, DOCX, or TXT)"),
    context: str = Form(default="", description="Additional context or preferences from the user")
):
    """
    Upload a resume and download the generated portfolio as a ZIP file.
    The ZIP contains index.html, style.css, and script.js.
    """
    try:
        # Validate file type
        if not file.filename:
            raise HTTPException(status_code=400, detail="No file uploaded")

        ext = "." + file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
        if ext not in settings.ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(settings.ALLOWED_EXTENSIONS)}"
            )

        # Read file
        file_bytes = await file.read()
        if len(file_bytes) > settings.max_file_size_bytes:
            raise HTTPException(
                status_code=400,
                detail=f"File too large. Maximum size is {settings.MAX_FILE_SIZE_MB}MB"
            )

        logger.info(f"Processing file for download: {file.filename} ({len(file_bytes)} bytes)")

        # Step 1: Extract text from file
        resume_text = parse_file(file.filename, file_bytes)
        if not resume_text.strip():
            raise HTTPException(
                status_code=400,
                detail="Could not extract any text from the uploaded file."
            )

        # Step 2: AI extraction
        resume_data = await extract_resume_data(resume_text, context)
        logger.info(f"Successfully extracted data for: {resume_data.contact.name}")

        # Step 3: Generate ZIP
        zip_bytes = generate_portfolio_zip(resume_data)

        # Create a safe filename
        safe_name = resume_data.contact.name.replace(" ", "_").lower() if resume_data.contact.name else "portfolio"
        filename = f"{safe_name}_portfolio.zip"

        return Response(
            content=zip_bytes,
            media_type="application/zip",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"'
            }
        )

    except HTTPException:
        raise
    except ValueError as e:
        logger.error(f"Validation error: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error generating portfolio: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to generate portfolio: {str(e)}")
