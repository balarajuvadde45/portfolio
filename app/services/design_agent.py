"""
Design Agent — Generates unique color themes for each portfolio.
Analyzes the person's profession, industry, and user preferences
to pick the perfect color palette and typography.
"""

import json
import logging
from openai import OpenAI

from app.config import settings
from app.models.resume import ResumeData
from app.models.theme import ThemeConfig

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a senior UI designer specializing in portfolio websites. Given a person's professional profile and optional user preferences, generate a UNIQUE color theme for their portfolio.

## RULES

1. The theme must be DARK MODE — dark backgrounds, light text
2. Choose colors that match the person's industry/profession:
   - Developer/Engineer: Deep purples, cyans, electric blues, neon greens
   - Designer/Creative: Vibrant pinks, oranges, warm gradients
   - Business/Finance: Navy blues, golds, silvers
   - Data/AI: Deep blues, teals, violet accents
   - Healthcare: Calming greens, teals, soft blues
   - Marketing: Bold oranges, magentas, bright accents
3. If the user specifies color preferences, RESPECT THEM exactly
4. Colors must have sufficient contrast for accessibility
5. Pick Google Fonts that match the mood (modern, elegant, bold, playful)
6. The gradient (primary → accent) must look beautiful

## GOOGLE FONTS OPTIONS
Headings: Inter, Outfit, Space Grotesk, Sora, Plus Jakarta Sans, Raleway, Manrope
Body: DM Sans, Inter, Source Sans 3, Nunito, Work Sans

## JSON SCHEMA
```json
{
  "primary": "#hex",
  "secondary": "#hex",
  "accent": "#hex",
  "background": "#hex (very dark, 05-10 lightness)",
  "bg_light": "#hex (slightly lighter bg)",
  "surface": "rgba(255,255,255,0.03)",
  "surface_hover": "rgba(255,255,255,0.06)",
  "border": "rgba(255,255,255,0.07)",
  "text": "#hex (near white)",
  "text_secondary": "#hex (muted light)",
  "text_muted": "#hex (very muted)",
  "heading_font": "Font Name",
  "body_font": "Font Name"
}
```

Return ONLY the JSON object. No markdown, no explanation."""


USER_PROMPT = """## Person
- Name: {name}
- Title: {title}
- Industry: Inferred from skills: {skills}
- Experience level: {exp_count} roles

## User's Design Preferences
{preferences}

Generate a unique, beautiful dark theme for this portfolio."""


async def generate_theme(resume_data: ResumeData, user_context: str = "") -> ThemeConfig:
    """Generate a unique color theme based on the person's profile."""
    settings.validate()
    client = OpenAI(api_key=settings.OPENAI_API_KEY)

    skills_str = ", ".join(resume_data.skills[:15]) if resume_data.skills else "Not specified"
    prefs = user_context if user_context.strip() else "No specific preferences — choose what fits best."

    user_prompt = USER_PROMPT.format(
        name=resume_data.contact.name or "Unknown",
        title=resume_data.contact.title or "Professional",
        skills=skills_str,
        exp_count=len(resume_data.experience),
        preferences=prefs
    )

    logger.info(f"Design Agent generating theme for: {resume_data.contact.name}")

    response = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt}
        ],
        response_format={"type": "json_object"},
        temperature=0.7,
        max_tokens=800
    )

    raw = response.choices[0].message.content
    logger.info("Design Agent generated theme")

    try:
        data = json.loads(raw)
        theme = ThemeConfig.model_validate(data)
    except Exception as e:
        logger.warning(f"Failed to parse theme, using defaults: {e}")
        theme = ThemeConfig()

    logger.info(f"Theme: primary={theme.primary}, accent={theme.accent}, fonts={theme.heading_font}/{theme.body_font}")
    return theme
