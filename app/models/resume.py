"""
Pydantic models for structured resume data.
These models define the schema for AI-extracted resume information
and are used throughout the application for type-safe data handling.
"""

from pydantic import BaseModel, Field
from typing import Optional


class ContactInfo(BaseModel):
    """Contact and social information extracted from resume."""
    name: str = Field(default="", description="Full name of the person")
    title: str = Field(default="", description="Professional title or headline, e.g. 'Full Stack Developer'")
    email: str = Field(default="", description="Email address")
    phone: str = Field(default="", description="Phone number")
    location: str = Field(default="", description="City, State or full address")
    linkedin: str = Field(default="", description="LinkedIn profile URL")
    github: str = Field(default="", description="GitHub profile URL")
    website: str = Field(default="", description="Personal website URL")
    twitter: str = Field(default="", description="Twitter/X profile URL")


class WorkExperience(BaseModel):
    """A single work experience entry."""
    company: str = Field(default="", description="Company or organization name")
    role: str = Field(default="", description="Job title or role")
    duration: str = Field(default="", description="Time period, e.g. 'Jan 2022 - Present'")
    location: str = Field(default="", description="Work location")
    description: str = Field(default="", description="Brief description of the role")
    highlights: list[str] = Field(default_factory=list, description="Key achievements and responsibilities")


class Education(BaseModel):
    """A single education entry."""
    institution: str = Field(default="", description="School or university name")
    degree: str = Field(default="", description="Degree type, e.g. 'Bachelor of Science'")
    field_of_study: str = Field(default="", description="Major or field of study")
    duration: str = Field(default="", description="Time period, e.g. '2018 - 2022'")
    gpa: str = Field(default="", description="GPA if mentioned")
    highlights: list[str] = Field(default_factory=list, description="Notable achievements, honors, coursework")


class Project(BaseModel):
    """A single project entry."""
    name: str = Field(default="", description="Project name")
    description: str = Field(default="", description="What the project does and its impact")
    technologies: list[str] = Field(default_factory=list, description="Technologies and tools used")
    link: str = Field(default="", description="URL to the project (GitHub, live demo, etc.)")


class Certification(BaseModel):
    """A single certification or award."""
    name: str = Field(default="", description="Certification or award name")
    issuer: str = Field(default="", description="Issuing organization")
    date: str = Field(default="", description="Date obtained")
    link: str = Field(default="", description="Verification URL if available")


class ExtraLink(BaseModel):
    """An additional link extracted from resume text."""
    label: str = Field(default="Link", description="User-facing label for the link")
    url: str = Field(default="", description="Absolute or mailto URL")


class ResumeData(BaseModel):
    """Complete structured resume data extracted by AI."""
    contact: ContactInfo = Field(default_factory=ContactInfo)
    summary: str = Field(default="", description="Professional summary or objective statement")
    tagline: str = Field(default="", description="A short catchy tagline, e.g. 'Building the future, one line of code at a time'")
    skills: list[str] = Field(default_factory=list, description="List of technical and soft skills")
    skill_categories: dict[str, list[str]] = Field(
        default_factory=dict,
        description="Skills organized by category, e.g. {'Frontend': ['React', 'Vue'], 'Backend': ['Python', 'Node.js']}"
    )
    experience: list[WorkExperience] = Field(default_factory=list)
    education: list[Education] = Field(default_factory=list)
    projects: list[Project] = Field(default_factory=list)
    certifications: list[Certification] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list, description="Natural languages spoken")
    interests: list[str] = Field(default_factory=list, description="Hobbies and interests if mentioned")
    extra_links: list[ExtraLink] = Field(default_factory=list, description="Additional URLs found in the resume")
