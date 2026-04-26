"""
Theme configuration model for portfolio customization.
The AI Design Agent fills this with colors and fonts tailored to each user.
Maps directly to CSS custom properties in the template.
"""

from pydantic import BaseModel, Field


class ThemeConfig(BaseModel):
    """Theme configuration — maps directly to CSS custom properties."""
    primary: str = Field(default="#7c3aed", description="Primary accent color (hex)")
    secondary: str = Field(default="#3b82f6", description="Secondary accent color (hex)")
    accent: str = Field(default="#06b6d4", description="Third accent color (hex)")
    background: str = Field(default="#06060e", description="Page background color")
    bg_light: str = Field(default="#0c0c1d", description="Lighter background for depth")
    surface: str = Field(default="rgba(255,255,255,0.03)", description="Card surface color")
    surface_hover: str = Field(default="rgba(255,255,255,0.06)", description="Card hover surface")
    border: str = Field(default="rgba(255,255,255,0.07)", description="Border color")
    text: str = Field(default="#eeeef6", description="Primary text color")
    text_secondary: str = Field(default="#9a9ab8", description="Secondary text color")
    text_muted: str = Field(default="#5a5a78", description="Muted text color")
    heading_font: str = Field(default="Inter", description="Google Font for headings")
    body_font: str = Field(default="DM Sans", description="Google Font for body text")
