"""
Portfolio Generator V3 — Jinja2 Template Rendering.

Uses hand-crafted, production-tested templates with:
- GSAP ScrollTrigger animations
- Canvas particle backgrounds
- Typed.js hero text
- Custom cursor
- Fully responsive design

The AI customizes colors/fonts via ThemeConfig → CSS custom properties.
All interactivity is GUARANTEED because it's hand-crafted, not LLM-generated.
"""

import io
import json
import uuid
import shutil
import zipfile
import logging
from pathlib import Path
from jinja2 import Environment, FileSystemLoader

from app.config import settings
from app.models.resume import ResumeData
from app.models.theme import ThemeConfig

logger = logging.getLogger(__name__)

# Template directory
TEMPLATE_DIR = Path(__file__).parent.parent.parent / "templates" / "premium"


def _build_typed_strings(resume_data: ResumeData) -> str:
    """Build the JSON array of strings for Typed.js."""
    strings = []

    if resume_data.contact.title:
        strings.append(resume_data.contact.title)

    # Add a few skill-based titles
    skills = resume_data.skills[:5] if resume_data.skills else []
    if len(resume_data.experience) > 0 and resume_data.experience[0].role:
        role = resume_data.experience[0].role
        if role not in strings:
            strings.append(role)

    if resume_data.tagline and resume_data.tagline not in strings:
        strings.append(resume_data.tagline)

    if not strings:
        strings = ["Developer", "Engineer", "Creator"]

    return json.dumps(strings)


def render_portfolio(
    resume_data: ResumeData,
    theme: ThemeConfig,
    inline: bool = False
) -> str:
    """
    Render the portfolio HTML using the premium Jinja2 template.

    Args:
        resume_data: Extracted resume data
        theme: AI-generated theme configuration
        inline: If True, inline CSS and JS into the HTML (for iframe preview)

    Returns:
        Complete HTML string
    """
    from markupsafe import Markup

    env = Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        autoescape=False  # Template is ours, not user-generated content
    )
    template = env.get_template("index.html")

    # Read CSS and JS for inline mode
    inline_css = None
    inline_js = None
    if inline:
        css_path = TEMPLATE_DIR / "style.css"
        js_path = TEMPLATE_DIR / "main.js"
        inline_css = css_path.read_text(encoding="utf-8") if css_path.exists() else ""
        inline_js = js_path.read_text(encoding="utf-8") if js_path.exists() else ""

    # Build typed.js strings
    typed_strings = _build_typed_strings(resume_data)

    html = template.render(
        data=resume_data,
        theme=theme,
        typed_strings=typed_strings,
        inline_css=inline_css,
        inline_js=inline_js
    )

    return html


def save_portfolio(resume_data: ResumeData, theme: ThemeConfig) -> str:
    """
    Generate and save the portfolio to local disk.

    Creates:
        generated/{portfolio_id}/index.html
        generated/{portfolio_id}/style.css
        generated/{portfolio_id}/main.js

    Returns:
        portfolio_id for accessing the generated files
    """
    portfolio_id = str(uuid.uuid4())[:12]

    settings.ensure_generated_dir()
    output_dir = settings.GENERATED_DIR / portfolio_id
    output_dir.mkdir(parents=True, exist_ok=True)

    # Render HTML (with external CSS/JS links)
    html = render_portfolio(resume_data, theme, inline=False)
    (output_dir / "index.html").write_text(html, encoding="utf-8")

    # Copy the static CSS and JS files
    shutil.copy2(TEMPLATE_DIR / "style.css", output_dir / "style.css")
    shutil.copy2(TEMPLATE_DIR / "main.js", output_dir / "main.js")

    logger.info(f"Portfolio saved to: {output_dir}")
    return portfolio_id


def create_zip_from_disk(portfolio_id: str) -> bytes:
    """
    Create a ZIP from files already saved to disk.
    No re-processing needed.
    """
    portfolio_dir = settings.GENERATED_DIR / portfolio_id
    zip_buffer = io.BytesIO()

    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for filename in ["index.html", "style.css", "main.js"]:
            filepath = portfolio_dir / filename
            if filepath.exists():
                zf.writestr(f"portfolio/{filename}", filepath.read_text(encoding="utf-8"))

    zip_buffer.seek(0)
    return zip_buffer.getvalue()

