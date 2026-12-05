"""Rutas de las apps que el motor aplica tras generar la paleta."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass(frozen=True, slots=True)
class AppPaths:
    """Rutas que necesita cada integración de apps."""

    brave_roots: tuple[Path, ...]
    equibop_themes: tuple[Path, ...]
    obs_base: Path
    obs_base_fallback: Path
    obs_themes: tuple[Path, ...]
    materialgram_template: Path
    materialgram_themes: tuple[Path, ...]

    @classmethod
    def from_environment(cls, environ: Mapping[str, str]) -> AppPaths:
        """Construye las rutas respetando XDG y el HOME efectivo."""
        home = Path(environ.get("HOME", str(Path.home()))).expanduser()
        config_home = Path(
            environ.get("XDG_CONFIG_HOME", home / ".config")
        ).expanduser()

        # EquiBop puede vivir en el sistema o como Flatpak. El Flatpak no
        # tiene acceso a ~/.config, así que su tema va a ~/.var/app.
        equibop_root = home / ".var" / "app" / "org.equicord.equibop"
        equibop_themes = (
            config_home
            / "equibop"
            / "themes"
            / "midnight-accent-kde.theme.css",
        )
        if equibop_root.is_dir():
            equibop_themes += (
                equibop_root
                / "config"
                / "equibop"
                / "themes"
                / "midnight-accent-kde.theme.css",
            )

        return cls(
            brave_roots=(
                config_home / "BraveSoftware" / "Brave-Browser",
                home
                / ".var"
                / "app"
                / "com.brave.Browser"
                / "config"
                / "BraveSoftware"
                / "Brave-Browser",
            ),
            equibop_themes=equibop_themes,
            obs_base=home
            / ".var"
            / "app"
            / "com.obsproject.Studio"
            / "config"
            / "obs-studio"
                / "themes"
                / "Venom.obt",
            obs_base_fallback=config_home
            / "accent-theme"
            / "templates"
            / "obs"
            / "base.obt",
            obs_themes=(
                home
                / ".var"
                / "app"
                / "com.obsproject.Studio"
                / "config"
                / "obs-studio"
                / "themes"
                / "Dinamico.obt",
                config_home / "obs-studio" / "themes" / "Dinamico.obt",
            ),
            materialgram_template=config_home
            / "accent-theme"
            / "templates"
            / "materialgram"
            / "materialgram.tdesktop-theme",
            materialgram_themes=(
                home
                / ".var"
                / "app"
                / "io.github.kukuruzka165.materialgram"
                / "data"
                / "materialgram"
                / "tdata"
                / "Dinamico.tdesktop-theme",
                config_home / "materialgram" / "themes" / "Dinamico.tdesktop-theme",
                home / "Documents" / "Dinamico.tdesktop-theme",
            ),
        )
