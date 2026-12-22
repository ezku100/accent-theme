"""Resolución de la fuente de color solicitada para el tema."""

from __future__ import annotations

import os
import pwd
import shutil
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING, Final

from accent_theme.sources.kde import read_kde_source
from accent_theme.sources.models import (
    SourceError,
    SourceKind,
    SourceRequest,
    ThemeSource,
)
from accent_theme.sources.waywallen import read_waywallen_source

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from accent_theme.paths import ThemePaths

SOURCE_REQUESTS: Final[tuple[SourceRequest, ...]] = ("auto", "kde", "waywallen")
NIRI_DESKTOP: Final = "niri"
KDE_TRUE_VALUES: Final = frozenset({"1", "true", "yes"})
KDE_PROCESSES: Final = frozenset({"kwin_wayland", "plasmashell", "ksmserver"})
LOGINCTL_TIMEOUT_SECONDS: Final = 2.0
PROCESS_DIR: Final = Path("/proc")


def _environment_source_kind(environ: Mapping[str, str]) -> SourceKind | None:
    """Resuelve la fuente con las variables de la sesión gráfica."""
    desktops = [
        token.strip().lower()
        for token in environ.get("XDG_CURRENT_DESKTOP", "").split(":")
        if token.strip()
    ]
    if desktops:
        return "waywallen" if NIRI_DESKTOP in desktops else "kde"
    if environ.get("KDE_FULL_SESSION", "").strip().lower() in KDE_TRUE_VALUES:
        return "kde"
    session_desktops = [
        value
        for variable in ("XDG_SESSION_DESKTOP", "DESKTOP_SESSION")
        if (value := environ.get(variable, "").strip().lower())
    ]
    if any(NIRI_DESKTOP in value for value in session_desktops):
        return "waywallen"
    if session_desktops:
        return "kde"
    return None


def _loginctl_value(
    binary: str,
    environ: Mapping[str, str],
    arguments: Sequence[str],
) -> str:
    """Ejecuta una consulta corta a loginctl y devuelve su salida."""
    try:
        process = subprocess.run(  # noqa: S603
            [binary, *arguments],
            capture_output=True,
            text=True,
            timeout=LOGINCTL_TIMEOUT_SECONDS,
            check=False,
            env=dict(environ),
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    if process.returncode != 0:
        return ""
    return process.stdout.strip()


def _loginctl_desktop(environ: Mapping[str, str]) -> str | None:
    """Consulta el escritorio de la sesión gráfica activa en logind."""
    binary = shutil.which("loginctl", path=environ.get("PATH", ""))
    if binary is None:
        return None
    user = environ.get("USER") or environ.get("LOGNAME")
    if not user:
        try:
            user = pwd.getpwuid(os.getuid()).pw_name
        except KeyError:
            return None
    session = _loginctl_value(
        binary,
        environ,
        ("show-user", user, "-p", "Display", "--value"),
    )
    if not session:
        return None
    desktop = _loginctl_value(
        binary,
        environ,
        ("show-session", session, "-p", "Desktop", "--value"),
    )
    return desktop or None


def _running_process_names() -> set[str]:
    """Nombres de los procesos del usuario actual."""
    names: set[str] = set()
    uid = os.geteuid()
    try:
        entries = list(PROCESS_DIR.iterdir())
    except OSError:
        return names
    for entry in entries:
        if not entry.name.isdigit():
            continue
        try:
            if entry.stat().st_uid != uid:
                continue
            comm = (entry / "comm").read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        name = comm.strip()
        if name:
            names.add(name)
    return names


def _runtime_source_kind(environ: Mapping[str, str]) -> SourceKind | None:
    """Detecta el compositor activo cuando el entorno no basta."""
    desktop = _loginctl_desktop(environ)
    if desktop:
        return "waywallen" if NIRI_DESKTOP in desktop.lower() else "kde"
    processes = _running_process_names()
    if processes & KDE_PROCESSES:
        return "kde"
    if NIRI_DESKTOP in processes:
        return "waywallen"
    return None


def resolve_source_kind(
    request: str,
    environ: Mapping[str, str],
    waywallen_config: Path | None = None,
) -> SourceKind:
    """Resuelve el tipo concreto de fuente para una petición.

    En ``auto`` manda la sesión gráfica: en KDE Plasma siempre se usa el
    acento de KDE, aunque Waywallen esté instalado o su configuración exista.
    Solo una sesión niri sigue el wallpaper de Waywallen. Si las variables de
    la sesión no llegan al proceso (servicios de usuario), se consulta logind
    y, en su defecto, los procesos del usuario; sin señales de niri se usa KDE.
    """
    if request not in SOURCE_REQUESTS:
        raise SourceError.invalid_source(request)
    if request != "auto":
        return request
    _ = waywallen_config
    from_environment = _environment_source_kind(environ)
    if from_environment is not None:
        return from_environment
    from_runtime = _runtime_source_kind(environ)
    if from_runtime is not None:
        return from_runtime
    return "kde"


def resolve_source(
    request: str,
    paths: ThemePaths,
    environ: Mapping[str, str],
) -> ThemeSource:
    """Resuelve la fuente concreta y delega en su lector."""
    kind = resolve_source_kind(request, environ, paths.waywallen_config)
    if kind == "waywallen":
        return read_waywallen_source(paths)
    return read_kde_source(paths, environ)
