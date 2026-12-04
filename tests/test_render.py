from core.render import build_command

def test_build_export_command():
    p={'settings':{'width':1280,'height':720,'fps':30},'tracks':{'V1':[{'path':'clip.mp4','timeline_start':0,'source_in':0,'source_out':3}], 'A1':[], 'A2':[]}}
    cmd=build_command(p,'out.mp4')
    assert '-filter_complex' in cmd and '[vbase]' in cmd[cmd.index('-filter_complex') + 1] and 'libx264' in cmd
