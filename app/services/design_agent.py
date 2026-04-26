"""
Design Agent - Generates portfolio theme configuration.
Uses OpenAI when available, with context-aware fallback when unavailable.
"""

import asyncio
import hashlib
import json
import logging
import time

from openai import OpenAI

from app.config import settings
from app.models.resume import ResumeData
from app.models.theme import ThemeConfig

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a senior UI designer for portfolio websites.
Generate a unique DARK MODE theme JSON.

Output JSON fields exactly:
primary, secondary, accent, background, bg_light, surface, surface_hover, border,
text, text_secondary, text_muted, heading_font, body_font.

Rules:
- High contrast accessibility.
- Respect user's design preferences exactly when provided.
- Colors should match the person's profile and domain.
- Return only JSON.
"""

USER_PROMPT = """Person:
- Name: {name}
- Title: {title}
- Skills: {skills}
- Experience entries: {exp_count}

User design preferences:
{preferences}

Return the theme JSON only."""

FALLBACK_PALETTES = [
    {
        "primary": "#0EA5E9",
        "secondary": "#2563EB",
        "accent": "#22D3EE",
        "background": "#06121F",
        "bg_light": "#0B1D32",
        "surface": "rgba(255,255,255,0.03)",
        "surface_hover": "rgba(255,255,255,0.06)",
        "border": "rgba(255,255,255,0.08)",
        "text": "#E8F2FF",
        "text_secondary": "#A5B7D6",
        "text_muted": "#6E7E9B",
    },
    {
        "primary": "#10B981",
        "secondary": "#059669",
        "accent": "#34D399",
        "background": "#071512",
        "bg_light": "#0D221D",
        "surface": "rgba(255,255,255,0.03)",
        "surface_hover": "rgba(255,255,255,0.06)",
        "border": "rgba(255,255,255,0.08)",
        "text": "#E9FFF7",
        "text_secondary": "#A8D7C7",
        "text_muted": "#6A9488",
    },
    {
        "primary": "#F97316",
        "secondary": "#EA580C",
        "accent": "#FB7185",
        "background": "#1A1009",
        "bg_light": "#2A1A0F",
        "surface": "rgba(255,255,255,0.03)",
        "surface_hover": "rgba(255,255,255,0.06)",
        "border": "rgba(255,255,255,0.08)",
        "text": "#FFF1E8",
        "text_secondary": "#D8B7A0",
        "text_muted": "#9A7A63",
    },
    {
        "primary": "#A855F7",
        "secondary": "#7C3AED",
        "accent": "#06B6D4",
        "background": "#130A1F",
        "bg_light": "#201133",
        "surface": "rgba(255,255,255,0.03)",
        "surface_hover": "rgba(255,255,255,0.06)",
        "border": "rgba(255,255,255,0.08)",
        "text": "#F6EEFF",
        "text_secondary": "#C8B7E1",
        "text_muted": "#8E7AA8",
    },
    {
        "primary": "#F59E0B",
        "secondary": "#D97706",
        "accent": "#38BDF8",
        "background": "#171209",
        "bg_light": "#281D0F",
        "surface": "rgba(255,255,255,0.03)",
        "surface_hover": "rgba(255,255,255,0.06)",
        "border": "rgba(255,255,255,0.08)",
        "text": "#FFF7E8",
        "text_secondary": "#D8C6A0",
        "text_muted": "#9A8A63",
    },
]

FALLBACK_FONTS = [
    ("Space Grotesk", "DM Sans"),
    ("Outfit", "Source Sans 3"),
    ("Sora", "Work Sans"),
    ("Manrope", "Inter"),
    ("Plus Jakarta Sans", "Nunito"),
]

COLOR_HINTS = {
    "blue": 0,
    "cyan": 0,
    "teal": 0,
    "green": 1,
    "emerald": 1,
    "orange": 2,
    "amber": 4,
    "warm": 2,
    "pink": 2,
    "magenta": 2,
    "purple": 3,
    "violet": 3,
    "indigo": 3,
    "gold": 4,
}

GENERIC_COLOR_COMBOS = {
    ("#4b0082", "#00ff7f"),
    ("#7c3aed", "#06b6d4"),
}


def _seed_from_profile(resume_data: ResumeData, user_context: str = "", diversify: bool = False) -> int:
    seed_material = "|".join([
        resume_data.contact.name or "",
        resume_data.contact.title or "",
        ",".join(resume_data.skills[:12]),
        user_context.strip().lower(),
    ])
    if diversify:
        seed_material += f"|{time.time_ns()}"
    digest = hashlib.sha256(seed_material.encode("utf-8")).hexdigest()
    return int(digest[:12], 16)


def _palette_index_from_context(user_context: str) -> int | None:
    ctx = user_context.lower()
    for keyword, palette_index in COLOR_HINTS.items():
        if keyword in ctx:
            return palette_index
    return None


def _build_fallback_theme(
    resume_data: ResumeData,
    user_context: str = "",
    diversify: bool = False,
) -> ThemeConfig:
    preferred_palette_idx = _palette_index_from_context(user_context)

    seed = _seed_from_profile(resume_data, user_context=user_context, diversify=diversify)
    if preferred_palette_idx is not None:
        palette = FALLBACK_PALETTES[preferred_palette_idx].copy()
    else:
        palette = FALLBACK_PALETTES[seed % len(FALLBACK_PALETTES)].copy()

    heading_font, body_font = FALLBACK_FONTS[(seed // len(FALLBACK_PALETTES)) % len(FALLBACK_FONTS)]

    if "mono" in user_context.lower() or "developer" in user_context.lower():
        heading_font = "Space Grotesk"
        body_font = "DM Sans"

    palette["heading_font"] = heading_font
    palette["body_font"] = body_font
    return ThemeConfig.model_validate(palette)


def _is_generic_theme(theme: ThemeConfig) -> bool:
    return (theme.primary.lower(), theme.accent.lower()) in GENERIC_COLOR_COMBOS


async def generate_theme(resume_data: ResumeData, user_context: str = "") -> ThemeConfig:
    """Generate a unique color theme based on profile and optional design preferences."""
    settings.validate()
    client = OpenAI(
        api_key=settings.OPENAI_API_KEY,
        timeout=settings.OPENAI_TIMEOUT_SECONDS,
        max_retries=settings.OPENAI_MAX_RETRIES,
    )

    skills_str = ", ".join(resume_data.skills[:15]) if resume_data.skills else "Not specified"
    prefs = user_context.strip() if user_context.strip() else "No specific preferences"

    user_prompt = USER_PROMPT.format(
        name=resume_data.contact.name or "Unknown",
        title=resume_data.contact.title or "Professional",
        skills=skills_str,
        exp_count=len(resume_data.experience),
        preferences=prefs,
    )

    logger.info("Design Agent generating theme for: %s", resume_data.contact.name)
    logger.info(
        "Theme generation request started (request timeout=%ss, step timeout=%ss)...",
        settings.OPENAI_TIMEOUT_SECONDS,
        settings.THEME_STEP_TIMEOUT_SECONDS,
    )

    start_time = time.perf_counter()
    try:
        response = await asyncio.wait_for(
            asyncio.to_thread(
                client.chat.completions.create,
                model=settings.OPENAI_MODEL,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.6,
                max_tokens=450,
            ),
            timeout=settings.THEME_STEP_TIMEOUT_SECONDS,
        )
    except asyncio.TimeoutError:
        logger.warning(
            "Theme generation timed out after %ss. Using context-aware fallback theme.",
            settings.THEME_STEP_TIMEOUT_SECONDS,
        )
        return _build_fallback_theme(resume_data, user_context=user_context, diversify=True)
    except Exception as exc:
        logger.warning("Theme generation failed (%s). Using context-aware fallback theme.", exc)
        return _build_fallback_theme(resume_data, user_context=user_context, diversify=True)

    logger.info("Theme generation completed in %.2fs", time.perf_counter() - start_time)

    raw = response.choices[0].message.content
    logger.info("Design Agent generated theme")

    try:
        data = json.loads(raw)
        theme = ThemeConfig.model_validate(data)
    except Exception as e:
        logger.warning("Failed to parse theme, using context-aware fallback: %s", e)
        theme = _build_fallback_theme(resume_data, user_context=user_context, diversify=True)

    if not user_context.strip() and _is_generic_theme(theme):
        logger.info("Theme looked too generic. Applying diversified fallback theme.")
        theme = _build_fallback_theme(resume_data, user_context=user_context, diversify=True)

    logger.info(
        "Theme: primary=%s, accent=%s, fonts=%s/%s",
        theme.primary,
        theme.accent,
        theme.heading_font,
        theme.body_font,
    )
    return theme
