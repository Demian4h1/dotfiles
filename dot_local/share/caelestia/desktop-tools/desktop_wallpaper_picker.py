#!/usr/bin/env python3
"""Obsidian-style slanted-card wallpaper selector for the desktop."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time

HOME = Path.home()
CONFIG_DIR = HOME / '.config/caelestia/wallpaper-picker'
SHELL_QML = CONFIG_DIR / 'shell.qml'
CACHE_DIR_NAME = Path('.cache/caelestia/wallpapers/carousel')
DATA_FILE_NAME = Path('.cache/caelestia/wallpapers/carousel.json')
RUNTIME_DIR = Path(os.environ.get('XDG_RUNTIME_DIR') or '/tmp')
PID_FILE = RUNTIME_DIR / f'desktop-wallpaper-picker-{os.getuid()}.pid'
LOG_FILE = RUNTIME_DIR / f'desktop-wallpaper-picker-{os.getuid()}.log'
QUICKSHELL = 'qs'
WALLPAPER_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.webp', '.tif', '.tiff'}

# Slanted card geometry. The card is a parallelogram with horizontal top and
# bottom edges; the top edge is shifted right by SHEAR_RATIO * height.
CARD_WIDTH = 880
CARD_HEIGHT = 495
SHEAR_RATIO = 0.22
CARD_PAD_X = 32
CARD_PAD_TOP = 26
CARD_PAD_BOTTOM = 44
CARD_VERSION = 1
CANVAS_WIDTH = CARD_WIDTH + round(CARD_HEIGHT * SHEAR_RATIO) + CARD_PAD_X * 2
CANVAS_HEIGHT = CARD_HEIGHT + CARD_PAD_TOP + CARD_PAD_BOTTOM
BACKGROUND_VERSION = 2
BACKGROUND_SIZE = (960, 540)


def atomic_write(path: Path, text: str, mode: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
    try:
        with os.fdopen(descriptor, 'w') as stream:
            stream.write(text)
        os.chmod(name, mode if mode is not None else (path.stat().st_mode & 0o777 if path.exists() else 0o644))
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def atomic_save(image, path: Path, image_format: str, **kwargs) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
    os.close(descriptor)
    temporary = Path(name)
    try:
        image.save(temporary, image_format, **kwargs)
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def cache_key(path: Path) -> str:
    return hashlib.sha256(str(Path(path).resolve()).encode()).hexdigest()[:20]


def _stamp(path: Path, version: int) -> dict:
    info = path.stat()
    return {'source': str(path.resolve()), 'mtime_ns': info.st_mtime_ns,
            'size': info.st_size, 'version': version}


def _cached(cache_file: Path, meta_file: Path, stamp: dict) -> bool:
    try:
        return cache_file.is_file() and meta_file.is_file() and json.loads(meta_file.read_text()) == stamp
    except (OSError, ValueError):
        return False


def carousel_card(path: Path, *, home: Path = HOME) -> Path | None:
    """Render one wallpaper as a slanted RGBA card with a soft baked shadow."""
    from PIL import Image, ImageFilter, ImageOps

    path = Path(path).resolve()
    if not path.is_file() or path.suffix.lower() not in WALLPAPER_EXTENSIONS:
        return None
    cache = home / CACHE_DIR_NAME
    key = cache_key(path)
    card_file = cache / (key + '.png')
    meta_file = cache / (key + '.json')
    try:
        stamp = _stamp(path, CARD_VERSION)
    except OSError:
        return None
    if _cached(card_file, meta_file, stamp):
        return card_file
    try:
        with Image.open(path) as source:
            image = ImageOps.exif_transpose(source).convert('RGB')
            image = ImageOps.fit(image, (CARD_WIDTH, CARD_HEIGHT),
                                 method=Image.Resampling.LANCZOS)
        rgba = image.convert('RGBA')
        shear = round(CARD_HEIGHT * SHEAR_RATIO)
        # Affine source->canvas map for a right-leaning parallelogram:
        # the top edge is shifted right by `shear`, bottom edge stays in place.
        coefficients = (
            1.0,
            shear / CARD_HEIGHT,
            -CARD_PAD_X - shear - (shear / CARD_HEIGHT) * CARD_PAD_TOP,
            0.0,
            1.0,
            -CARD_PAD_TOP,
        )
        sheared = rgba.transform(
            (CANVAS_WIDTH, CANVAS_HEIGHT), Image.Transform.AFFINE, coefficients,
            resample=Image.Resampling.BICUBIC, fillcolor=(0, 0, 0, 0))

        # Soft shadow under the same parallelogram shape.
        alpha = sheared.getchannel('A')
        shadow_alpha = alpha.filter(ImageFilter.GaussianBlur(16)).point(lambda value: int(value * 0.62))
        shadow = Image.new('RGBA', (CANVAS_WIDTH, CANVAS_HEIGHT), (0, 0, 0, 0))
        shadow.putalpha(shadow_alpha)
        canvas = Image.new('RGBA', (CANVAS_WIDTH, CANVAS_HEIGHT), (0, 0, 0, 0))
        canvas.alpha_composite(shadow, (6, 18))
        canvas.alpha_composite(sheared)

        atomic_save(canvas, card_file, 'PNG')
        atomic_write(meta_file, json.dumps(stamp) + '\n')
        return card_file
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError):
        return None


def blurred_background(path: Path, *, home: Path = HOME) -> Path | None:
    """Render a soft, darkened backdrop from the active wallpaper."""
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps

    path = Path(path).resolve()
    if not path.is_file() or path.suffix.lower() not in WALLPAPER_EXTENSIONS:
        return None
    cache = home / CACHE_DIR_NAME
    key = cache_key(path)
    background_file = cache / (key + '-background.jpg')
    meta_file = cache / (key + '-background.json')
    try:
        stamp = _stamp(path, BACKGROUND_VERSION)
    except OSError:
        return None
    if _cached(background_file, meta_file, stamp):
        return background_file
    try:
        with Image.open(path) as source:
            image = ImageOps.exif_transpose(source).convert('RGB')
            image = ImageOps.fit(image, BACKGROUND_SIZE, method=Image.Resampling.LANCZOS)
        image = image.filter(ImageFilter.GaussianBlur(10))
        image = ImageEnhance.Brightness(image).enhance(0.72)
        image = ImageEnhance.Color(image).enhance(0.88)
        atomic_save(image, background_file, 'JPEG', quality=88, optimize=True)
        atomic_write(meta_file, json.dumps(stamp) + '\n')
        return background_file
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError):
        return None


def read_current_wallpaper(*, home: Path = HOME) -> str:
    path_file = home / '.local/state/caelestia/wallpaper/path.txt'
    try:
        value = path_file.read_text().strip()
    except OSError:
        value = ''
    if value:
        try:
            return str(Path(value).expanduser().resolve())
        except OSError:
            return value
    if home == HOME:
        try:
            from caelestia.utils.wallpaper import get_wallpaper
            current = get_wallpaper()
            if current:
                return str(Path(current).resolve())
        except Exception:
            pass
    return ''


def prepare_gallery(images=None, *, home: Path = HOME) -> dict:
    """Build the JSON manifest and cached slanted cards for the picker."""
    from desktop_palette import pretty_wallpaper_name, wallpaper_images

    source_images = list(images) if images is not None else wallpaper_images(home=home)
    if not source_images:
        raise ValueError('Add wallpaper images to ' + str(home / 'Pictures/Wallpapers'))
    images = [Path(image).resolve() for image in source_images]
    current = read_current_wallpaper(home=home)
    current_path = None
    for image in images:
        if str(image) == current:
            current_path = image
            break
    if current_path is None:
        current_path = images[0]
    current_index = images.index(current_path)
    background_source = current_path
    if not background_source.is_file():
        background_source = images[0]

    def render(image: Path):
        return image, carousel_card(image, home=home)

    with ThreadPoolExecutor(max_workers=min(4, len(images))) as pool:
        cards = list(pool.map(render, images))
    background = blurred_background(background_source, home=home)

    entries = []
    for image, card in cards:
        entry = {
            'path': str(image),
            'name': pretty_wallpaper_name(image),
            'card': str(card) if card is not None else None,
        }
        entries.append(entry)
    data = {
        'current': current_index,
        'currentPath': str(current_path),
        'background': str(background) if background is not None else None,
        'images': entries,
    }
    atomic_write(home / DATA_FILE_NAME, json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    return data


def process_args(pid: int) -> list[str] | None:
    try:
        raw = Path(f'/proc/{pid}/cmdline').read_bytes()
    except OSError:
        return None
    return [part.decode(errors='replace') for part in raw.split(b'\0') if part]


def launcher_args(args: list[str]) -> bool:
    """Return whether an argument vector is the wallpaper picker process."""
    if not args:
        return False
    if Path(args[0]).name not in ('qs', 'quickshell'):
        return False
    for index, arg in enumerate(args[1:], start=1):
        if arg in ('-p', '--path') and index + 1 < len(args):
            try:
                return Path(args[index + 1]).expanduser().resolve() == CONFIG_DIR.resolve()
            except OSError:
                return False
        if arg.startswith('--path='):
            try:
                return Path(arg.split('=', 1)[1]).expanduser().resolve() == CONFIG_DIR.resolve()
            except OSError:
                return False
    return False


def is_picker_process(pid: int) -> bool:
    if pid <= 1:
        return False
    args = process_args(pid)
    return bool(args and launcher_args(args))


def running_pid(pid_file: Path | None = None) -> int | None:
    path = pid_file if pid_file is not None else PID_FILE
    try:
        pid = int(path.read_text().strip())
    except (OSError, ValueError):
        return None
    return pid if is_picker_process(pid) else None


def close(pid_file: Path | None = None) -> bool:
    path = pid_file if pid_file is not None else PID_FILE
    pid = running_pid(path)
    if pid is None:
        path.unlink(missing_ok=True)
        return False
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    else:
        deadline = time.monotonic() + 1.0
        while time.monotonic() < deadline and is_picker_process(pid):
            time.sleep(0.02)
        if is_picker_process(pid):
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    path.unlink(missing_ok=True)
    return True


def launch(*, home: Path = HOME, pid_file: Path | None = None,
           log_file: Path | None = None) -> int:
    if not shutil.which(QUICKSHELL):
        raise RuntimeError('Quickshell (qs) is not installed')
    if not SHELL_QML.is_file():
        raise RuntimeError(f'The wallpaper picker configuration is missing: {SHELL_QML}')
    pid_path = pid_file if pid_file is not None else PID_FILE
    log_path = log_file if log_file is not None else LOG_FILE
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open('wb') as log:
        process = subprocess.Popen(
            [QUICKSHELL, '-p', str(CONFIG_DIR)],
            stdin=subprocess.DEVNULL, stdout=log, stderr=log,
            start_new_session=True, close_fds=True,
        )
    pid_path.parent.mkdir(parents=True, exist_ok=True)
    pid_path.write_text(f'{process.pid}\n')
    return process.pid


def open_picker(images=None, *, home: Path = HOME) -> int:
    """Toggle the picker. Preparing the gallery only happens when opening."""
    if running_pid() is not None:
        close()
        return 0
    prepare_gallery(images=images, home=home)
    return launch(home=home)


def main() -> int:
    try:
        open_picker()
        return 0
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
