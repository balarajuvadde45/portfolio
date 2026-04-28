"""
API routes for Portfolio Agent V3.
Pipeline: Extract resume -> Generate theme -> Render template -> Save to disk.
Returns portfolio_id for preview via iframe and download via ZIP.
"""

import logging
import time

from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import Response, JSONResponse

from app.config import settings
from app.services.file_parser import parse_file
from app.services.ai_extractor import extract_resume_data
from app.services.design_agent import generate_theme
from app.services.portfolio_generator import save_portfolio, create_zip_from_disk, get_all_templates

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["Portfolio"])


async def _validate_and_extract_text(file: UploadFile) -> str:
    """Validate file and extract text."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file uploaded")

    ext = "." + file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(settings.ALLOWED_EXTENSIONS)}"
        )

    file_bytes = await file.read()
    if len(file_bytes) > settings.max_file_size_bytes:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size is {settings.MAX_FILE_SIZE_MB}MB"
        )

    logger.info(f"Processing: {file.filename} ({len(file_bytes)} bytes)")

    resume_text = parse_file(file.filename, file_bytes)
    if not resume_text.strip():
        raise HTTPException(status_code=400, detail="Could not extract text from the file.")

    return resume_text


@router.get("/templates")
async def list_templates():
    """
    Get all available templates with metadata.
    Returns JSON array: [{ key, name, description, category, preview_url }, ...]
    """
    try:
        templates = get_all_templates()
        return JSONResponse(content=[
            {
                "key": t.key,
                "name": t.name,
                "description": t.description,
                "category": t.category,
                "preview_url": t.preview_url
            }
            for t in templates
        ])
    except Exception as e:
        logger.error(f"Error fetching templates: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/generate")
async def generate_portfolio(
    file: UploadFile = File(...),
    context: str = Form(default=""),
    template_key: str = Form(default="premium")
):
    """
    Generate a portfolio from a resume.
    Returns JSON: { portfolio_id, name, title }
    The portfolio is saved to disk and can be previewed/downloaded.
    """
    try:
        request_start = time.perf_counter()
        resume_text = await _validate_and_extract_text(file)

        # Step 1: Extract data
        logger.info("=" * 50)
        logger.info("STEP 1: Extracting resume data")
        step_start = time.perf_counter()
        resume_data = await extract_resume_data(resume_text, context)
        logger.info("STEP 1 completed in %.2fs", time.perf_counter() - step_start)
        logger.info(f"  -> {resume_data.contact.name} | {resume_data.contact.title}")
        logger.info(
            "  -> Extracted counts: skills=%s, experience=%s, education=%s, projects=%s, certifications=%s",
            len(resume_data.skills),
            len(resume_data.experience),
            len(resume_data.education),
            len(resume_data.projects),
            len(resume_data.certifications),
        )

        # Step 2: Generate theme
        logger.info("=" * 50)
        logger.info("STEP 2: Design Agent generating theme")
        step_start = time.perf_counter()
        theme = await generate_theme(resume_data, context)
        logger.info("STEP 2 completed in %.2fs", time.perf_counter() - step_start)
        logger.info(f"  -> {theme.primary} / {theme.accent}")

        # Step 3: Render + save to disk
        step_start = time.perf_counter()
        portfolio_id = save_portfolio(resume_data, theme, template_key=template_key, user_context=context)
        logger.info("STEP 3 completed in %.2fs", time.perf_counter() - step_start)
        logger.info(f"  -> Saved: generated/{portfolio_id}/ (template: {template_key})")

        total_time = time.perf_counter() - request_start
        logger.info("TOTAL generation time: %.2fs", total_time)

        return JSONResponse(content={
            "portfolio_id": portfolio_id,
            "name": resume_data.contact.name or "Portfolio",
            "title": resume_data.contact.title or ""
        })

    except HTTPException:
        raise
    except TimeoutError as e:
        logger.error(f"Timeout error: {e}")
        raise HTTPException(status_code=504, detail=str(e))
    except ValueError as e:
        logger.error(f"Validation error: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/download/{portfolio_id}")
async def download_portfolio(portfolio_id: str):
    """Download a previously generated portfolio as ZIP."""
    portfolio_dir = settings.GENERATED_DIR / portfolio_id
    if not portfolio_dir.exists():
        raise HTTPException(status_code=404, detail="Portfolio not found")

    zip_bytes = create_zip_from_disk(portfolio_id)

    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="portfolio_{portfolio_id}.zip"'}
    )


# Portfolio serving is handled by StaticFiles mount at /portfolio/ in main.py
# GET /portfolio/{id}/ -> serves index.html
# GET /portfolio/{id}/style.css -> serves style.css
# GET /portfolio/{id}/main.js or /portfolio/{id}/script.js -> serves template JS asset
