import tempfile
from pathlib import Path
from core.project import new_project, save_project, load_project, split_clip, clip_end

def test_project_round_trip():
    p=new_project('Test'); f=Path(tempfile.gettempdir())/'cineeditor_test.cineproj'
    save_project(p,str(f)); q=load_project(str(f)); assert q['name']=='Test'; assert 'V1' in q['tracks']; f.unlink()

def test_split_clip():
    c={'id':'a','timeline_start':2.0,'source_in':1.0,'source_out':9.0}
    left,right=split_clip(c,5.0)
    assert left['source_out']==4.0 and right['source_in']==4.0
    assert right['timeline_start']==5.0 and clip_end(left)==5.0
