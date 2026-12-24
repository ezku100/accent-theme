"""GTK en Plasma y avisos de instalación en Arch/CachyOS."""

from __future__ import annotations

from pathlib import Path

import pytest

from accent_theme.registry import parse_descriptor
from test_install_contract import (
    DESCRIPTORS_DIR,
    install_environment,
    run_installer,
)

KDE_IMPORT = "@import 'colors.css';"
OWN_IMPORT = "@import 'accent-theme.css';"


@pytest.mark.parametrize("version", ["3", "4"])
def test_gtk_colors_do_not_share_the_file_that_plasma_rewrites(version: str) -> None:
    """kde-gtk-config reescribe colors.css en cada inicio de sesión."""
    descriptor = parse_descriptor(DESCRIPTORS_DIR / f"gtk{version}.toml")

    assert descriptor.output_path == f"~/.config/gtk-{version}.0/accent-theme.css"


def test_install_loads_the_accent_after_the_plasma_colors(tmp_path: Path) -> None:
    environ, _ = install_environment(tmp_path)
    gtk = Path(environ["XDG_CONFIG_HOME"]) / "gtk-3.0"
    gtk.mkdir(parents=True)
    (gtk / "gtk.css").write_text(KDE_IMPORT, encoding="utf-8")
    (gtk / "colors.css").write_text("de plasma", encoding="utf-8")

    for _ in range(2):
        result = run_installer("instalar", environ)
        assert result.returncode == 0, result.stderr

    lines = (gtk / "gtk.css").read_text(encoding="utf-8").splitlines()
    assert lines == [KDE_IMPORT, OWN_IMPORT]
    assert (gtk / "colors.css").read_text(encoding="utf-8") == "de plasma"
    assert (gtk / "accent-theme.css").is_file()


def test_the_own_rules_of_the_user_still_win(tmp_path: Path) -> None:
    """GTK usa la última definición: la línea va tras los demás @import."""
    environ, _ = install_environment(tmp_path)
    gtk = Path(environ["XDG_CONFIG_HOME"]) / "gtk-3.0"
    gtk.mkdir(parents=True)
    own = "@define-color accent_color #ff0000;"
    other = '@import url("otro.css");'
    (gtk / "gtk.css").write_text(f"{KDE_IMPORT}\n{other}\n\n{own}\n", encoding="utf-8")

    for _ in range(2):
        assert run_installer("instalar", environ).returncode == 0

    lines = (gtk / "gtk.css").read_text(encoding="utf-8").splitlines()
    assert lines == [KDE_IMPORT, other, OWN_IMPORT, "", own]


def test_plasma_does_not_add_its_import_after_ours(tmp_path: Path) -> None:
    """Si falta su línea, kde-gtk-config la pone al final y ganaría Plasma."""
    environ, _ = install_environment(tmp_path)

    assert run_installer("instalar", environ).returncode == 0

    gtk = Path(environ["XDG_CONFIG_HOME"]) / "gtk-3.0"
    lines = (gtk / "gtk.css").read_text(encoding="utf-8").splitlines()
    assert lines == [KDE_IMPORT, OWN_IMPORT]
    assert (gtk / "colors.css").is_file()


def test_a_read_only_gtk_css_does_not_stop_the_installer(tmp_path: Path) -> None:
    """Con Home Manager gtk.css es de sólo lectura."""
    environ, _ = install_environment(tmp_path)
    gtk = Path(environ["XDG_CONFIG_HOME"]) / "gtk-3.0"
    gtk.mkdir(parents=True)
    css = gtk / "gtk.css"
    css.write_text(f"{KDE_IMPORT}\n", encoding="utf-8")
    css.chmod(0o444)

    result = run_installer("instalar", environ)

    assert result.returncode == 0, result.stderr
    assert str(css) in result.stderr
    assert OWN_IMPORT in result.stderr
    assert css.read_text(encoding="utf-8") == f"{KDE_IMPORT}\n"


def test_a_read_only_gtk_css_does_not_stop_the_uninstaller(tmp_path: Path) -> None:
    environ, _ = install_environment(tmp_path)
    gtk = Path(environ["XDG_CONFIG_HOME"]) / "gtk-3.0"
    gtk.mkdir(parents=True)
    css = gtk / "gtk.css"
    css.write_text(f"{KDE_IMPORT}\n{OWN_IMPORT}\n", encoding="utf-8")
    css.chmod(0o444)
    installed = run_installer("instalar", environ)

    result = run_installer("desinstalar", environ)

    # Con la línea ya puesta a mano no hay nada que avisar.
    assert str(css) not in installed.stderr
    assert result.returncode == 0, result.stderr
    assert str(css) in result.stderr


def test_uninstall_leaves_gtk_as_it_was(tmp_path: Path) -> None:
    environ, _ = install_environment(tmp_path)
    gtk = Path(environ["XDG_CONFIG_HOME"]) / "gtk-4.0"
    gtk.mkdir(parents=True)
    (gtk / "gtk.css").write_text(f"{KDE_IMPORT}\n", encoding="utf-8")
    _ = run_installer("instalar", environ)

    result = run_installer("desinstalar", environ)

    assert result.returncode == 0, result.stderr
    assert (gtk / "gtk.css").read_text(encoding="utf-8") == f"{KDE_IMPORT}\n"
    assert not (gtk / "accent-theme.css").exists()


@pytest.mark.parametrize(
    ("release", "expected"),
    [
        ("ID=cachyos\nID_LIKE=arch\n", "sudo pacman -Syu --needed"),
        ("ID=arch\n", "sudo pacman -Syu --needed"),
        ("ID=pika\nID_LIKE=debian\n", "sudo apt install"),
    ],
)
def test_missing_dependencies_name_the_right_package_manager(
    tmp_path: Path, release: str, expected: str
) -> None:
    binaries = tmp_path / "bin"
    binaries.mkdir()
    os_release = tmp_path / "os-release"
    os_release.write_text(release, encoding="utf-8")
    environ = {
        "HOME": str(tmp_path),
        "PATH": str(binaries),
        "ACCENT_THEME_OS_RELEASE": str(os_release),
    }

    result = run_installer("instalar", environ)

    assert result.returncode != 0
    assert expected in result.stderr
