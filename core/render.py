"""FFmpeg export pipeline with V1 base, V2 overlays and animated keyframes."""
from __future__ import annotations
import json, shutil, subprocess, time
from pathlib import Path
from .project import evaluate_keyframes
from .media import find_tool


def _num(value):
    return f'{float(value):.6f}'


def _escape_expr(expr):
    return expr.replace(',', r'\,')


def _keyframe_expr(frames, default, start, prop):
    """Build a piecewise FFmpeg expression using global timeline time t."""
    if not frames:
        return _num(default)
    ordered = sorted(frames, key=lambda f: float(f['time']))
    local_t = f'(t-{_num(start)})'
    first_time = float(ordered[0]['time'])
    expr = _num(ordered[-1]['value'])
    # Build from the final segment backwards so every interval has the right bounds.
    for left, right in reversed(list(zip(ordered, ordered[1:]))):
        t0, t1 = float(left['time']), float(right['time'])
        p = f'(({local_t}-{_num(t0)})/{_num(t1-t0)})'
        mode = left.get('interpolation', 'linear')
        if mode == 'ease-in': p = f'({p})*({p})'
        elif mode == 'ease-out': p = f'1-(1-({p}))*(1-({p}))'
        elif mode == 'ease-in-out': p = f'3*({p})*({p})-2*({p})*({p})*({p})'
        segment = f'({_num(left["value"])}+({_num(right["value"])}-{_num(left["value"])})*{p})'
        expr = f'if(lt({local_t},{_num(t1)}),{segment},{expr})'
    return f'if(lt({local_t},{_num(first_time)}),{_num(ordered[0]["value"])},{expr})'


def build_command(project: dict, output: str, preset='720p', crf=23):
    ffmpeg = find_tool('ffmpeg')
    if not ffmpeg:
        raise RuntimeError('FFmpeg was not found. Install FFmpeg and add its bin folder to PATH.')
    settings = project['settings']
    presets = {'480p': (854, 480), '720p': (1280, 720), '1080p': (1920, 1080), 'project': (int(settings['width']), int(settings['height']))}
    width, height = presets[preset]
    fps = int(settings.get('fps', 30))
    inputs, filters, audio_inputs = [], [], []
    videos_v1 = sorted(project['tracks'].get('V1', []), key=lambda c: float(c['timeline_start']))
    videos_v2 = sorted(project['tracks'].get('V2', []), key=lambda c: float(c['timeline_start']))
    if not videos_v1:
        raise ValueError('Add at least one video clip to track V1 before exporting.')
    all_clips = [c for track in ('V1', 'V2', 'A1', 'A2') for c in project['tracks'].get(track, [])]
    total_duration = max((float(c['timeline_start']) + max(0.0, float(c['source_out']) - float(c['source_in'])) for c in all_clips), default=0.1)
    total_duration = max(total_duration, 0.1)
    filters.append(f'color=c=black:s={width}x{height}:r={fps}:d={_num(total_duration)},format=rgba[vbase]')
    current_video = 'vbase'

    # Every video clip is placed at its true timeline position. V1 is composited first,
    # then V2, so clips may overlap without shifting later clips in time.
    video_number = 0
    for track_name, clips in (('V1', videos_v1), ('V2', videos_v2)):
        for clip in clips:
            pos = float(clip['timeline_start'])
            source_in = float(clip['source_in'])
            duration = max(0.0, float(clip['source_out']) - source_in)
            if duration <= 0:
                continue
            inputs += ['-i', clip['path']]
            source_index = sum(1 for x in inputs if x == '-i') - 1
            kf = clip.get('keyframes', {})
            scale_expr = _keyframe_expr(kf.get('scale', []), 1.0, pos, 'scale')
            x_expr = _keyframe_expr(kf.get('x', []), 0.0, pos, 'x')
            y_expr = _keyframe_expr(kf.get('y', []), 0.0, pos, 'y')
            opacity_expr = _keyframe_expr(kf.get('opacity', []), 1.0, pos, 'opacity')
            prepared = f'vsrc{video_number}'
            opacity = _escape_expr(opacity_expr.replace('(t-', '(T-'))
            fit_w = f"min({width},{height}*dar)*({scale_expr})"
            fit_h = f"min({height},{width}/dar)*({scale_expr})"
            filters.append(f"[{source_index}:v]trim=start={_num(source_in)}:duration={_num(duration)},setpts=PTS-STARTPTS+{_num(pos)}/TB,scale=w='{_escape_expr(fit_w)}':h='{_escape_expr(fit_h)}':eval=frame,format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='alpha(X,Y)*{opacity}'[{prepared}]")
            out = f'vcomp{video_number}'
            x = _escape_expr(f'(W-w)/2+({x_expr})*W')
            y = _escape_expr(f'(H-h)/2+({y_expr})*H')
            filters.append(f"[{current_video}][{prepared}]overlay=x='{x}':y='{y}':eof_action=pass:shortest=0:enable='between(t,{_num(pos)},{_num(pos+duration)})'[{out}]")
            current_video = out
            if clip.get('has_audio', False):
                delay = int(pos * 1000)
                vol = _keyframe_expr(kf.get('volume', []), clip.get('volume', 1.0), pos, 'volume')
                filters.append(f'[{source_index}:a]atrim=start={_num(source_in)}:duration={_num(duration)},asetpts=PTS-STARTPTS,volume={_escape_expr(vol)}:eval=frame,adelay={delay}|{delay}[a{len(audio_inputs)}]')
                audio_inputs.append(f'[a{len(audio_inputs)}]')
            video_number += 1
    for track in ('A1', 'A2'):
        for clip in sorted(project['tracks'].get(track, []), key=lambda c: float(c['timeline_start'])):
            inputs += ['-i', clip['path']]
            source_index = sum(1 for x in inputs if x == '-i') - 1
            delay = max(0, int(float(clip['timeline_start']) * 1000))
            source_in = float(clip['source_in'])
            duration = max(0, float(clip['source_out']) - source_in)
            volume = _keyframe_expr(clip.get('keyframes', {}).get('volume', []), clip.get('volume', 1.0), float(clip['timeline_start']), 'volume')
            filters.append(f'[{source_index}:a]atrim=start={_num(source_in)}:duration={_num(duration)},asetpts=PTS-STARTPTS,volume={_escape_expr(volume)}:eval=frame,adelay={delay}|{delay}[a{len(audio_inputs)}]')
            audio_inputs.append(f'[a{len(audio_inputs)}]')
            total_duration = max(total_duration, float(clip['timeline_start']) + duration)
    silent_index = sum(1 for x in inputs if x == '-i')
    inputs += ['-f', 'lavfi', '-i', 'anullsrc=channel_layout=stereo:sample_rate=48000']
    filters.append(f'[{silent_index}:a]atrim=duration={max(total_duration, 0.1):.6f}[asilent]')
    audio_inputs.append('[asilent]')
    filters.append(''.join(audio_inputs) + f'amix=inputs={len(audio_inputs)}:duration=longest:dropout_transition=0[aout]')
    cmd = [ffmpeg, '-y', '-hide_banner', '-loglevel', 'error', *inputs, '-filter_complex', ';'.join(filters),
           '-map', f'[{current_video}]', '-map', '[aout]', '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', str(crf),
           '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k', '-t', f'{max(total_duration, 0.1):.6f}', '-movflags', '+faststart', output]
    return cmd


def export_project(project: dict, output: str, preset='720p', progress_callback=None, cancel_event=None):
    cmd = build_command(project, output, preset)
    process = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    while process.poll() is None:
        if cancel_event and cancel_event.is_set():
            process.terminate()
            try: process.wait(timeout=3)
            except subprocess.TimeoutExpired: process.kill()
            raise RuntimeError('Export cancelled.')
        if progress_callback: progress_callback(None)
        time.sleep(0.25)
    error = process.stderr.read() if process.stderr else ''
    if process.returncode:
        raise RuntimeError(error.strip() or 'FFmpeg export failed.')
    if not Path(output).exists() or Path(output).stat().st_size == 0:
        raise RuntimeError('Export did not produce a valid output file.')
    probe = find_tool('ffprobe')
    check = subprocess.run([probe, '-v', 'error', '-show_entries', 'format=duration', '-of', 'json', output], capture_output=True, text=True)
    if check.returncode or not json.loads(check.stdout).get('format', {}).get('duration'):
        raise RuntimeError('Export file verification failed.')
    return output
