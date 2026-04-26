"""
Portfolio Architect — Technology & Interaction Strategist.

Analyzes the resume data + design spec and decides:
- What CDN libraries to use (GSAP, Typed.js, Vanilla-Tilt, etc.)
- What interactive elements to include (particles, 3D cards, magnetic buttons)
- What animations each section should have
- What special features to build

This is the step that makes portfolios truly interactive and impressive.
"""

import json
import logging
from openai import OpenAI

from app.config import settings
from app.models.resume import ResumeData
from app.models.design import DesignSpec
from app.models.plan import PortfolioPlan

logger = logging.getLogger(__name__)

ARCHITECT_SYSTEM_PROMPT = """You are an elite portfolio architect. Given a person's profile and design specification, you decide EXACTLY what technologies, animations, and interactive elements to use in their portfolio website.

Your job is to create a PortfolioPlan JSON that will guide code generators to build an INCREDIBLE, INTERACTIVE portfolio.

## AVAILABLE CDN LIBRARIES

You can choose from these VERIFIED CDN libraries. Use the EXACT URLs provided:

1. **GSAP 3.12** (Animation platform — USE THIS ALMOST ALWAYS):
   - Core: `https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.5/gsap.min.js`
   - ScrollTrigger: `https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.5/ScrollTrigger.min.js`

2. **Typed.js** (Typing animation):
   - `https://unpkg.com/typed.js@2.1.0/dist/typed.umd.js`

3. **Vanilla-Tilt** (3D tilt effect on cards):
   - `https://cdnjs.cloudflare.com/ajax/libs/vanilla-tilt/1.8.1/vanilla-tilt.min.js`

## RULES

1. **ALWAYS include GSAP + ScrollTrigger** — they are essential for impressive scroll animations
2. **ALWAYS include Typed.js** for hero typing effects
3. Include Vanilla-Tilt when there are project cards or skill cards
4. Keep total libraries to 3-5 maximum — don't overload
5. Be specific in section plans — tell the code generator EXACTLY what to animate and how

## HERO EFFECTS (choose one)

- `particle-canvas`: Custom canvas with floating particles/dots connected by lines
- `animated-gradient-mesh`: Morphing gradient blobs in the background
- `floating-shapes`: Floating geometric shapes (circles, triangles, hexagons) with parallax
- `matrix-rain`: Code/character rain effect (great for developers)
- `geometric-waves`: SVG wave animations at bottom of hero
- `aurora-bg`: Northern lights / aurora borealis effect
- `morphing-blobs`: SVG blob shapes that morph and move

## CURSOR EFFECTS (choose one)

- `dot-follower`: Small dot that follows cursor with lag + larger circle outline
- `glow-trail`: Glowing trail that follows cursor
- `magnetic-only`: No custom cursor, but buttons/links attract cursor
- `none`: No custom cursor

## SCROLL STRATEGIES

- `gsap-scrub`: GSAP ScrollTrigger with scrub — animations tied to scroll position
- `gsap-timeline`: GSAP timelines triggered at section entry
- `intersection-observer`: Vanilla JS intersection observer (fallback)

## HOVER EFFECTS (choose multiple)

- `magnetic-buttons`: Buttons/links move toward cursor on hover
- `tilt-cards`: 3D perspective tilt on cards (requires Vanilla-Tilt)
- `glow-borders`: Cards glow with accent color border on hover
- `text-reveal`: Text reveals with a sliding mask animation
- `underline-slide`: Navigation links have sliding underline

## SPECIAL FEATURES (choose multiple)

- `page-loader`: Animated loading screen on page load
- `smooth-scroll-lenis`: Smooth scroll feel (implemented via CSS)
- `back-to-top`: Animated back-to-top button
- `counter-stats`: Number counter animation for statistics
- `custom-scrollbar`: Styled scrollbar matching the theme
- `text-split-animation`: Headings split into letters that animate in individually
- `nav-progress-bar`: Thin progress bar at top showing scroll position

## SECTION ENTRANCE ANIMATIONS

For each section, specify one of:
- `stagger-fade-up`: Elements fade up one by one with stagger delay
- `slide-from-left`: Elements slide in from the left
- `slide-from-right`: Elements slide in from the right
- `scale-in`: Elements scale up from 0.8 to 1
- `rotate-in`: Elements rotate in slightly
- `clip-reveal`: Elements revealed with a clip-path animation
- `blur-in`: Elements transition from blurred to sharp

## INTERACTIVE ELEMENTS PER SECTION

For skills section: `animated-progress-bars`, `hover-skill-cards`, `floating-skills`
For projects: `tilt-cards`, `hover-expand`, `image-parallax`
For experience: `timeline-draw`, `hover-expand-details`, `stagger-entries`
For contact: `magnetic-buttons`, `glow-inputs`, `floating-labels`
For about: `counter-animation`, `typing-highlight`, `parallax-split`

## JSON SCHEMA

```json
{
  "cdn_libraries": [
    {"name": "gsap", "url": "exact CDN url", "purpose": "why"}
  ],
  "hero_effect": "one of the hero effects",
  "cursor_effect": "one of the cursor effects",
  "scroll_strategy": "one of the scroll strategies",
  "hover_effects": ["list", "of", "effects"],
  "nav_style": "fixed-minimal | fixed-glass | hidden-scroll",
  "section_plans": [
    {
      "section_name": "hero",
      "entrance_animation": "animation type",
      "interactive_elements": ["list of elements"],
      "special_notes": "implementation details"
    }
  ],
  "special_features": ["list", "of", "features"],
  "implementation_notes": "overall technical guidance"
}
```

## IMPORTANT

- Make BOLD choices — the portfolio should WOW the viewer in the first 2 seconds
- Consider the person's industry when choosing effects (developer = matrix/particles, designer = morphing blobs, business = clean animations)
- Don't be conservative — use the full power of GSAP and canvas
- Every section must have at least one interactive element
- Return ONLY the JSON object, no markdown, no explanation"""


ARCHITECT_USER_PROMPT = """## Person's Profile
- **Name**: {name}
- **Title**: {title}
- **Industry/Field**: Inferred from skills and experience
- **Skills**: {skills}
- **Experience entries**: {exp_count}
- **Projects**: {project_count}
- **Education**: {edu_count}

## Design Spec Summary
- **Style**: {style}
- **Dark mode**: {dark_mode}
- **Design mood**: {mood}
- **Hero style**: {hero_style}
- **Card style**: {card_style}
- **Animation style**: {animation_style}
- **Background effect**: {bg_effect}

## Sections to build
{sections}

## User's Preferences
{user_context}

Create a PortfolioPlan that will make this person's portfolio INCREDIBLE. Be specific and bold."""


async def generate_portfolio_plan(
    resume_data: ResumeData,
    design_spec: DesignSpec,
    user_context: str = ""
) -> PortfolioPlan:
    """
    Analyze the profile and decide what technologies and interactions to use.
    
    This is the strategist — it picks the right tools and plans every
    animation and interactive element for each section.
    """
    settings.validate()
    client = OpenAI(api_key=settings.OPENAI_API_KEY)

    skills_str = ", ".join(resume_data.skills[:20]) if resume_data.skills else "Not specified"
    sections_str = ", ".join(design_spec.layout.sections)

    user_prompt = ARCHITECT_USER_PROMPT.format(
        name=resume_data.contact.name or "Unknown",
        title=resume_data.contact.title or "Professional",
        skills=skills_str,
        exp_count=len(resume_data.experience),
        project_count=len(resume_data.projects),
        edu_count=len(resume_data.education),
        style=design_spec.layout.style,
        dark_mode=design_spec.layout.dark_mode,
        mood=design_spec.design_mood,
        hero_style=design_spec.layout.hero_style,
        card_style=design_spec.effects.card_style,
        animation_style=design_spec.effects.animation_style,
        bg_effect=design_spec.effects.background_effect_type,
        sections=sections_str,
        user_context=user_context if user_context else "No specific preferences — go all out with impressive effects."
    )

    logger.info(f"Portfolio Architect planning for: {resume_data.contact.name}")

    response = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[
            {"role": "system", "content": ARCHITECT_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt}
        ],
        response_format={"type": "json_object"},
        temperature=0.6,
        max_tokens=3000
    )

    raw_json = response.choices[0].message.content
    logger.info("Portfolio Architect generated build plan")

    try:
        data = json.loads(raw_json)
        plan = PortfolioPlan.model_validate(data)
    except (json.JSONDecodeError, Exception) as e:
        logger.error(f"Failed to parse Architect response: {e}")
        logger.error(f"Raw: {raw_json[:1000]}")
        raise ValueError(f"Portfolio Architect failed: {e}")

    logger.info(f"Plan: {len(plan.cdn_libraries)} libraries, hero={plan.hero_effect}, cursor={plan.cursor_effect}")
    return plan
