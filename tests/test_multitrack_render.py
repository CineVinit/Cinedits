from core.project import new_project
from core.render import build_command, _keyframe_expr


def test_v2_overlay_is_included_in_export_graph(monkeypatch):
    monkeypatch.setattr('core.render.shutil.which', lambda name: '/usr/bin/ffmpeg')
    p = new_project()
    p['tracks']['V1'].append({'id':'base','path':'base.mp4','timeline_start':0,'source_in':0,'source_out':3,'has_audio':False})
    p['tracks']['V2'].append({'id':'overlay','path':'overlay.mp4','timeline_start':1,'source_in':0,'source_out':1,'has_audio':False,
                              'keyframes':{'scale':[{'time':0,'value':0.5},{'time':1,'value':1.0}], 'opacity':[{'time':0,'value':0.5},{'time':1,'value':1.0}]}})
    cmd = build_command(p, 'out.mp4')
    graph = cmd[cmd.index('-filter_complex') + 1]
    assert 'overlay=' in graph
    assert 'geq=r=' in graph
    assert 'scale=w=' in graph
    assert cmd[cmd.index('-map') + 1] == '[vcomp1]'


def test_keyframe_expression_contains_multiple_segments():
    expr = _keyframe_expr([{'time':0,'value':1},{'time':1,'value':2},{'time':2,'value':4}], 1, 5, 'scale')
    assert expr.count('if(lt(') == 3
    assert '(t-5.000000)' in expr
