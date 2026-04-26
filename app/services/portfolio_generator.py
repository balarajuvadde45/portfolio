"""
Portfolio generator.

Renders one of the supported template families and copies matching static assets.
Template selection is based on resume signals + optional user design preferences.
"""

import hashlib
import io
import json
import logging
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
    directory: Path
    script_file: str


TEMPLATE_REGISTRY: dict[str, TemplateSpec] = {
    "premium": TemplateSpec(
        key="premium",
        directory=TEMPLATES_BASE_DIR / "premium",
        script_file="main.js",
    ),
    "portfolio": TemplateSpec(
        key="portfolio",
        directory=TEMPLATES_BASE_DIR / "portfolio",
        script_file="script.js",
    ),
}

PREFERENCE_HINTS = {
    "premium": {
        "premium", "futuristic", "bold", "creative", "interactive", "modern",
        "animated", "motion", "wow", "3d", "particles", "neon", "glass", "techy",
    },
    "portfolio": {
        "minimal", "clean", "simple", "corporate", "formal", "classic",
        "professional", "readable", "lightweight", "plain", "elegant",
    },
}

AI_TECH_KEYWORDS = {
    "llm", "rag", "mcp", "agentic ai", "prompt engineering", "llamaindex",
    "nemo guardrails", "generative ai", "multi-agent", "vector db",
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


def _resolve_template(template_key: str | None) -> TemplateSpec:
    key = (template_key or "").strip().lower()
    if key and key in TEMPLATE_REGISTRY:
        return TEMPLATE_REGISTRY[key]
    return TEMPLATE_REGISTRY["premium"]


def _score_preference_hints(user_context: str) -> dict[str, int]:
    context = (user_context or "").lower()
    scores = {"premium": 0, "portfolio": 0}
    if not context:
        return scores

    for template_key, hints in PREFERENCE_HINTS.items():
        for hint in hints:
            if hint in context:
                scores[template_key] += 2
    return scores


def _score_resume_profile(resume_data: ResumeData) -> dict[str, int]:
    scores = {"premium": 0, "portfolio": 0}

    exp_count = len(resume_data.experience)
    project_count = len(resume_data.projects)
    cert_count = len(resume_data.certifications)
    skills = [s.lower() for s in resume_data.skills]
    joined_skills = " | ".join(skills)

    # Richer content benefits from premium template interactions.
    if exp_count >= 2:
        scores["premium"] += 1
    if project_count >= 1:
        scores["premium"] += 1
    if cert_count >= 2:
        scores["premium"] += 1

    # AI-heavy profiles usually pair well with a high-motion design.
    if any(keyword in joined_skills for keyword in AI_TECH_KEYWORDS):
        scores["premium"] += 1

    # Sparse resumes get a cleaner fallback layout for readability.
    if exp_count <= 1 and project_count == 0:
        scores["portfolio"] += 2
    if len(resume_data.skills) <= 8:
        scores["portfolio"] += 1

    return scores


def _deterministic_template_tiebreaker(resume_data: ResumeData, user_context: str) -> str:
    seed = "|".join(
        [
            resume_data.contact.name or "",
            resume_data.contact.title or "",
            ",".join(resume_data.skills[:12]),
            user_context.strip().lower(),
        ]
    )
    digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()
    return "premium" if int(digest[:2], 16) % 2 == 0 else "portfolio"


def select_template_key(resume_data: ResumeData, user_context: str = "") -> str:
    """
    Choose template family from profile + user preferences.

    Strong user preference wins. Otherwise score by profile signals.
    Deterministic hash is used only when scores tie.
    """
    preference_scores = _score_preference_hints(user_context)
    profile_scores = _score_resume_profile(resume_data)
    total_scores = {
        "premium": preference_scores["premium"] + profile_scores["premium"],
        "portfolio": preference_scores["portfolio"] + profile_scores["portfolio"],
    }

    # Explicit preference should dominate if clearly stated.
    preference_delta = preference_scores["premium"] - preference_scores["portfolio"]
    if preference_delta >= 2:
        chosen = "premium"
    elif preference_delta <= -2:
        chosen = "portfolio"
    elif total_scores["premium"] > total_scores["portfolio"]:
        chosen = "premium"
    elif total_scores["portfolio"] > total_scores["premium"]:
        chosen = "portfolio"
    else:
        chosen = _deterministic_template_tiebreaker(resume_data, user_context)

    logger.info(
        "Template selection: %s (scores premium=%s, portfolio=%s, context='%s')",
        chosen,
        total_scores["premium"],
        total_scores["portfolio"],
        (user_context or "").strip()[:120],
    )
    return chosen


def render_portfolio(
    resume_data: ResumeData,
    theme: ThemeConfig,
    inline: bool = False,
    template_key: str | None = None,
) -> str:
    """
    Render portfolio HTML from the chosen template family.

    Args:
        resume_data: Extracted resume data.
        theme: Theme values used as CSS variables.
        inline: If True, inline CSS and JS into HTML.
        template_key: Optional explicit template key.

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

    typed_strings = _build_typed_strings(resume_data)

    return template.render(
        data=resume_data,
        theme=theme,
        typed_strings=typed_strings,
        inline_css=inline_css,
        inline_js=inline_js,
    )


def save_portfolio(
    resume_data: ResumeData,
    theme: ThemeConfig,
    user_context: str = "",
) -> str:
    """
    Generate and save a portfolio to disk.

    Creates:
        generated/{portfolio_id}/index.html
        generated/{portfolio_id}/style.css
        generated/{portfolio_id}/{script_file}
        generated/{portfolio_id}/meta.json

    Returns:
        portfolio_id for serving and download.
    """
    portfolio_id = str(uuid.uuid4())[:12]
    template_key = select_template_key(resume_data, user_context=user_context)
    template_spec = _resolve_template(template_key)

    settings.ensure_generated_dir()
    output_dir = settings.GENERATED_DIR / portfolio_id
    output_dir.mkdir(parents=True, exist_ok=True)

    html = render_portfolio(
        resume_data=resume_data,
        theme=theme,
        inline=False,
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
