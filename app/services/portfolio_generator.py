"""
Portfolio generator.

Renders one of the supported template families and copies matching static assets.
Template selection is based on resume signals + optional user design preferences.
"""

import hashlib
import io
import json
import logging
import re
import shutil
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from app.config import settings
from app.models.resume import ResumeData
from app.models.theme import ThemeConfig

logger = logging.getLogger(__name__)

TEMPLATES_BASE_DIR = Path(__file__).parent.parent.parent / "templates"
PORTFOLIO_META_FILE = "meta.json"


@dataclass(frozen=True)
class TemplateSpec:
    key: str
    name: str
    description: str
    directory: Path
    script_file: str
    preview_url: str
    category: str


TEMPLATE_REGISTRY: dict[str, TemplateSpec] = {
    "premium": TemplateSpec(
        key="premium",
        name="Premium",
        description="Modern dark design with glassmorphism and smooth animations",
        directory=TEMPLATES_BASE_DIR / "premium",
        script_file="main.js",
        preview_url="/static/previews/premium.png",
        category="Modern",
    ),
    "portfolio": TemplateSpec(
        key="portfolio",
        name="Portfolio",
        description="Clean and minimal design focused on content clarity",
        directory=TEMPLATES_BASE_DIR / "portfolio",
        script_file="script.js",
        preview_url="/static/previews/portfolio.png",
        category="Minimal",
    ),
    "modern-bold": TemplateSpec(
        key="modern-bold",
        name="Modern Bold",
        description="Vibrant colors with geometric shapes and bold typography",
        directory=TEMPLATES_BASE_DIR / "premium",
        script_file="main.js",
        preview_url="/static/previews/modern-bold.png",
        category="Modern",
    ),
    "minimalist": TemplateSpec(
        key="minimalist",
        name="Minimalist",
        description="Ultra-clean design with typography-first approach",
        directory=TEMPLATES_BASE_DIR / "portfolio",
        script_file="script.js",
        preview_url="/static/previews/minimalist.png",
        category="Minimal",
    ),
    "professional": TemplateSpec(
        key="professional",
        name="Professional",
        description="Corporate and formal design for business professionals",
        directory=TEMPLATES_BASE_DIR / "portfolio",
        script_file="script.js",
        preview_url="/static/previews/professional.png",
        category="Corporate",
    ),
    "creative": TemplateSpec(
        key="creative",
        name="Creative",
        description="Colorful and artistic design for creative professionals",
        directory=TEMPLATES_BASE_DIR / "premium",
        script_file="main.js",
        preview_url="/static/previews/creative.png",
        category="Creative",
    ),
    "developer": TemplateSpec(
        key="developer",
        name="Developer",
        description="Code-focused dark design with technical aesthetics",
        directory=TEMPLATES_BASE_DIR / "premium",
        script_file="main.js",
        preview_url="/static/previews/developer.png",
        category="Technical",
    ),
    "startup": TemplateSpec(
        key="startup",
        name="Startup",
        description="Trendy design with gradient effects and modern feel",
        directory=TEMPLATES_BASE_DIR / "premium",
        script_file="main.js",
        preview_url="/static/previews/startup.png",
        category="Modern",
    ),
    "technical": TemplateSpec(
        key="technical",
        name="Technical",
        description="Engineering-focused with structured layout and clear hierarchy",
        directory=TEMPLATES_BASE_DIR / "portfolio",
        script_file="script.js",
        preview_url="/static/previews/technical.png",
        category="Technical",
    ),
    "elegant": TemplateSpec(
        key="elegant",
        name="Elegant",
        description="Luxury feel with sophisticated design and refined aesthetics",
        directory=TEMPLATES_BASE_DIR / "premium",
        script_file="main.js",
        preview_url="/static/previews/elegant.png",
        category="Luxury",
    ),
    "dynamic": TemplateSpec(
        key="dynamic",
        name="Dynamic",
        description="Animated and interactive design with engaging transitions",
        directory=TEMPLATES_BASE_DIR / "premium",
        script_file="main.js",
        preview_url="/static/previews/dynamic.png",
        category="Interactive",
    ),
    "retro": TemplateSpec(
        key="retro",
        name="Retro",
        description="Vintage aesthetic with nostalgic design elements",
        directory=TEMPLATES_BASE_DIR / "premium",
        script_file="main.js",
        preview_url="/static/previews/retro.png",
        category="Classic",
    ),
}

def _build_typed_strings(resume_data: ResumeData) -> str:
    """Build the JSON array of strings for typed hero animations."""
    strings: list[str] = []

    if resume_data.contact.title:
        strings.append(resume_data.contact.title)

    if resume_data.experience and resume_data.experience[0].role:
        role = resume_data.experience[0].role
        if role not in strings:
            strings.append(role)

    if resume_data.tagline and resume_data.tagline not in strings:
        strings.append(resume_data.tagline)

    if not strings:
        strings = ["Developer", "Engineer", "Creator"]

    return json.dumps(strings)


def _normalize_portfolio_url(value: str) -> str:
    if not value or not isinstance(value, str):
        return ""
    cleaned = value.strip()
    if not cleaned:
        return ""
    if re.match(r'^(mailto:|tel:|https?://)', cleaned, flags=re.IGNORECASE):
        return cleaned
    if cleaned.startswith("www."):
        return f"https://{cleaned}"
    if re.match(r'^[A-Za-z0-9.-]+\.[A-Za-z]{2,}(/.*)?$', cleaned):
        return f"https://{cleaned}"
    return cleaned


def _ensure_contact_links(resume_data: ResumeData) -> None:
    contact = resume_data.contact
    contact.linkedin = _normalize_portfolio_url(contact.linkedin)
    contact.github = _normalize_portfolio_url(contact.github)
    contact.website = _normalize_portfolio_url(contact.website)
    contact.twitter = _normalize_portfolio_url(contact.twitter)

    if contact.email and isinstance(contact.email, str):
        email_value = contact.email.strip()
        if email_value.lower().startswith("mailto:"):
            email_value = email_value.split(":", 1)[1]
        contact.email = email_value


def _resolve_template(template_key: str) -> TemplateSpec:
    """Resolve template by key, raise KeyError if not found."""
    if template_key not in TEMPLATE_REGISTRY:
        raise KeyError(f"Template '{template_key}' not found. Available: {list(TEMPLATE_REGISTRY.keys())}")
    return TEMPLATE_REGISTRY[template_key]


def get_all_templates() -> list[TemplateSpec]:
    """Get all available templates with metadata for preview display."""
    return list(TEMPLATE_REGISTRY.values())


def render_portfolio(
    resume_data: ResumeData,
    theme: ThemeConfig,
    template_key: str,
    inline: bool = False,
) -> str:
    """
    Render portfolio HTML from the specified template.

    Args:
        resume_data: Extracted resume data.
        theme: Theme values used as CSS variables.
        template_key: Explicit template key (required).
        inline: If True, inline CSS and JS into HTML.

    Returns:
        Rendered HTML string.
    """
    template_spec = _resolve_template(template_key)

    env = Environment(
        loader=FileSystemLoader(str(template_spec.directory)),
        autoescape=False,
    )
    template = env.get_template("index.html")

    inline_css = None
    inline_js = None
    if inline:
        css_path = template_spec.directory / "style.css"
        js_path = template_spec.directory / template_spec.script_file
        inline_css = css_path.read_text(encoding="utf-8") if css_path.exists() else ""
        inline_js = js_path.read_text(encoding="utf-8") if js_path.exists() else ""

    _ensure_contact_links(resume_data)
    typed_strings = _build_typed_strings(resume_data)

    return template.render(
        data=resume_data,
        theme=theme,
        typed_strings=typed_strings,
        template_key=template_key,
        inline_css=inline_css,
        inline_js=inline_js,
    )


def save_portfolio(
    resume_data: ResumeData,
    theme: ThemeConfig,
    template_key: str,
    user_context: str = "",
) -> str:
    """
    Generate and save a portfolio to disk.

    Args:
        resume_data: Resume data.
        theme: Theme configuration.
        template_key: The template to use (explicit selection).
        user_context: Optional user context for logging.

    Creates:
        generated/{portfolio_id}/index.html
        generated/{portfolio_id}/style.css
        generated/{portfolio_id}/{script_file}
        generated/{portfolio_id}/meta.json

    Returns:
        portfolio_id for serving and download.
    """
    portfolio_id = str(uuid.uuid4())[:12]
    template_spec = _resolve_template(template_key)

    settings.ensure_generated_dir()
    output_dir = settings.GENERATED_DIR / portfolio_id
    output_dir.mkdir(parents=True, exist_ok=True)

    html = render_portfolio(
        resume_data=resume_data,
        theme=theme,
        template_key=template_spec.key,
    )
    (output_dir / "index.html").write_text(html, encoding="utf-8")

    shutil.copy2(template_spec.directory / "style.css", output_dir / "style.css")
    shutil.copy2(
        template_spec.directory / template_spec.script_file,
        output_dir / template_spec.script_file,
    )

    metadata = {
        "template": template_spec.key,
        "script_file": template_spec.script_file,
    }
    (output_dir / PORTFOLIO_META_FILE).write_text(
        json.dumps(metadata, indent=2),
        encoding="utf-8",
    )

    logger.info("Portfolio saved to: %s (template=%s)", output_dir, template_spec.key)
    return portfolio_id


def _detect_script_file(portfolio_dir: Path) -> str | None:
    meta_path = portfolio_dir / PORTFOLIO_META_FILE
    if meta_path.exists():
        try:
            metadata = json.loads(meta_path.read_text(encoding="utf-8"))
            script_file = metadata.get("script_file")
            if script_file and (portfolio_dir / script_file).exists():
                return script_file
        except Exception:
            logger.warning("Failed to read %s for %s", PORTFOLIO_META_FILE, portfolio_dir.name)

    for candidate in ("main.js", "script.js"):
        if (portfolio_dir / candidate).exists():
            return candidate
    return None


def create_zip_from_disk(portfolio_id: str) -> bytes:
    """
    Create a ZIP archive from a generated portfolio folder.
    """
    portfolio_dir = settings.GENERATED_DIR / portfolio_id
    zip_buffer = io.BytesIO()

    script_file = _detect_script_file(portfolio_dir)
    files_to_zip = ["index.html", "style.css"]
    if script_file:
        files_to_zip.append(script_file)

    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for filename in files_to_zip:
            filepath = portfolio_dir / filename
            if filepath.exists():
                zf.writestr(f"portfolio/{filename}", filepath.read_text(encoding="utf-8"))

    zip_buffer.seek(0)
    return zip_buffer.getvalue()
