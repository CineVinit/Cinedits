"""Nondestructive CineEditor project model and keyframe helpers."""
from __future__ import annotations
import json
from pathlib import Path

PROJECT_VERSION = 1
TRACKS = ['V1', 'V2', 'A1', 'A2']
KEYFRAME_PROPERTIES = ('x', 'y', 'scale', 'opacity', 'volume')


def new_project(name='Untitled Project', width=1280, height=720, fps=30):
    return {'app': 'CineEditor', 'version': PROJECT_VERSION, 'name': name,
            'settings': {'width': width, 'height': height, 'fps': fps},
            'media': [], 'tracks': {t: [] for t in TRACKS}}


def save_project(project: dict, path: str):
    Path(path).write_text(json.dumps(project, indent=2), encoding='utf-8')


def load_project(path: str) -> dict:
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    if data.get('app') != 'CineEditor' or data.get('version') != PROJECT_VERSION:
        raise ValueError('This is not a supported CineEditor project file.')
    for track in TRACKS:
        data.setdefault('tracks', {}).setdefault(track, [])
    for clips in data['tracks'].values():
        for clip in clips:
            clip.setdefault('keyframes', {})
    return data


def clip_end(clip: dict) -> float:
    return float(clip['timeline_start']) + max(0.0, float(clip['source_out']) - float(clip['source_in']))


def add_keyframe(clip: dict, prop: str, time_seconds: float, value: float, interpolation='linear'):
    if prop not in KEYFRAME_PROPERTIES:
        raise ValueError(f'Unsupported keyframe property: {prop}')
    duration = max(0.0, float(clip['source_out']) - float(clip['source_in']))
    t = float(time_seconds)
    v = float(value)
    if t < 0 or t > duration + 1e-6:
        raise ValueError('Keyframe time must be inside the clip duration.')
    limits = {'x': (-2.0, 2.0), 'y': (-2.0, 2.0), 'scale': (0.05, 4.0),
              'opacity': (0.0, 1.0), 'volume': (0.0, 4.0)}
    lo, hi = limits[prop]
    if not lo <= v <= hi:
        raise ValueError(f'{prop} must be between {lo} and {hi}.')
    if interpolation not in ('linear', 'ease-in', 'ease-out', 'ease-in-out'):
        raise ValueError('Unsupported interpolation mode.')
    frames = clip.setdefault('keyframes', {}).setdefault(prop, [])
    frames[:] = [f for f in frames if abs(float(f['time']) - t) > 1e-6]
    frames.append({'time': t, 'value': v, 'interpolation': interpolation})
    frames.sort(key=lambda f: float(f['time']))


def evaluate_keyframes(frames: list[dict], t: float, default: float) -> float:
    """Evaluate keyframes with linear/eased interpolation; t is clip-local seconds."""
    if not frames:
        return float(default)
    ordered = sorted(frames, key=lambda f: float(f['time']))
    if t <= float(ordered[0]['time']):
        return float(ordered[0]['value'])
    if t >= float(ordered[-1]['time']):
        return float(ordered[-1]['value'])
    for left, right in zip(ordered, ordered[1:]):
        t0, t1 = float(left['time']), float(right['time'])
        if t0 <= t <= t1:
            p = (t - t0) / max(1e-9, t1 - t0)
            mode = left.get('interpolation', 'linear')
            if mode == 'ease-in': p = p * p
            elif mode == 'ease-out': p = 1 - (1 - p) ** 2
            elif mode == 'ease-in-out': p = 3 * p * p - 2 * p * p * p
            return float(left['value']) + (float(right['value']) - float(left['value'])) * p
    return float(default)


def split_clip(clip: dict, at_timeline_time: float):
    start = float(clip['timeline_start'])
    source_in, source_out = float(clip['source_in']), float(clip['source_out'])
    cut = source_in + at_timeline_time - start
    if cut <= source_in or cut >= source_out:
        raise ValueError('The playhead must be inside the selected clip.')
    left, right = dict(clip), dict(clip)
    left['source_out'] = cut
    right['source_in'] = cut
    right['timeline_start'] = at_timeline_time
    # Keyframe times are relative to each clip's visible start.
    offset = cut - source_in
    left_kf, right_kf = {}, {}
    for prop, frames in clip.get('keyframes', {}).items():
        left_kf[prop] = [dict(f) for f in frames if float(f['time']) <= offset]
        right_kf[prop] = [dict(f, time=float(f['time']) - offset) for f in frames if float(f['time']) >= offset]
    left['keyframes'], right['keyframes'] = left_kf, right_kf
    left['id'] = f"{clip.get('id', 'clip')}-L"
    right['id'] = f"{clip.get('id', 'clip')}-R"
    return left, right
