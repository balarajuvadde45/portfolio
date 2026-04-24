"""
Portfolio Generator module.
Renders portfolio HTML from resume data using Jinja2 templates
and bundles everything into a downloadable ZIP.
"""

import io
import zipfile
import logging
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from app.models.resume import ResumeData

logger = logging.getLogger(__name__)

# Template directory
TEMPLATE_DIR = Path(__file__).parent.parent.parent / "templates" / "portfolio"


def _get_jinja_env() -> Environment:
    """Create and configure Jinja2 environment."""
    return Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        autoescape=True
    )


def generate_portfolio_html(resume_data: ResumeData) -> str:
    """
    Render the portfolio HTML from resume data.
    
    Args:
        resume_data: Validated resume data
        
    Returns:
        Complete HTML string of the portfolio
    """
    env = _get_jinja_env()
    template = env.get_template("index.html")

    # Read CSS and JS to inline them for standalone HTML
    css_path = TEMPLATE_DIR / "style.css"
    js_path = TEMPLATE_DIR / "script.js"

    css_content = css_path.read_text(encoding="utf-8") if css_path.exists() else ""
    js_content = js_path.read_text(encoding="utf-8") if js_path.exists() else ""

    html = template.render(
        data=resume_data,
        inline_css=css_content,
        inline_js=js_content
    )

    return html


def generate_portfolio_zip(resume_data: ResumeData) -> bytes:
    """
    Generate a complete portfolio as a ZIP file.
    
    The ZIP contains:
    - index.html (with external CSS/JS links)
    - style.css
    - script.js
    
    Args:
        resume_data: Validated resume data
        
    Returns:
        ZIP file as bytes
    """
    env = _get_jinja_env()
    template = env.get_template("index.html")

    # Read CSS and JS
    css_path = TEMPLATE_DIR / "style.css"
    js_path = TEMPLATE_DIR / "script.js"

    css_content = css_path.read_text(encoding="utf-8") if css_path.exists() else ""
    js_content = js_path.read_text(encoding="utf-8") if js_path.exists() else ""

    # For ZIP version, render with external file references
    html = template.render(
        data=resume_data,
        inline_css=None,  # Will use <link> tag instead
        inline_js=None    # Will use <script src> instead
    )

    # Create ZIP in memory
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("portfolio/index.html", html)
        zf.writestr("portfolio/style.css", css_content)
        zf.writestr("portfolio/script.js", js_content)

    zip_buffer.seek(0)
    return zip_buffer.getvalue()
