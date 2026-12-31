#!/usr/bin/env python3
"""Install Caelestia Minimal without restarting SDDM; keep a restorable backup."""
import argparse
import configparser
from datetime import datetime
import os
from pathlib import Path
import shutil
import sys
import tempfile

THEME = "caelestia-minimal"
SOURCE = Path(__file__).resolve().parent / "themes" / THEME
MEMBERS = ("Main.qml", "metadata.desktop", "theme.conf", "preview.png", "assets", "components")


def parser_for(path):
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str
    if path.is_file():
        parser.read(path)
    return parser


def effective_theme(system_root):
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str
    paths = sorted((system_root / "usr/lib/sddm/sddm.conf.d").glob("*.conf"))
    paths += sorted((system_root / "etc/sddm.conf.d").glob("*.conf"))
    paths.append(system_root / "etc/sddm.conf")
    parser.read([str(p) for p in paths if p.is_file()])
    return parser.get("Theme", "Current", fallback=""), parser.get("Theme", "ThemeDir", fallback="/usr/share/sddm/themes")


def atomic_write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix="." + path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            stream.write(content)
        os.chmod(name, 0o644)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def restore(backup, system_root):
    manifest = backup / "manifest.txt"
    if not manifest.is_file():
        raise RuntimeError(f"Not a theme backup: {backup}")
    # The manifest contains only the three fixed paths managed by this installer.
    allowed = {"etc/sddm.conf", "etc/sddm.conf.d/90-caelestia-minimal.conf", f"usr/share/sddm/themes/{THEME}"}
    entries = []
    for line in manifest.read_text().splitlines():
        existed, relative = line.split(" ", 1)
        if relative not in allowed or existed not in {"yes", "no"}:
            raise RuntimeError("Invalid backup manifest")
        entries.append((existed, relative))
    if {relative for _, relative in entries} != allowed:
        raise RuntimeError("Incomplete backup manifest")
    for existed, relative in reversed(entries):
        target = system_root / relative
        saved = backup / relative
        if target.is_dir() and not target.is_symlink():
            shutil.rmtree(target)
        else:
            target.unlink(missing_ok=True)
        if existed == "yes":
            target.parent.mkdir(parents=True, exist_ok=True)
            if saved.is_dir():
                shutil.copytree(saved, target, symlinks=True)
            else:
                shutil.copy2(saved, target, follow_symlinks=False)
    print("Previous SDDM theme restored. Your current desktop session is still running.")


def install(system_root):
    for member in MEMBERS:
        if not (SOURCE / member).exists():
            raise RuntimeError(f"Missing theme file: {SOURCE / member}")
    metadata = parser_for(SOURCE / "metadata.desktop")
    if metadata.get("SddmGreeterTheme", "QtVersion", fallback="") != "6":
        raise RuntimeError("Qt 6 greeter metadata is missing")
    if system_root == Path("/") and not shutil.which("sddm-greeter-qt6"):
        raise RuntimeError("sddm-greeter-qt6 is not installed")

    theme_path = system_root / f"usr/share/sddm/themes/{THEME}"
    config_path = system_root / "etc/sddm.conf.d/90-caelestia-minimal.conf"
    main_path = system_root / "etc/sddm.conf"
    managed = (main_path, config_path, theme_path)
    # Refuse symlinks so installation and rollback affect only these named paths.
    for target in managed:
        if target.is_symlink():
            raise RuntimeError(f"Refusing to replace a symlink: {target}")

    backup_base = system_root / "var/lib/caelestia-minimal/backups"
    backup_base.mkdir(parents=True, exist_ok=True)
    backup = Path(tempfile.mkdtemp(prefix=datetime.now().strftime("%Y%m%d-%H%M%S-"), dir=backup_base))
    os.chmod(backup, 0o700)
    manifest = []
    for target in managed:
        relative = str(target.relative_to(system_root))
        existed = target.exists()
        manifest.append(f'{"yes" if existed else "no"} {relative}')
        if existed:
            saved = backup / relative
            saved.parent.mkdir(parents=True, exist_ok=True)
            if target.is_dir():
                shutil.copytree(target, saved, symlinks=True)
            else:
                shutil.copy2(target, saved)
    (backup / "manifest.txt").write_text("\n".join(manifest) + "\n")

    theme_path.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".caelestia-minimal-", dir=theme_path.parent))
    try:
        for member in MEMBERS:
            source = SOURCE / member
            if source.is_dir():
                shutil.copytree(source, stage / member)
            else:
                shutil.copy2(source, stage / member)
        for item in [stage, *stage.rglob("*")]:
            os.chmod(item, 0o755 if item.is_dir() else 0o644)
        if theme_path.exists():
            shutil.rmtree(theme_path)
        stage.rename(theme_path)
        config = "[Theme]\nCurrent=caelestia-minimal\nThemeDir=/usr/share/sddm/themes\n"
        atomic_write(config_path, config)

        # /etc/sddm.conf has precedence over the snippets. Preserve other settings.
        main = parser_for(main_path)
        if main.has_section("Theme"):
            changed = False
            for key, value in (("Current", THEME), ("ThemeDir", "/usr/share/sddm/themes")):
                if main.has_option("Theme", key):
                    main.set("Theme", key, value)
                    changed = True
            if changed:
                import io
                stream = io.StringIO()
                main.write(stream, space_around_delimiters=False)
                atomic_write(main_path, stream.getvalue())

        if effective_theme(system_root) != (THEME, "/usr/share/sddm/themes"):
            raise RuntimeError("Another SDDM config overrides the theme; rolled back")
    except BaseException:
        restore(backup, system_root)
        raise
    finally:
        if stage.exists():
            shutil.rmtree(stage)

    print("Caelestia Minimal installed and selected for the next login.")
    print("Your current desktop session is still running; SDDM was not restarted.")
    print(f"Backup: {backup}")
    print(f"Undo: sudo python3 {Path(__file__).resolve()} --restore {backup}")
    return backup


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restore", type=Path, metavar="BACKUP", help="restore a backup printed by the installer")
    parser.add_argument("--root", type=Path, default=Path("/"), help="alternate filesystem root for installer validation")
    args = parser.parse_args()
    system_root = args.root.resolve()
    if system_root == Path("/") and os.geteuid() != 0:
        parser.error(f"Run: sudo python3 {Path(__file__).resolve()}")
    try:
        if args.restore:
            backup = args.restore.resolve()
            base = system_root / "var/lib/caelestia-minimal/backups"
            if backup.parent != base:
                raise RuntimeError(f"Backup must be inside {base}")
            restore(backup, system_root)
        else:
            install(system_root)
    except (OSError, RuntimeError, configparser.Error) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
