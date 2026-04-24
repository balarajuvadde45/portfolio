"""
AI Extractor module.
Uses OpenAI GPT-4o-mini to extract structured resume data from raw text.
"""

import json
import logging
from openai import OpenAI

from app.config import settings
from app.models.resume import ResumeData

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are an expert resume parser. Your job is to extract structured information from a resume and return it as a JSON object.

You must extract the following fields precisely:

1. **contact**: Object with fields: name, title (professional title/headline), email, phone, location, linkedin, github, website, twitter
2. **summary**: A professional summary. If not explicitly in the resume, synthesize a compelling 2-3 sentence summary from the resume content.
3. **tagline**: A short catchy professional tagline (e.g., "Building the future, one line of code at a time"). Generate one that fits the person's profile.
4. **skills**: Flat list of all skills mentioned
5. **skill_categories**: Skills organized into logical categories (e.g., "Frontend", "Backend", "DevOps", "Soft Skills", etc.)
6. **experience**: Array of work experiences, each with: company, role, duration, location, description, highlights (array of key achievements)
7. **education**: Array of education entries, each with: institution, degree, field_of_study, duration, gpa, highlights
8. **projects**: Array of projects, each with: name, description (make it compelling), technologies, link
9. **certifications**: Array of certifications, each with: name, issuer, date, link
10. **languages**: Array of natural languages spoken
11. **interests**: Array of hobbies/interests if mentioned

Important rules:
- Extract ALL information available in the resume
- For missing fields, use empty strings or empty arrays
- Make descriptions engaging and professional
- For the professional title, infer from experience if not explicitly stated
- Organize skills into meaningful categories
- Ensure highlights are action-oriented and impactful
- Return ONLY valid JSON matching the schema exactly"""

USER_PROMPT_TEMPLATE = """Here is the resume text to parse:

---
{resume_text}
---

{additional_context}

Parse this resume into the structured JSON format as specified. Return ONLY the JSON object, no markdown formatting."""


async def extract_resume_data(
    resume_text: str,
    additional_context: str = ""
) -> ResumeData:
    """
    Extract structured resume data from raw text using OpenAI.
    
    Args:
        resume_text: Raw text extracted from resume file
        additional_context: Optional additional context from the user
        
    Returns:
        Validated ResumeData object with all extracted fields
    """
    settings.validate()

    client = OpenAI(api_key=settings.OPENAI_API_KEY)

    context_section = ""
    if additional_context:
        context_section = f"\nAdditional context from the user:\n{additional_context}\n\nUse this additional context to enhance and supplement the resume data."

    user_prompt = USER_PROMPT_TEMPLATE.format(
        resume_text=resume_text,
        additional_context=context_section
    )

    logger.info(f"Sending resume text ({len(resume_text)} chars) to OpenAI for extraction...")

    response = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt}
        ],
        response_format={"type": "json_object"},
        temperature=0.3,
        max_tokens=4096
    )

    raw_json = response.choices[0].message.content
    logger.info("Successfully received structured data from OpenAI")

    # Parse and validate through Pydantic
    try:
        data = json.loads(raw_json)
        resume_data = ResumeData.model_validate(data)
    except (json.JSONDecodeError, Exception) as e:
        logger.error(f"Failed to parse AI response: {e}")
        logger.error(f"Raw response: {raw_json[:1000]}")
        raise ValueError(f"Failed to parse AI response: {e}")

    return resume_data
