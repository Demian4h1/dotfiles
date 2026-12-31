#!/usr/bin/env python3
"""One compact Waybar indicator with CPU and memory details on hover."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import time


def cpu_snapshot(path: Path = Path('/proc/stat')) -> tuple[int, int]:
    fields = path.read_text().splitlines()[0].split()
    if fields[0] != 'cpu' or len(fields) < 5:
        raise ValueError('CPU statistics are unavailable')
    values = [int(value) for value in fields[1:9]]
    return sum(values), values[3] + (values[4] if len(values) > 4 else 0)


def memory_snapshot(path: Path = Path('/proc/meminfo')) -> dict[str, int]:
    values = {}
    for line in path.read_text().splitlines():
        key, value = line.split(':', 1)
        values[key] = int(value.split()[0])
    return values


def temperature_snapshot(root: Path = Path('/sys/class/thermal')) -> float | None:
    readings = []
    for zone in sorted(root.glob('thermal_zone*')):
        try:
            kind = (zone / 'type').read_text().strip()
            value = int((zone / 'temp').read_text().strip()) / 1000
        except (OSError, ValueError):
            continue
        readings.append((kind, value))
    for wanted in ('x86_pkg_temp', 'coretemp', 'acpitz'):
        for kind, value in readings:
            if kind == wanted:
                return value
    return readings[0][1] if readings else None


def disk_snapshot(path: Path = Path('/')) -> dict[str, int]:
    usage = shutil.disk_usage(path)
    return {'total': usage.total, 'used': usage.used, 'free': usage.free}


def indicator(previous: tuple[int, int], current: tuple[int, int], memory: dict[str, int],
              temperature: float | None = None, disk: dict[str, int] | None = None) -> dict:
    elapsed = current[0] - previous[0]
    cpu = max(0, min(100, 100 * (1 - (current[1] - previous[1]) / elapsed))) if elapsed > 0 else 0
    total = memory['MemTotal']
    available = memory.get('MemAvailable', memory.get('MemFree', 0))
    used = max(0, total - available)
    percent = 100 * used / total
    if percent >= 95 or cpu >= 95 or (temperature is not None and temperature >= 90):
        state = 'critical'
    elif percent >= 85 or cpu >= 85 or (temperature is not None and temperature >= 80):
        state = 'warning'
    else:
        state = 'normal'
    gib = 1024 * 1024
    lines = ['<b>System monitor</b>',
             f'CPU: {cpu:.0f}%',
             f'RAM: {used / gib:.1f} / {total / gib:.1f} GiB ({percent:.0f}%)',
             f'Swap: {(memory.get("SwapTotal", 0) - memory.get("SwapFree", 0)) / gib:.1f} GiB used']
    if temperature is not None:
        lines.append(f'CPU temp: {temperature:.0f}°C')
    if disk is not None and disk.get('total'):
        disk_percent = 100 * disk['used'] / disk['total']
        disk_gib = 1024 ** 3
        lines.append(f'Disk: {disk["used"] / disk_gib:.1f} / {disk["total"] / disk_gib:.1f} GiB ({disk_percent:.0f}%)')
    lines.extend(['', 'Click to open system monitor'])
    parts = [f'󰍛 {percent:.0f}%']
    if temperature is not None:
        parts.append(f'󰔏 {temperature:.0f}°')
    return {'text': '  '.join(parts), 'class': state, 'tooltip': '\n'.join(lines),
            'percentage': round(percent)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--once', action='store_true', help='print one reading and exit')
    args = parser.parse_args()
    previous = cpu_snapshot()
    time.sleep(0.1)
    try:
        while True:
            current = cpu_snapshot()
            print(json.dumps(indicator(previous, current, memory_snapshot(),
                                       temperature_snapshot(), disk_snapshot())), flush=True)
            if args.once:
                break
            previous = current
            time.sleep(5)
    except BrokenPipeError:
        pass


if __name__ == '__main__':
    main()
