"""
Configuration module for the Portfolio Agent.
Loads environment variables and provides application settings.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file
load_dotenv()


def _get_bool_env(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Settings:
    """Application settings loaded from environment variables."""

    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")

    # Model for fast tasks: resume extraction, design spec, architect
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    # Model for code generation: needs higher quality output
    OPENAI_CODE_MODEL: str = os.getenv("OPENAI_CODE_MODEL", "gpt-4o-mini")
    OPENAI_TIMEOUT_SECONDS: int = int(os.getenv("OPENAI_TIMEOUT_SECONDS", "35"))
    OPENAI_MAX_RETRIES: int = int(os.getenv("OPENAI_MAX_RETRIES", "1"))
    EXTRACTION_STEP_TIMEOUT_SECONDS: int = int(os.getenv("EXTRACTION_STEP_TIMEOUT_SECONDS", "45"))
    THEME_STEP_TIMEOUT_SECONDS: int = int(os.getenv("THEME_STEP_TIMEOUT_SECONDS", "20"))
    ENABLE_LOCAL_EXTRACTION_FALLBACK: bool = _get_bool_env("ENABLE_LOCAL_EXTRACTION_FALLBACK", True)
    LOCAL_EXTRACTOR_MAX_SKILLS: int = int(os.getenv("LOCAL_EXTRACTOR_MAX_SKILLS", "30"))

    MAX_FILE_SIZE_MB: int = int(os.getenv("MAX_FILE_SIZE_MB", "10"))
    ALLOWED_EXTENSIONS: set = {".pdf", ".docx", ".txt"}

    # Local storage for generated portfolios
    GENERATED_DIR: Path = Path(os.getenv(
        "GENERATED_DIR",
        str(Path(__file__).parent.parent / "generated")
    ))

    @property
    def max_file_size_bytes(self) -> int:
        return self.MAX_FILE_SIZE_MB * 1024 * 1024

    def validate(self) -> None:
        """Validate that required settings are present."""
        if not self.OPENAI_API_KEY:
            raise ValueError(
                "OPENAI_API_KEY is not set. "
                "Please set it in your .env file or environment variables."
            )

    def ensure_generated_dir(self) -> None:
        """Create the generated directory if it doesn't exist."""
        self.GENERATED_DIR.mkdir(parents=True, exist_ok=True)


settings = Settings()
