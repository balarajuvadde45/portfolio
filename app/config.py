"""
Configuration module for the Portfolio Agent.
Loads environment variables and provides application settings.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file
load_dotenv()


class Settings:
    """Application settings loaded from environment variables."""

    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")

    # Model for fast tasks: resume extraction, design spec, architect
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    # Model for code generation: needs higher quality output
    OPENAI_CODE_MODEL: str = os.getenv("OPENAI_CODE_MODEL", "gpt-4o-mini")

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
