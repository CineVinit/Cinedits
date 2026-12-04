import pytest
from core.project import add_keyframe, evaluate_keyframes, split_clip


def test_add_and_evaluate_linear_keyframes():
    clip = {'source_in': 0, 'source_out': 4, 'keyframes': {}}
    add_keyframe(clip, 'scale', 0, 1)
    add_keyframe(clip, 'scale', 2, 3)
    assert evaluate_keyframes(clip['keyframes']['scale'], 1, 1) == pytest.approx(2)
    assert evaluate_keyframes(clip['keyframes']['scale'], 3, 1) == pytest.approx(3)


def test_ease_in_interpolation():
    frames = [{'time': 0, 'value': 0, 'interpolation': 'ease-in'}, {'time': 2, 'value': 4}]
    assert evaluate_keyframes(frames, 1, 0) == pytest.approx(1)


def test_keyframe_validation():
    clip = {'source_in': 0, 'source_out': 2, 'keyframes': {}}
    with pytest.raises(ValueError):
        add_keyframe(clip, 'opacity', 1, 1.5)
    with pytest.raises(ValueError):
        add_keyframe(clip, 'unknown', 1, 1)


def test_split_preserves_and_offsets_keyframes():
    clip = {'id': 'x', 'timeline_start': 0, 'source_in': 0, 'source_out': 4,
            'keyframes': {'scale': [{'time': 0, 'value': 1}, {'time': 2, 'value': 2}, {'time': 4, 'value': 3}]}}
    left, right = split_clip(clip, 2)
    assert [f['time'] for f in left['keyframes']['scale']] == [0, 2]
    assert [f['time'] for f in right['keyframes']['scale']] == [0, 2]
    assert right['keyframes']['scale'][0]['value'] == 2
