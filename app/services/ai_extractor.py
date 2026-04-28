"""
AI Extractor module.
Uses OpenAI to extract structured resume data from raw text.
Includes normalization, sparse-result retry, and section-aware local fallback.
"""

import asyncio
import json
import logging
import re
import time
from collections import OrderedDict
from urllib.parse import urlparse

from openai import OpenAI

from app.config import settings
from app.models.resume import ExtraLink, ResumeData

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are an expert resume parser. Extract resume text into a strict JSON object.

Required fields:
- contact: name, title, email, phone, location, linkedin, github, website, twitter
- summary, tagline
- skills (flat list), skill_categories (dict of category -> list)
- experience[]: company, role, duration, location, description, highlights[]
- education[]: institution, degree, field_of_study, duration, gpa, highlights[]
- projects[]: name, description, technologies[], link
- certifications[]: name, issuer, date, link
- languages[], interests[]

Rules:
- Return ONLY valid JSON.
- Prefer completeness over brevity.
- If unknown, use empty string/list/dict.
"""

SPARSE_RETRY_SYSTEM_PROMPT = (
    SYSTEM_PROMPT
    + "\nCRITICAL: previous extraction was sparse. Recover all available resume details."
)

USER_PROMPT_TEMPLATE = """Resume text:
---
{resume_text}
---

{additional_context}

Return only the JSON object."""

SPARSE_RETRY_USER_PROMPT = """The prior extraction was sparse.

Resume text:
---
{resume_text}
---

{additional_context}

Re-extract with maximum recall. Return only JSON."""

COMMON_SKILLS = [
    "Python", "Java", "JavaScript", "TypeScript", "SQL", "C++", "Go", "C#", "Rust",
    "FastAPI", "Django", "Flask", "React", "Angular", "Vue", "Node.js", "Express",
    "Pandas", "NumPy", "Scikit-learn", "TensorFlow", "PyTorch",
    "LLM", "RAG", "NLP", "Machine Learning", "Deep Learning", "Prompt Engineering",
    "LangChain", "LlamaIndex", "FAISS", "Redis", "PostgreSQL", "MySQL", "MongoDB",
    "Docker", "Kubernetes", "Jenkins", "Git", "GitHub", "CI/CD",
    "AWS", "Azure", "GCP", "REST API", "Microservices", "System Design",
]

TITLE_KEYWORDS = [
    "engineer", "developer", "scientist", "architect", "consultant",
    "analyst", "manager", "specialist", "intern", "lead",
]

DEGREE_KEYWORDS = [
    "bachelor", "master", "b.tech", "m.tech", "phd", "b.e", "b.sc", "m.sc", "mba",
]

SECTION_ALIASES = {
    "experience": {"experience", "work experience", "professional experience", "employment history"},
    "education": {"education", "academic background", "academic qualifications"},
    "skills": {"skills", "technical skills", "key skills", "core skills", "tech stack"},
    "projects": {"projects", "project experience"},
    "certifications": {"certifications", "certification", "licenses", "awards"},
}

BULLET_PREFIX_RE = re.compile(r"^[\-\u2022\u25AA\u25CF\u25E6\*\u00B7]+\s*")
DATE_RANGE_RE = re.compile(
    r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)?\.?\s*(?:19|20)\d{2}\s*(?:-|-|-|to)\s*(?:present|current|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)?\.?\s*(?:19|20)\d{2})\b",
    flags=re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Shared cleanup / normalization
# ---------------------------------------------------------------------------
def _clean_text(value: str) -> str:
    return value.strip() if isinstance(value, str) else ""


def _dedupe_list(values: list[str]) -> list[str]:
    clean = []
    seen = set()
    for raw in values or []:
        item = _clean_text(raw)
        if not item:
            continue
        key = item.casefold()
        if key in seen:
            continue
        seen.add(key)
        clean.append(item)
    return clean


def _strip_url_trailing(url: str) -> str:
    return url.rstrip(".,;:!?)]}\"'")


def _normalize_url(url: str) -> str:
    value = _clean_text(url)
    if not value:
        return ""
    if re.match(r"^(https?://|mailto:|tel:)", value, flags=re.IGNORECASE):
        return _strip_url_trailing(value)
    if value.startswith("www."):
        return _strip_url_trailing(f"https://{value}")
    if re.match(r"^[A-Za-z0-9.-]+\.[A-Za-z]{2,}(/.*)?$", value):
        return _strip_url_trailing(f"https://{value}")
    return _strip_url_trailing(value)


def _lookup_url_label(url: str) -> str:
    parsed = urlparse(url if re.match(r'^[a-zA-Z]+://', url) else f'https://{url}')
    host = (parsed.netloc or parsed.path or url).lower().replace('www.', '')
    if 'linkedin.com' in host:
        return 'LinkedIn'
    if 'github.com' in host:
        return 'GitHub'
    if 'twitter.com' in host or 'x.com' in host:
        return 'Twitter'
    if 'medium.com' in host:
        return 'Medium'
    if 'dev.to' in host:
        return 'Dev.to'
    if 'behance.net' in host:
        return 'Behance'
    if 'dribbble.com' in host:
        return 'Dribbble'
    if 'youtube.com' in host or 'youtu.be' in host:
        return 'YouTube'
    if parsed.path and parsed.path not in ('', '/'):
        path_label = parsed.path.strip('/').split('/')[-1].replace('-', ' ').replace('_', ' ')
        return path_label[:32].title() or host
    return host.title()


def _extract_extra_links(resume_text: str, known_urls: set[str]) -> list[ExtraLink]:
    if not resume_text:
        return []

    url_candidates = set()
    pattern = re.compile(
        r'https?://[^\s<>"\']+|www\.[^\s<>"\']+|[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?:/[^\s<>"\']*)?'
    )

    for raw in pattern.findall(resume_text):
        if '@' in raw and not raw.lower().startswith('mailto:'):
            continue
        normalized = _normalize_url(raw)
        if not normalized:
            continue
        if normalized.lower().startswith('mailto:'):
            continue
        if normalized in known_urls:
            continue
        url_candidates.add(normalized)

    return [ExtraLink(label=_lookup_url_label(url), url=url) for url in sorted(url_candidates)]


def _normalize_contact_from_text(resume_data: ResumeData, resume_text: str) -> None:
    text = resume_text or ""
    contact = resume_data.contact

    if not contact.email:
        m = re.search(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", text)
        if m:
            contact.email = m.group(0)

    if not contact.phone:
        m = re.search(r"(?<!\d)(?:\+?\d[\d\s().-]{7,}\d)", text)
        if m:
            contact.phone = _clean_text(m.group(0))

    linkedin_match = re.search(r"(?:https?://)?(?:www\.)?linkedin\.com/[^\s|)\]}]+", text, flags=re.IGNORECASE)
    github_match = re.search(r"(?:https?://)?(?:www\.)?github\.com/[^\s|)\]}]+", text, flags=re.IGNORECASE)
    twitter_match = re.search(r"(?:https?://)?(?:www\.)?(?:twitter\.com|x\.com)/[^\s|)\]}]+", text, flags=re.IGNORECASE)

    if not contact.linkedin and linkedin_match:
        contact.linkedin = linkedin_match.group(0)
    if not contact.github and github_match:
        contact.github = github_match.group(0)
    if not contact.twitter and twitter_match:
        contact.twitter = twitter_match.group(0)

    contact.name = _clean_text(contact.name)
    contact.title = _clean_text(contact.title)
    contact.email = _clean_text(contact.email)
    contact.phone = _clean_text(contact.phone)
    contact.location = _clean_text(contact.location)
    contact.linkedin = _normalize_url(contact.linkedin)
    contact.github = _normalize_url(contact.github)
    contact.website = _normalize_url(contact.website)
    contact.twitter = _normalize_url(contact.twitter)

    known_urls = {
        contact.linkedin,
        contact.github,
        contact.website,
        contact.twitter,
    }
    project_links = {p.link for p in resume_data.projects if p.link}
    cert_links = {c.link for c in resume_data.certifications if c.link}
    known_urls.update(project_links)
    known_urls.update(cert_links)
    resume_data.extra_links = _extract_extra_links(resume_text, known_urls)


def _looks_non_empty(*values: str) -> bool:
    return any(_clean_text(v) for v in values)


def _cleanup_entries(resume_data: ResumeData) -> None:
    cleaned_experience = []
    for exp in resume_data.experience:
        exp.company = _clean_text(exp.company)
        exp.role = _clean_text(exp.role)
        exp.duration = _clean_text(exp.duration)
        exp.location = _clean_text(exp.location)
        exp.description = _clean_text(exp.description)
        exp.highlights = _dedupe_list(exp.highlights)
        if _looks_non_empty(exp.company, exp.role, exp.duration, exp.location, exp.description) or exp.highlights:
            cleaned_experience.append(exp)
    resume_data.experience = cleaned_experience

    cleaned_education = []
    for edu in resume_data.education:
        edu.institution = _clean_text(edu.institution)
        edu.degree = _clean_text(edu.degree)
        edu.field_of_study = _clean_text(edu.field_of_study)
        edu.duration = _clean_text(edu.duration)
        edu.gpa = _clean_text(edu.gpa)
        edu.highlights = _dedupe_list(edu.highlights)
        if _looks_non_empty(edu.institution, edu.degree, edu.field_of_study, edu.duration, edu.gpa) or edu.highlights:
            cleaned_education.append(edu)
    resume_data.education = cleaned_education

    cleaned_projects = []
    for proj in resume_data.projects:
        proj.name = _clean_text(proj.name)
        proj.description = _clean_text(proj.description)
        proj.technologies = _dedupe_list(proj.technologies)
        proj.link = _normalize_url(proj.link)
        if _looks_non_empty(proj.name, proj.description, proj.link) or proj.technologies:
            cleaned_projects.append(proj)
    resume_data.projects = cleaned_projects

    cleaned_certs = []
    for cert in resume_data.certifications:
        cert.name = _clean_text(cert.name)
        cert.issuer = _clean_text(cert.issuer)
        cert.date = _clean_text(cert.date)
        cert.link = _normalize_url(cert.link)
        if _looks_non_empty(cert.name, cert.issuer, cert.date, cert.link):
            cleaned_certs.append(cert)
    resume_data.certifications = cleaned_certs

    resume_data.skills = _dedupe_list(resume_data.skills)
    resume_data.languages = _dedupe_list(resume_data.languages)
    resume_data.interests = _dedupe_list(resume_data.interests)
    resume_data.summary = _clean_text(resume_data.summary)
    resume_data.tagline = _clean_text(resume_data.tagline)


def _normalize_skill_categories(resume_data: ResumeData) -> None:
    normalized = OrderedDict()
    for category, skills in (resume_data.skill_categories or {}).items():
        category_name = _clean_text(category)
        if not category_name:
            continue
        clean_skills = _dedupe_list(skills or [])
        if clean_skills:
            normalized[category_name] = clean_skills

    if normalized:
        resume_data.skill_categories = dict(normalized)
        return

    if not resume_data.skills:
        resume_data.skill_categories = {}
        return

    keyword_map = OrderedDict([
        ("Programming", ["python", "java", "javascript", "typescript", "c++", "go", "sql", "ruby", "php"]),
        ("Frontend", ["react", "vue", "angular", "html", "css", "tailwind", "next", "web"]),
        ("Backend", ["fastapi", "django", "flask", "node", "spring", "api", "microservice"]),
        ("Data & AI", ["machine learning", "llm", "rag", "nlp", "pandas", "numpy", "ai", "tensorflow", "pytorch"]),
        ("Cloud & DevOps", ["aws", "azure", "gcp", "docker", "kubernetes", "ci/cd", "jenkins", "devops", "terraform"]),
        ("Tools", ["git", "github", "postgres", "mysql", "redis", "mongodb", "linux", "postman"]),
    ])

    bucketed: OrderedDict[str, list[str]] = OrderedDict((k, []) for k in keyword_map.keys())
    bucketed["Other"] = []

    for skill in resume_data.skills:
        lowered = skill.casefold()
        placed = False
        for category, keywords in keyword_map.items():
            if any(keyword in lowered for keyword in keywords):
                bucketed[category].append(skill)
                placed = True
                break
        if not placed:
            bucketed["Other"].append(skill)

    resume_data.skill_categories = {
        category: _dedupe_list(values)
        for category, values in bucketed.items()
        if values
    }


def _ensure_summary_and_tagline(resume_data: ResumeData) -> None:
    if not resume_data.summary:
        top_skills = ", ".join(resume_data.skills[:4])
        role = resume_data.contact.title or (resume_data.experience[0].role if resume_data.experience else "professional")
        if top_skills:
            resume_data.summary = f"Experienced {role} with strengths in {top_skills}."
        else:
            resume_data.summary = f"Experienced {role} focused on delivering high-quality outcomes."

    if not resume_data.tagline:
        role = resume_data.contact.title or "Engineer"
        resume_data.tagline = f"{role} building practical, high-impact solutions."


def _completeness_score(resume_data: ResumeData) -> int:
    score = 0
    if resume_data.summary:
        score += 1
    if resume_data.skills or resume_data.skill_categories:
        score += 1
    if resume_data.experience:
        score += 1
    if resume_data.education:
        score += 1
    if resume_data.projects:
        score += 1
    if any([
        resume_data.contact.email,
        resume_data.contact.phone,
        resume_data.contact.linkedin,
        resume_data.contact.github,
        resume_data.contact.website,
        resume_data.contact.twitter,
    ]):
        score += 1
    return score


def _normalize_resume_data(resume_data: ResumeData, resume_text: str) -> ResumeData:
    _cleanup_entries(resume_data)
    _normalize_contact_from_text(resume_data, resume_text)
    _normalize_skill_categories(resume_data)
    _ensure_summary_and_tagline(resume_data)
    return resume_data


# ---------------------------------------------------------------------------
# Local fallback extraction
# ---------------------------------------------------------------------------
def _normalize_line(raw: str) -> str:
    return re.sub(r"\s+", " ", raw).strip(" \t-•\u2022")


def _normalize_section_heading(line: str) -> str | None:
    normalized = re.sub(r"[^a-z ]+", " ", line.lower()).strip()
    if not normalized or len(normalized) > 40:
        return None
    for canonical, aliases in SECTION_ALIASES.items():
        if normalized in aliases:
            return canonical
    return None


def _split_sections(lines: list[str]) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {"general": []}
    current = "general"
    for line in lines:
        heading = _normalize_section_heading(line)
        if heading:
            current = heading
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(line)
    return sections


def _guess_name(lines: list[str]) -> str:
    for line in lines[:12]:
        if re.search(r"[@:/\\]|linkedin|github|http|www|\d", line, flags=re.IGNORECASE):
            continue
        words = line.split()
        if 2 <= len(words) <= 4 and all(w.replace("-", "").isalpha() for w in words):
            return line.strip()
    return ""


def _guess_title(lines: list[str]) -> str:
    for line in lines[:30]:
        lower_line = line.lower()
        if any(keyword in lower_line for keyword in TITLE_KEYWORDS):
            candidate = line.split("|")[0].strip()
            return candidate if len(candidate) <= 90 else line.strip()
    return ""


def _is_probable_skill_token(token: str) -> bool:
    if not token or len(token) > 45:
        return False
    low = token.lower()
    if low in {"skills", "technical skills", "core skills", "experience", "education"}:
        return False
    if any(k in low for k in ["experience", "education", "responsibilities", "summary", "profile"]):
        return False
    return bool(re.search(r"[A-Za-z]", token))


def _extract_skills_heuristic(resume_text: str, skill_lines: list[str] | None = None) -> list[str]:
    lower_text = resume_text.lower()
    detected = []

    for skill in COMMON_SKILLS:
        escaped = re.escape(skill.lower())
        if re.search(rf"(?<![a-z0-9]){escaped}(?![a-z0-9])", lower_text):
            detected.append(skill)

    source_lines = skill_lines if skill_lines else resume_text.splitlines()
    for raw_line in source_lines:
        line = _normalize_line(raw_line)
        if not line:
            continue
        fragments = re.split(r"[:,|/]", line)
        for frag in fragments:
            for token in re.split(r"[;,]", frag):
                token = token.strip(" .-")
                if _is_probable_skill_token(token):
                    detected.append(token)

    return _dedupe_list(detected)[: settings.LOCAL_EXTRACTOR_MAX_SKILLS]


def _extract_education_heuristic(lines: list[str]) -> list[dict]:
    education = []
    for idx, line in enumerate(lines):
        lower_line = line.lower()
        if not any(k in lower_line for k in DEGREE_KEYWORDS):
            continue

        institution = ""
        if idx + 1 < len(lines):
            nxt = lines[idx + 1]
            if len(nxt) < 130 and not DATE_RANGE_RE.search(nxt):
                institution = nxt

        duration = ""
        m = DATE_RANGE_RE.search(line)
        if m:
            duration = m.group(0)
        elif idx + 1 < len(lines):
            m2 = DATE_RANGE_RE.search(lines[idx + 1])
            if m2:
                duration = m2.group(0)

        gpa = ""
        gpa_match = re.search(r"(?:gpa|cgpa)\s*[:\-]?\s*([0-9.]+)|([0-9]{2,3}%)(?!\w)", line, flags=re.IGNORECASE)
        if gpa_match:
            gpa = (gpa_match.group(1) or gpa_match.group(2) or "").strip()

        education.append({
            "institution": institution,
            "degree": line,
            "field_of_study": "",
            "duration": duration,
            "gpa": gpa,
            "highlights": [],
        })
        if len(education) >= 4:
            break

    return education


def _extract_experience_heuristic(lines: list[str]) -> list[dict]:
    experiences = []
    for idx, line in enumerate(lines):
        date_match = DATE_RANGE_RE.search(line)
        if not date_match:
            continue
        if any(k in line.lower() for k in DEGREE_KEYWORDS):
            continue

        duration = date_match.group(0)
        prefix = line[: date_match.start()].strip(" |,-")

        role = ""
        company = ""
        action_words = {
            "designed", "developed", "collaborated", "implemented",
            "built", "created", "led", "managed", "optimized", "delivered",
        }

        back_candidates = []
        for back in range(idx - 1, max(-1, idx - 6), -1):
            candidate = lines[back].strip()
            if not candidate:
                continue
            if BULLET_PREFIX_RE.match(candidate):
                continue
            if DATE_RANGE_RE.search(candidate):
                continue
            back_candidates.append(candidate)

        prev1 = back_candidates[0] if len(back_candidates) > 0 else ""
        prev2 = back_candidates[1] if len(back_candidates) > 1 else ""

        if prefix and any(k in prefix.lower() for k in TITLE_KEYWORDS):
            role = prefix
        elif prev1 and any(k in prev1.lower() for k in TITLE_KEYWORDS):
            role = prev1
        elif prefix:
            role = prefix

        org_hint_words = ["technologies", "technology", "labs", "solutions", "systems", "pvt", "inc", "llc", "company", "corp"]
        if prev2 and any(w in prev2.lower() for w in org_hint_words):
            company = prev2
        elif prev1 and any(w in prev1.lower() for w in org_hint_words):
            company = prev1
        elif (
            prev2
            and prev2.lower() not in SECTION_ALIASES["experience"]
            and len(prev2.split()) <= 8
            and not any(w in prev2.lower() for w in action_words)
        ):
            company = prev2
        elif (
            prev1
            and prev1.lower() not in SECTION_ALIASES["experience"]
            and len(prev1.split()) <= 8
            and not any(w in prev1.lower() for w in action_words)
        ):
            company = prev1

        description = ""
        highlights = []
        for j in range(idx + 1, min(len(lines), idx + 8)):
            nxt = lines[j]
            if DATE_RANGE_RE.search(nxt):
                break
            cleaned = BULLET_PREFIX_RE.sub("", nxt).strip()
            if len(cleaned.split()) < 4:
                continue
            if not description:
                description = cleaned
            else:
                highlights.append(cleaned)

        experiences.append({
            "company": company,
            "role": role,
            "duration": duration,
            "location": "",
            "description": description,
            "highlights": highlights[:6],
        })

        if len(experiences) >= 6:
            break

    return experiences


def _extract_projects_heuristic(lines: list[str]) -> list[dict]:
    projects = []
    idx = 0
    while idx < len(lines):
        line = lines[idx]
        if len(line.split()) <= 1 or len(line) > 90:
            idx += 1
            continue
        if any(k in line.lower() for k in ["project", "experience", "education", "skills"]):
            idx += 1
            continue

        description = ""
        technologies = []
        if idx + 1 < len(lines):
            nxt = lines[idx + 1]
            if len(nxt.split()) >= 5:
                description = BULLET_PREFIX_RE.sub("", nxt).strip()
            for token in re.split(r"[;,|]", nxt):
                token = token.strip(" .-")
                if _is_probable_skill_token(token):
                    technologies.append(token)

        if description:
            projects.append({
                "name": line,
                "description": description,
                "technologies": _dedupe_list(technologies),
                "link": "",
            })

        if len(projects) >= 4:
            break
        idx += 1

    return projects


def _build_local_fallback_resume_data(resume_text: str, additional_context: str = "") -> ResumeData:
    """Best-effort non-AI extractor used when OpenAI is unavailable/slow."""
    lines = [_normalize_line(ln) for ln in resume_text.splitlines() if ln.strip()]
    sections = _split_sections(lines)

    name = _guess_name(lines)
    title = _guess_title(lines)

    email_match = re.search(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", resume_text)
    phone_match = re.search(r"(?<!\d)(?:\+?\d[\d\s().-]{7,}\d)", resume_text)
    linkedin_match = re.search(r"(?:https?://)?(?:www\.)?linkedin\.com/[^\s|)\]}]+", resume_text, flags=re.IGNORECASE)
    github_match = re.search(r"(?:https?://)?(?:www\.)?github\.com/[^\s|)\]}]+", resume_text, flags=re.IGNORECASE)

    skill_lines = sections.get("skills", [])
    skills = _extract_skills_heuristic(resume_text, skill_lines=skill_lines)

    experience_lines = sections.get("experience") or lines
    education_lines = sections.get("education") or lines
    project_lines = sections.get("projects") or []

    experience = _extract_experience_heuristic(experience_lines)
    education = _extract_education_heuristic(education_lines)
    projects = _extract_projects_heuristic(project_lines) if project_lines else []

    if skills:
        top = ", ".join(skills[:4])
        role_for_summary = title or "professional"
        summary = f"{role_for_summary} with strengths in {top}."
    else:
        role_for_summary = title or "professional"
        summary = f"Experienced {role_for_summary} focused on delivering strong technical outcomes."

    fallback = ResumeData.model_validate({
        "contact": {
            "name": name,
            "title": title,
            "email": email_match.group(0) if email_match else "",
            "phone": phone_match.group(0).strip() if phone_match else "",
            "location": "",
            "linkedin": linkedin_match.group(0) if linkedin_match else "",
            "github": github_match.group(0) if github_match else "",
            "website": "",
            "twitter": "",
        },
        "summary": summary,
        "tagline": "",
        "skills": skills,
        "skill_categories": {},
        "experience": experience,
        "education": education,
        "projects": projects,
        "certifications": [],
        "languages": [],
        "interests": [],
    })

    return _normalize_resume_data(fallback, resume_text)


# ---------------------------------------------------------------------------
# OpenAI extraction
# ---------------------------------------------------------------------------
def _build_context_section(additional_context: str) -> str:
    if not additional_context:
        return ""
    return (
        "\nAdditional context from user:\n"
        f"{additional_context}\n\n"
        "Use this context when it adds factual or design-relevant detail."
    )


def _call_extractor_model(
    client: OpenAI,
    resume_text: str,
    additional_context: str,
    retry_sparse: bool = False,
) -> str:
    context_section = _build_context_section(additional_context)

    system_prompt = SPARSE_RETRY_SYSTEM_PROMPT if retry_sparse else SYSTEM_PROMPT
    user_prompt_template = SPARSE_RETRY_USER_PROMPT if retry_sparse else USER_PROMPT_TEMPLATE
    temperature = 0.0 if retry_sparse else 0.15
    max_tokens = 2600 if retry_sparse else 2000

    user_prompt = user_prompt_template.format(
        resume_text=resume_text,
        additional_context=context_section,
    )

    response = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        response_format={"type": "json_object"},
        temperature=temperature,
        max_tokens=max_tokens,
    )
    return response.choices[0].message.content


async def _call_extractor_model_with_timeout(
    client: OpenAI,
    resume_text: str,
    additional_context: str,
    retry_sparse: bool = False,
) -> str:
    return await asyncio.wait_for(
        asyncio.to_thread(
            _call_extractor_model,
            client,
            resume_text,
            additional_context,
            retry_sparse,
        ),
        timeout=settings.EXTRACTION_STEP_TIMEOUT_SECONDS,
    )


def _parse_resume_json(raw_json: str, resume_text: str) -> ResumeData:
    try:
        data = json.loads(raw_json)
        resume_data = ResumeData.model_validate(data)
        return _normalize_resume_data(resume_data, resume_text)
    except (json.JSONDecodeError, Exception) as e:
        logger.error("Failed to parse AI response: %s", e)
        logger.error("Raw response (first 1000 chars): %s", (raw_json or "")[:1000])
        raise ValueError(f"Failed to parse AI response: {e}") from e


async def extract_resume_data(
    resume_text: str,
    additional_context: str = ""
) -> ResumeData:
    """
    Extract structured resume data from raw text using OpenAI.
    Falls back to section-aware local extraction when OpenAI is unavailable.
    """
    settings.validate()
    client = OpenAI(
        api_key=settings.OPENAI_API_KEY,
        timeout=settings.OPENAI_TIMEOUT_SECONDS,
        max_retries=settings.OPENAI_MAX_RETRIES,
    )

    logger.info(
        "Sending resume text (%s chars) to OpenAI for extraction (request timeout=%ss, step timeout=%ss)...",
        len(resume_text),
        settings.OPENAI_TIMEOUT_SECONDS,
        settings.EXTRACTION_STEP_TIMEOUT_SECONDS,
    )

    start_time = time.perf_counter()
    try:
        first_raw_json = await _call_extractor_model_with_timeout(
            client=client,
            resume_text=resume_text,
            additional_context=additional_context,
            retry_sparse=False,
        )
        first_elapsed = time.perf_counter() - start_time
        logger.info("Extraction pass 1 completed in %.2fs", first_elapsed)
        resume_data = _parse_resume_json(first_raw_json, resume_text)
    except asyncio.TimeoutError:
        logger.warning("OpenAI extraction timed out after %ss.", settings.EXTRACTION_STEP_TIMEOUT_SECONDS)
        if settings.ENABLE_LOCAL_EXTRACTION_FALLBACK:
            logger.warning("Falling back to local heuristic extractor.")
            return _build_local_fallback_resume_data(resume_text, additional_context)
        raise TimeoutError("Resume extraction timed out. Please retry, or reduce resume/context size.")
    except Exception as exc:
        logger.error("OpenAI extraction failed: %s", exc, exc_info=True)
        if settings.ENABLE_LOCAL_EXTRACTION_FALLBACK:
            logger.warning("Falling back to local heuristic extractor after OpenAI failure.")
            return _build_local_fallback_resume_data(resume_text, additional_context)
        raise

    if _completeness_score(resume_data) < 4:
        logger.warning("Sparse extraction detected. Retrying with stricter extraction prompt...")
        retry_start = time.perf_counter()
        try:
            retry_raw_json = await _call_extractor_model_with_timeout(
                client=client,
                resume_text=resume_text,
                additional_context=additional_context,
                retry_sparse=True,
            )
            retry_elapsed = time.perf_counter() - retry_start
            logger.info("Extraction pass 2 completed in %.2fs", retry_elapsed)
            retry_data = _parse_resume_json(retry_raw_json, resume_text)
            if _completeness_score(retry_data) >= _completeness_score(resume_data):
                resume_data = retry_data
                logger.info("Sparse extraction retry improved output quality.")
            else:
                logger.info("Sparse extraction retry did not improve output. Keeping pass 1 result.")
        except asyncio.TimeoutError:
            logger.warning("Extraction pass 2 timed out. Keeping pass 1 result.")
        except Exception as exc:
            logger.warning("Extraction pass 2 failed (%s). Keeping pass 1 result.", exc)

    logger.info("Successfully received structured data from OpenAI")
    return resume_data

