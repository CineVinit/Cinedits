"""Media inspection and thumbnail helpers for CineEditor."""
from __future__ import annotations
import json, shutil, subprocess, sys
from pathlib import Path

VIDEO_EXTS = {'.mp4', '.mov', '.avi', '.mkv', '.m4v', '.webm', '.mpeg', '.mpg'}
AUDIO_EXTS = {'.mp3', '.wav', '.aac', '.m4a', '.flac', '.ogg', '.wma'}
IMAGE_EXTS = {'.png', '.jpg', '.jpeg', '.bmp', '.webp'}


def find_tool(name: str) -> str | None:
    """Find a media executable, preferring tools bundled beside the app."""
    exe_name = name + ('.exe' if sys.platform == 'win32' and not name.lower().endswith('.exe') else '')
    candidates = []
    if getattr(sys, 'frozen', False):
        app_dir = Path(sys.executable).resolve().parent
        candidates.extend([app_dir / 'tools' / exe_name, app_dir / exe_name])
    else:
        project_dir = Path(__file__).resolve().parents[1]
        candidates.extend([project_dir / 'tools' / exe_name, project_dir / exe_name])
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return shutil.which(name) or shutil.which(exe_name)


def probe(path: str) -> dict:
    ffprobe = find_tool('ffprobe')
    if not ffprobe:
        raise RuntimeError('FFprobe was not found. Install FFmpeg and add its bin folder to PATH.')
    p = subprocess.run([ffprobe, '-v', 'error', '-show_streams', '-show_format', '-of', 'json', path],
                       capture_output=True, text=True, timeout=30)
    if p.returncode:
        raise RuntimeError(p.stderr.strip() or 'Could not read this media file.')
    data = json.loads(p.stdout)
    streams = data.get('streams', [])
    video = next((s for s in streams if s.get('codec_type') == 'video'), {})
    audio = next((s for s in streams if s.get('codec_type') == 'audio'), {})
    duration = float(data.get('format', {}).get('duration') or video.get('duration') or audio.get('duration') or 0)
    return {'path': str(Path(path).resolve()), 'name': Path(path).name, 'duration': duration,
            'width': int(video.get('width') or 0), 'height': int(video.get('height') or 0),
            'fps': video.get('r_frame_rate', '0/1'), 'has_video': bool(video), 'has_audio': bool(audio),
            'format': data.get('format', {}).get('format_name', '')}


def make_thumbnail(path: str, output: str, seconds: float = 0.5, width: int = 320) -> bool:
    ffmpeg = find_tool('ffmpeg')
    if not ffmpeg:
        return False
    p = subprocess.run([ffmpeg, '-y', '-loglevel', 'error', '-ss', str(max(0, seconds)), '-i', path,
                        '-frames:v', '1', '-vf', f'scale={width}:-2', output],
                       capture_output=True, timeout=30)
    return p.returncode == 0 and Path(output).exists()
