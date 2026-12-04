"""CineEditor - lightweight Windows-oriented video editor MVP."""
from __future__ import annotations
import json, os, subprocess, sys, tempfile, threading, time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
try:
    from PIL import Image, ImageTk
except ImportError:
    Image = ImageTk = None
from core.media import probe, make_thumbnail, VIDEO_EXTS, AUDIO_EXTS, IMAGE_EXTS, find_tool
from core.project import new_project, save_project, load_project, clip_end, split_clip, TRACKS, KEYFRAME_PROPERTIES, add_keyframe
from core.render import export_project

BG, PANEL, PANEL2, FG, MUTED, ACCENT, VIDEO, AUDIO = '#111318', '#191d24', '#222833', '#edf1f7', '#9aa5b5', '#55b7ff', '#365f87', '#426d55'

class CineEditor:
    def __init__(self, root):
        self.root = root; self.root.title('CineEditor'); self.root.geometry('1280x780'); self.root.minsize(900, 600); self.root.configure(bg=BG)
        self.project = new_project(); self.project_path = None; self.selected = None; self.playhead = 0.0; self.zoom = 80.0; self.drag = None; self.preview_photo = None; self.cancel_event = threading.Event()
        self._style(); self._build(); self._refresh_all(); self._check_tools()

    def _style(self):
        s = ttk.Style(); s.theme_use('clam'); s.configure('.', background=PANEL, foreground=FG, fieldbackground=PANEL2, bordercolor='#343c49')
        s.configure('TButton', background=PANEL2, foreground=FG, padding=7); s.map('TButton', background=[('active','#303b4a')])
        s.configure('TLabel', background=PANEL, foreground=FG); s.configure('TEntry', fieldbackground=PANEL2, foreground=FG)
        s.configure('TCombobox', fieldbackground=PANEL2, foreground=FG); s.configure('Treeview', background=PANEL2, fieldbackground=PANEL2, foreground=FG, rowheight=25)
        s.configure('Treeview.Heading', background='#2a313d', foreground=FG)

    def _build(self):
        top = tk.Frame(self.root, bg='#171b22', height=48); top.pack(fill='x'); top.pack_propagate(False)
        tk.Label(top, text='CINEEDITOR', bg='#171b22', fg='white', font=('Segoe UI', 15, 'bold')).pack(side='left', padx=16)
        for label, fn in [('New', self.new_project), ('Open', self.open_project), ('Save', self.save), ('Import', self.import_media), ('Export', self.export)]: ttk.Button(top, text=label, command=fn).pack(side='left', padx=4, pady=7)
        self.project_label = tk.Label(top, text='Untitled Project', bg='#171b22', fg=MUTED); self.project_label.pack(side='right', padx=15)
        main = tk.PanedWindow(self.root, orient='horizontal', bg=BG, sashwidth=5, bd=0); main.pack(fill='both', expand=True, padx=7, pady=7)
        left = tk.Frame(main, bg=PANEL, width=260); main.add(left, minsize=190)
        tk.Label(left, text='MEDIA LIBRARY', bg=PANEL, fg=MUTED, font=('Segoe UI', 9, 'bold')).pack(anchor='w', padx=10, pady=(10,5))
        ttk.Button(left, text='+ Import media', command=self.import_media).pack(fill='x', padx=8, pady=4)
        self.media_tree = ttk.Treeview(left, columns=('duration','type'), show='tree headings', selectmode='browse'); self.media_tree.heading('#0', text='File'); self.media_tree.heading('duration', text='Duration'); self.media_tree.heading('type', text='Type'); self.media_tree.column('#0', width=130); self.media_tree.column('duration', width=55); self.media_tree.column('type', width=48); self.media_tree.pack(fill='both', expand=True, padx=7, pady=7)
        self.media_tree.bind('<Double-1>', self.add_selected_media)
        center = tk.Frame(main, bg=BG); main.add(center, minsize=400)
        preview_panel = tk.Frame(center, bg='#080a0d', height=300); preview_panel.pack(fill='both', expand=True, padx=2, pady=2); preview_panel.pack_propagate(False)
        self.preview = tk.Label(preview_panel, text='Import a video and add it to the timeline', bg='#080a0d', fg=MUTED, font=('Segoe UI', 12)); self.preview.pack(fill='both', expand=True)
        controls = tk.Frame(center, bg=PANEL); controls.pack(fill='x')
        ttk.Button(controls, text='▶ Preview clip', command=self.play_preview).pack(side='left', padx=5, pady=5)
        ttk.Button(controls, text='Set playhead to 0', command=lambda:self.set_playhead(0)).pack(side='left', padx=5)
        self.time_label = tk.Label(controls, text='00:00.000', bg=PANEL, fg=FG); self.time_label.pack(side='right', padx=10)
        timeline_head = tk.Frame(center, bg=PANEL); timeline_head.pack(fill='x', pady=(6,0))
        tk.Label(timeline_head, text='TIMELINE', bg=PANEL, fg=MUTED, font=('Segoe UI', 9, 'bold')).pack(side='left', padx=8)
        for label, fn in [('Add to timeline', self.add_selected_media), ('Split', self.split_selected), ('Delete', self.delete_selected), ('−', lambda:self.change_zoom(0.8)), ('+', lambda:self.change_zoom(1.25))]: ttk.Button(timeline_head, text=label, command=fn).pack(side='left', padx=3, pady=4)
        self.timeline = tk.Canvas(center, bg='#10141a', height=235, highlightthickness=0); self.timeline.pack(fill='both', expand=False, padx=2, pady=2)
        self.timeline.bind('<Button-1>', self.timeline_click); self.timeline.bind('<B1-Motion>', self.timeline_drag); self.timeline.bind('<ButtonRelease-1>', self.timeline_release)
        self.timeline.bind('<MouseWheel>', self.timeline_wheel)
        right = tk.Frame(main, bg=PANEL, width=225); main.add(right, minsize=185)
        tk.Label(right, text='INSPECTOR', bg=PANEL, fg=MUTED, font=('Segoe UI', 9, 'bold')).pack(anchor='w', padx=10, pady=(10,8))
        self.inspector = tk.Frame(right, bg=PANEL); self.inspector.pack(fill='both', expand=True, padx=10)
        self.status = tk.Label(self.root, text='Ready', anchor='w', bg='#171b22', fg=MUTED, padx=10); self.status.pack(fill='x', side='bottom')

    def _check_tools(self):
        missing = [x for x in ('ffmpeg','ffprobe') if not find_tool(x)]
        if missing: self.status.config(text='Missing tools: '+', '.join(missing)+' — install FFmpeg and add its bin folder to PATH.')
        else: self.status.config(text='FFmpeg ready • Lightweight mode • '+sys.platform)

    def _refresh_all(self): self._refresh_media(); self._draw_timeline(); self._show_inspector(); self.project_label.config(text=self.project.get('name','Untitled Project'))
    def _refresh_media(self):
        self.media_tree.delete(*self.media_tree.get_children())
        for i,m in enumerate(self.project['media']): self.media_tree.insert('', 'end', iid=str(i), text=m['name'], values=(self.fmt(m['duration']), 'Video' if m['has_video'] else 'Audio' if m['has_audio'] else 'Image'))
    @staticmethod
    def fmt(sec):
        sec=max(0,float(sec)); return f'{int(sec//60):02d}:{sec%60:06.3f}'
    def import_media(self):
        paths=filedialog.askopenfilenames(title='Import media', filetypes=[('Supported media','*.mp4 *.mov *.avi *.mkv *.m4v *.webm *.mp3 *.wav *.aac *.m4a *.flac *.ogg *.png *.jpg *.jpeg *.bmp *.webp'),('All files','*.*')])
        added=0
        for p in paths:
            if any(m['path']==str(Path(p).resolve()) for m in self.project['media']): continue
            try:
                if Path(p).suffix.lower() in IMAGE_EXTS:
                    info={'path':str(Path(p).resolve()),'name':Path(p).name,'duration':5.0,'width':0,'height':0,'fps':'0/1','has_video':False,'has_audio':False,'is_image':True}
                else: info=probe(p)
                self.project['media'].append(info); added+=1
            except Exception as e: messagebox.showwarning('Import failed', f'{Path(p).name}\n{e}')
        self._refresh_all(); self.status.config(text=f'Imported {added} file(s). Double-click media to add it to the timeline.')
    def selected_media(self):
        sel=self.media_tree.selection()
        if not sel: return None
        try:return self.project['media'][int(sel[0])]
        except (ValueError,IndexError):return None
    def add_selected_media(self, event=None):
        m=self.selected_media()
        if not m: return
        track='V1' if m.get('has_video') or m.get('is_image') else 'A1'
        clips=self.project['tracks'][track]; pos=max(self.playhead, max((clip_end(c) for c in clips), default=0))
        clip={'id':f'{time.time_ns()}','path':m['path'],'name':m['name'],'timeline_start':pos,'source_in':0.0,'source_out':float(m['duration']),'volume':1.0,'has_audio':bool(m.get('has_audio',False))}
        clips.append(clip); self.selected=(track,clip['id']); self.set_playhead(pos); self._refresh_all(); self.status.config(text=f'Added {m["name"]} to {track}.')
    def _find_selected(self):
        if not self.selected:return None
        track,cid=self.selected
        return next((c for c in self.project['tracks'][track] if c['id']==cid),None)
    def split_selected(self):
        c=self._find_selected()
        if not c: self.status.config(text='Select a timeline clip first.'); return
        try:
            left,right=split_clip(c,self.playhead); track=self.selected[0]; clips=self.project['tracks'][track]; i=clips.index(c); clips[i:i+1]=[left,right]; self.selected=(track,right['id']); self._refresh_all(); self.status.config(text='Clip split at playhead.')
        except Exception as e: messagebox.showinfo('Cannot split',str(e))
    def delete_selected(self):
        c=self._find_selected()
        if not c:return
        self.project['tracks'][self.selected[0]].remove(c); self.selected=None; self._refresh_all(); self.status.config(text='Clip removed from timeline. Source file unchanged.')
    def set_playhead(self, t): self.playhead=max(0,float(t)); self.time_label.config(text=self.fmt(self.playhead)); self._draw_timeline()
    def change_zoom(self,factor): self.zoom=max(20,min(240,self.zoom*factor)); self._draw_timeline()
    def timeline_wheel(self,event): self.change_zoom(1.1 if event.delta>0 else 0.9)
    def timeline_click(self,event):
        x,y=event.x,event.y; track=self.track_at(y)
        if track:
            for c in self.project['tracks'][track]:
                x1=105+float(c['timeline_start'])*self.zoom; x2=x1+(float(c['source_out'])-float(c['source_in']))*self.zoom
                if x1<=x<=x2: self.selected=(track,c['id']); self.drag=(track,c['id'],x,float(c['timeline_start'])); self._show_inspector(); self._draw_timeline(); return
        self.drag=('playhead',None,x,self.playhead); self.set_playhead(max(0,(x-105)/self.zoom))
    def timeline_drag(self,event):
        if not self.drag:return
        if self.drag[0]=='playhead': self.set_playhead(max(0,(event.x-105)/self.zoom)); return
        track,cid,start_x,start_time=self.drag; c=self._find_selected()
        if c: c['timeline_start']=max(0,start_time+(event.x-start_x)/self.zoom); self._draw_timeline()
    def timeline_release(self,event):
        if self.drag and self.drag[0] != 'playhead':
            old_track=self.drag[0]; new_track=self.track_at(event.y); c=self._find_selected()
            if c and new_track and new_track != old_track:
                self.project['tracks'][old_track].remove(c); self.project['tracks'][new_track].append(c); self.selected=(new_track,c['id'])
                self.status.config(text=f'Moved clip to {new_track}.')
        self.drag=None; self._refresh_all()
    @staticmethod
    def track_at(y):
        rows={'V1':35,'V2':80,'A1':125,'A2':170}
        return min(rows,key=lambda t:abs(rows[t]-y)) if 10<=y<=205 else None
    def _draw_timeline(self):
        cv=self.timeline; cv.delete('all'); w=max(cv.winfo_width(),500); h=235
        cv.create_rectangle(0,0,w,h,fill='#10141a',outline='')
        for t,y in [('V1',35),('V2',80),('A1',125),('A2',170)]:
            cv.create_text(8,y+13,text=t,fill='#aab4c2',anchor='w',font=('Segoe UI',9,'bold')); cv.create_line(55,y+32,w,y+32,fill='#303844')
        max_time=max([self.playhead+5]+[clip_end(c) for tr in TRACKS for c in self.project['tracks'][tr]])
        for sec in range(0,int(max_time)+11):
            x=105+sec*self.zoom
            if x>w:break
            cv.create_line(x,0,x,h,fill='#242b35'); cv.create_text(x+3,10,text=f'{sec//60:02d}:{sec%60:02d}',fill='#788596',anchor='w',font=('Segoe UI',8))
        for track,y in [('V1',18),('V2',63),('A1',108),('A2',153)]:
            for c in self.project['tracks'][track]:
                x1=105+float(c['timeline_start'])*self.zoom; x2=x1+(float(c['source_out'])-float(c['source_in']))*self.zoom
                color=VIDEO if track.startswith('V') else AUDIO
                if self.selected==(track,c['id']): color='#4a91ca' if track.startswith('V') else '#57946b'
                cv.create_rectangle(x1,y,x2,y+29,fill=color,outline='#9acfff' if self.selected==(track,c['id']) else color,width=2 if self.selected==(track,c['id']) else 1)
                cv.create_text(x1+5,y+14,text=c['name'],fill='white',anchor='w',font=('Segoe UI',8))
                for prop, frames in c.get('keyframes', {}).items():
                    for frame in frames:
                        kx=x1+float(frame['time'])*self.zoom
                        if x1 <= kx <= x2:
                            ky=y+24
                            cv.create_polygon(kx,ky-4,kx+4,ky,kx,ky+4,kx-4,ky,fill='#ffe08a',outline='#3b3421')
        px=105+self.playhead*self.zoom; cv.create_line(px,0,px,h,fill='#ffce63',width=2); cv.create_polygon(px-5,0,px+5,0,px,8,fill='#ffce63')
    def _show_inspector(self):
        for w in self.inspector.winfo_children(): w.destroy()
        c=self._find_selected()
        if not c:
            tk.Label(self.inspector,text='Select a clip to inspect its properties.',bg=PANEL,fg=MUTED,wraplength=190,justify='left').pack(anchor='w'); return
        tk.Label(self.inspector,text=c['name'],bg=PANEL,fg=FG,wraplength=190,justify='left').pack(anchor='w',pady=(0,8))
        vars={}
        for key,label in [('timeline_start','Timeline position (s)'),('source_in','Source in (s)'),('source_out','Source out (s)'),('volume','Volume (0–4)')]:
            tk.Label(self.inspector,text=label,bg=PANEL,fg=MUTED).pack(anchor='w'); v=tk.StringVar(value=str(c.get(key,0))); vars[key]=v; ttk.Entry(self.inspector,textvariable=v).pack(fill='x',pady=(2,5))
        def apply():
            try:
                vals={k:float(v.get()) for k,v in vars.items()}
                if vals['timeline_start']<0 or vals['source_in']<0 or vals['source_out']<=vals['source_in'] or not 0<=vals['volume']<=4: raise ValueError('Check the values. Source out must be greater than source in; volume must be 0–4.')
                c.update(vals); self._refresh_all(); self.status.config(text='Clip properties updated.')
            except Exception as e: messagebox.showerror('Invalid properties',str(e))
        ttk.Button(self.inspector,text='Apply clip properties',command=apply).pack(fill='x',pady=(2,8))
        tk.Label(self.inspector,text='KEYFRAME ANIMATION',bg=PANEL,fg=ACCENT,font=('Segoe UI',9,'bold')).pack(anchor='w',pady=(4,4))
        video_clip=self.selected[0].startswith('V')
        properties=list(KEYFRAME_PROPERTIES) if video_clip else ['volume']
        prop_var=tk.StringVar(value='scale' if video_clip else 'volume')
        prop_combo=ttk.Combobox(self.inspector,textvariable=prop_var,values=properties,state='readonly')
        prop_combo.pack(fill='x',pady=2)
        local_time=max(0.0,self.playhead-float(c['timeline_start']))
        time_var=tk.StringVar(value=f'{local_time:.3f}')
        value_defaults={'x':'0','y':'0','scale':'1','opacity':'1','volume':str(c.get('volume',1.0))}
        value_var=tk.StringVar(value=value_defaults[prop_var.get()])
        tk.Label(self.inspector,text='Local time (seconds)',bg=PANEL,fg=MUTED).pack(anchor='w')
        time_entry=ttk.Entry(self.inspector,textvariable=time_var); time_entry.pack(fill='x',pady=(2,4))
        value_label=tk.Label(self.inspector,text='Value',bg=PANEL,fg=MUTED)
        value_label.pack(anchor='w')
        value_entry=ttk.Entry(self.inspector,textvariable=value_var); value_entry.pack(fill='x',pady=(2,4))
        interp_var=tk.StringVar(value='linear')
        tk.Label(self.inspector,text='Interpolation to next keyframe',bg=PANEL,fg=MUTED,wraplength=190).pack(anchor='w')
        interp_combo=ttk.Combobox(self.inspector,textvariable=interp_var,values=['linear','ease-in','ease-out','ease-in-out'],state='readonly')
        interp_combo.pack(fill='x',pady=2)
        def refresh_keyframes():
            frames=c.get('keyframes',{}).get(prop_var.get(),[])
            key_list.delete(0,'end')
            for f in frames: key_list.insert('end',f"{float(f['time']):.3f}s  →  {float(f['value']):.3f}  ({f.get('interpolation','linear')})")
            value_label.config(text={'x':'Horizontal position (frame fraction)','y':'Vertical position (frame fraction)','scale':'Scale multiplier','opacity':'Opacity (0–1)','volume':'Volume multiplier'}.get(prop_var.get(),'Value'))
        def property_changed(_event=None):
            value_var.set(value_defaults[prop_var.get()]); refresh_keyframes()
        def insert_keyframe():
            try:
                add_keyframe(c,prop_var.get(),float(time_var.get()),float(value_var.get()),interp_var.get())
                refresh_keyframes(); self._draw_timeline(); self.status.config(text=f"{prop_var.get()} keyframe added.")
            except Exception as e: messagebox.showerror('Keyframe error',str(e))
        def remove_keyframe():
            selection=key_list.curselection()
            if not selection:return
            frames=c.get('keyframes',{}).get(prop_var.get(),[])
            if selection[0] < len(frames): frames.pop(selection[0])
            refresh_keyframes(); self._draw_timeline(); self.status.config(text='Keyframe removed.')
        def load_selected_keyframe(_event=None):
            selection=key_list.curselection()
            if not selection:return
            frames=c.get('keyframes',{}).get(prop_var.get(),[])
            if selection[0] < len(frames):
                frame=frames[selection[0]]; time_var.set(f"{float(frame['time']):.3f}"); value_var.set(str(frame['value'])); interp_var.set(frame.get('interpolation','linear'))
        ttk.Button(self.inspector,text='Add / update keyframe',command=insert_keyframe).pack(fill='x',pady=3)
        key_list=tk.Listbox(self.inspector,height=5,bg=PANEL2,fg=FG,selectbackground='#365f87',font=('Segoe UI',8),bd=0,highlightthickness=0)
        key_list.pack(fill='x',pady=3)
        key_list.bind('<<ListboxSelect>>',load_selected_keyframe)
        ttk.Button(self.inspector,text='Delete selected keyframe',command=remove_keyframe).pack(fill='x',pady=2)
        prop_combo.bind('<<ComboboxSelected>>',property_changed)
        refresh_keyframes()
    def play_preview(self):
        c=self._find_selected()
        if not c:
            m=self.selected_media()
            if not m:self.status.config(text='Select a media item or timeline clip.');return
            path=m['path']; start=0
        else:path=c['path']; start=float(c['source_in'])
        player=find_tool('ffplay')
        if player:
            try: subprocess.Popen([player,'-loglevel','error','-autoexit','-ss',str(start),'-i',path],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); self.status.config(text='Opened preview in FFplay.')
            except Exception as e:messagebox.showerror('Preview error',str(e))
        else:self._show_thumbnail(path,start)
    def _show_thumbnail(self,path,seconds=0):
        if not ImageTk:self.status.config(text='Install Pillow to show still-frame previews.');return
        temp=os.path.join(tempfile.gettempdir(),'cineeditor_preview.png')
        if make_thumbnail(path,temp,seconds):
            try:
                img=Image.open(temp); img.thumbnail((700,390)); self.preview_photo=ImageTk.PhotoImage(img); self.preview.config(image=self.preview_photo,text='')
            except Exception as e:self.status.config(text=str(e))
    def save(self):
        if not self.project_path:
            p=filedialog.asksaveasfilename(defaultextension='.cineproj',filetypes=[('CineEditor project','*.cineproj')])
            if not p:return
            self.project_path=p
        try:save_project(self.project,self.project_path); self.status.config(text='Project saved: '+self.project_path)
        except Exception as e:messagebox.showerror('Save failed',str(e))
    def open_project(self):
        p=filedialog.askopenfilename(filetypes=[('CineEditor project','*.cineproj'),('JSON','*.json')])
        if not p:return
        try:self.project=load_project(p); self.project_path=p; self.selected=None; self._refresh_all(); self.status.config(text='Project opened. Check for missing media if clips appear offline.')
        except Exception as e:messagebox.showerror('Open failed',str(e))
    def new_project(self):
        if messagebox.askyesno('New project','Start a new project? Save your current work first if needed.'):
            self.project=new_project(); self.project_path=None; self.selected=None; self.playhead=0; self._refresh_all()
    def export(self):
        if not self.project['tracks']['V1']:messagebox.showinfo('Export','Add a video clip to V1 first.');return
        p=filedialog.asksaveasfilename(defaultextension='.mp4',filetypes=[('MP4 video','*.mp4')])
        if not p:return
        win=tk.Toplevel(self.root); win.title('Export CineEditor project'); win.configure(bg=PANEL); win.geometry('360x150'); win.transient(self.root)
        tk.Label(win,text='Export resolution',bg=PANEL,fg=FG).pack(pady=(12,4)); preset=ttk.Combobox(win,values=['480p','720p','1080p','project'],state='readonly');preset.set('720p');preset.pack()
        status=tk.Label(win,text='Ready to export',bg=PANEL,fg=MUTED);status.pack(pady=8)
        def start():
            btn.config(state='disabled'); self.cancel_event.clear(); status.config(text='Exporting… this may take a while.')
            def worker():
                try: export_project(self.project,p,preset.get(),cancel_event=self.cancel_event); result=('ok','Export complete and file verified: '+p)
                except Exception as e:result=('err',str(e))
                self.root.after(0,lambda:finish(*result))
            threading.Thread(target=worker,daemon=True).start()
        def finish(kind,msg):
            status.config(text=msg[:120]); btn.config(state='normal'); self.status.config(text=msg)
            if kind=='ok':messagebox.showinfo('Export complete',msg)
            else:messagebox.showerror('Export failed',msg)
        btn=ttk.Button(win,text='Start export',command=start);btn.pack(pady=3)
        ttk.Button(win,text='Close',command=win.destroy).pack()

if __name__=='__main__':
    root=tk.Tk(); app=CineEditor(root); root.mainloop()
