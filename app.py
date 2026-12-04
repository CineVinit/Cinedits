"""CineEditor - lightweight Windows-oriented video editor MVP."""
from __future__ import annotations
import json, os, subprocess, sys, tempfile, threading, time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser
try:
    from PIL import Image, ImageTk, ImageDraw, ImageFont
except ImportError:
    Image = ImageTk = ImageDraw = ImageFont = None
from core.media import probe, make_thumbnail, VIDEO_EXTS, AUDIO_EXTS, IMAGE_EXTS, find_tool
from core.project import new_project, save_project, load_project, clip_end, split_clip, TRACKS, KEYFRAME_PROPERTIES, add_keyframe
from core.render import export_project

BG, PANEL, PANEL2, FG, MUTED, ACCENT, VIDEO, AUDIO = '#0b0d14', '#151925', '#202638', '#f4f5ff', '#929bb2', '#28c7ff', '#5145a8', '#087f8c'

class CineEditor:
    def __init__(self, root):
        self.root = root; self.root.title('CineEditor Studio v0.3'); self.root.geometry('1500x920'); self.root.minsize(1120, 720); self.root.configure(bg=BG)
        try: self.root.iconbitmap(str(Path(__file__).parent / 'assets' / 'cineeditor.ico'))
        except Exception: pass
        self.project = new_project(); self.project_path = None; self.selected = None; self.playhead = 0.0; self.zoom = 80.0; self.drag = None; self.preview_photo = None; self.cancel_event = threading.Event()
        self._style(); self._build(); self._refresh_all(); self._check_tools()

    def _style(self):
        s = ttk.Style(); s.theme_use('clam')
        s.configure('.', background=PANEL, foreground=FG, fieldbackground=PANEL2, bordercolor='#30394d', font=('Segoe UI', 9))
        s.configure('TButton', background='#252b3d', foreground=FG, padding=(10, 7), borderwidth=0, focusthickness=0)
        s.map('TButton', background=[('active','#37415d'), ('pressed','#27324a')], foreground=[('disabled','#657087')])
        s.configure('Accent.TButton', background='#6652df', foreground='#ffffff', padding=(13, 8), font=('Segoe UI', 9, 'bold'))
        s.map('Accent.TButton', background=[('active','#806cff'), ('pressed','#5140bf')])
        s.configure('TLabel', background=PANEL, foreground=FG)
        s.configure('TEntry', fieldbackground='#202638', foreground=FG, insertcolor=FG, padding=6)
        s.configure('TCombobox', fieldbackground='#202638', foreground=FG, padding=5, arrowcolor=FG)
        s.map('TCombobox', fieldbackground=[('readonly','#202638')], foreground=[('readonly',FG)])
        s.configure('Treeview', background='#111722', fieldbackground='#111722', foreground=FG, rowheight=31, borderwidth=0)
        s.configure('Treeview.Heading', background='#252d40', foreground='#cbd4e8', padding=7, relief='flat')
        s.map('Treeview', background=[('selected','#394b78')], foreground=[('selected','#ffffff')])

    def _build(self):
        # Header and project actions
        top = tk.Frame(self.root, bg='#0d111b', height=62); top.pack(fill='x'); top.pack_propagate(False)
        logo_path = Path(__file__).parent / 'assets' / 'cineeditor-logo.png'
        if ImageTk and logo_path.exists():
            try:
                logo = Image.open(logo_path).resize((40, 40), Image.Resampling.LANCZOS)
                self.logo_photo = ImageTk.PhotoImage(logo)
                tk.Label(top, image=self.logo_photo, bg='#0d111b').pack(side='left', padx=(14, 8), pady=9)
            except Exception: pass
        brand = tk.Frame(top, bg='#0d111b'); brand.pack(side='left', padx=(0, 22))
        tk.Label(brand, text='Cine', bg='#0d111b', fg='#f6f7ff', font=('Segoe UI', 18, 'bold')).pack(side='left')
        tk.Label(brand, text='Editor', bg='#0d111b', fg='#a78bfa', font=('Segoe UI', 18, 'bold')).pack(side='left')
        tk.Label(brand, text='STUDIO', bg='#0d111b', fg='#71809b', font=('Segoe UI', 7, 'bold')).pack(side='left', padx=(7,0), pady=(12,0))
        ttk.Button(top, text='＋ New', command=self.new_project).pack(side='left', padx=3, pady=12)
        ttk.Button(top, text='Open', command=self.open_project).pack(side='left', padx=3, pady=12)
        ttk.Button(top, text='Save', command=self.save).pack(side='left', padx=3, pady=12)
        self.project_label = tk.Label(top, text='Untitled Project', bg='#0d111b', fg='#cbd5e1', font=('Segoe UI', 10, 'bold'))
        self.project_label.pack(side='left', expand=True)
        ttk.Button(top, text='＋ Import', command=self.import_media).pack(side='right', padx=6, pady=12)
        ttk.Button(top, text='⇧ Export', style='Accent.TButton', command=self.export).pack(side='right', padx=(4,14), pady=12)

        # CapCut-inspired editing workspace ribbon
        ribbon = tk.Frame(self.root, bg='#171d2b', height=58); ribbon.pack(fill='x'); ribbon.pack_propagate(False)
        tools = [
            ('▣  Media', self.import_media), ('♫  Audio', self.import_media),
            ('T  Text', self.add_text_overlay), ('✦  Effects', lambda:self.show_tool_info('Effects')),
            ('◇  Transitions', lambda:self.show_tool_info('Transitions')),
            ('◐  Filters', self.focus_filter_control), ('CC  Captions', lambda:self.show_tool_info('Captions')),
        ]
        for i, (label, fn) in enumerate(tools):
            btn = ttk.Button(ribbon, text=label, command=fn)
            btn.pack(side='left', padx=(9 if i == 0 else 3, 3), pady=10)
        tk.Label(ribbon, text='EDIT WORKSPACE', bg='#171d2b', fg='#75829a', font=('Segoe UI', 8, 'bold')).pack(side='right', padx=18)

        main = tk.PanedWindow(self.root, orient='horizontal', bg=BG, sashwidth=5, sashrelief='flat', bd=0)
        main.pack(fill='both', expand=True, padx=8, pady=8)
        left = tk.Frame(main, bg=PANEL, width=275); main.add(left, minsize=220, width=275)
        tk.Label(left, text='PROJECT MEDIA', bg=PANEL, fg='#aab5ca', font=('Segoe UI', 9, 'bold')).pack(anchor='w', padx=13, pady=(13,8))
        import_row = tk.Frame(left, bg=PANEL); import_row.pack(fill='x', padx=10, pady=(0,8))
        ttk.Button(import_row, text='＋ Import media', style='Accent.TButton', command=self.import_media).pack(fill='x')
        self.media_tree = ttk.Treeview(left, columns=('duration','type'), show='tree headings', selectmode='browse')
        self.media_tree.heading('#0', text='Name'); self.media_tree.heading('duration', text='Length'); self.media_tree.heading('type', text='Kind')
        self.media_tree.column('#0', width=145, minwidth=100); self.media_tree.column('duration', width=62, anchor='center'); self.media_tree.column('type', width=55, anchor='center')
        self.media_tree.pack(fill='both', expand=True, padx=9, pady=(0,9)); self.media_tree.bind('<Double-1>', self.add_selected_media)
        tk.Label(left, text='Tip: double-click media to add it to the timeline', bg=PANEL, fg=MUTED, font=('Segoe UI', 8), wraplength=240).pack(anchor='w', padx=12, pady=(0,10))

        center = tk.Frame(main, bg=BG); main.add(center, minsize=480)
        player_header = tk.Frame(center, bg='#121824', height=34); player_header.pack(fill='x', padx=2, pady=(2,0)); player_header.pack_propagate(False)
        tk.Label(player_header, text='PREVIEW PLAYER', bg='#121824', fg='#aab5ca', font=('Segoe UI', 8, 'bold')).pack(side='left', padx=12, pady=8)
        tk.Label(player_header, text='16:9  •  720p workspace', bg='#121824', fg='#75829a', font=('Segoe UI', 8)).pack(side='right', padx=12)
        preview_panel = tk.Frame(center, bg='#080b12', height=320, highlightbackground='#252d40', highlightthickness=1)
        preview_panel.pack(fill='both', expand=True, padx=2, pady=2); preview_panel.pack_propagate(False)
        self.preview = tk.Label(preview_panel, text='Import media to begin your edit', bg='#080b12', fg='#7f8ba3', font=('Segoe UI', 13))
        self.preview.pack(fill='both', expand=True)
        controls = tk.Frame(center, bg='#151b28', height=42); controls.pack(fill='x', padx=2); controls.pack_propagate(False)
        ttk.Button(controls, text='▶ Preview clip', command=self.play_preview).pack(side='left', padx=7, pady=5)
        ttk.Button(controls, text='↤ Go to start', command=lambda:self.set_playhead(0)).pack(side='left', padx=3, pady=5)
        self.time_label = tk.Label(controls, text='00:00.000', bg='#151b28', fg='#cbd5e1', font=('Consolas', 9, 'bold'))
        self.time_label.pack(side='right', padx=12)

        timeline_head = tk.Frame(center, bg='#171d2b', height=44); timeline_head.pack(fill='x', padx=2, pady=(7,0)); timeline_head.pack_propagate(False)
        tk.Label(timeline_head, text='TIMELINE', bg='#171d2b', fg='#cbd5e1', font=('Segoe UI', 9, 'bold')).pack(side='left', padx=12)
        for label, fn in [('＋ Add', self.add_selected_media), ('✂ Split', self.split_selected), ('Delete', self.delete_selected), ('−', lambda:self.change_zoom(0.8)), ('＋', lambda:self.change_zoom(1.25))]:
            ttk.Button(timeline_head, text=label, command=fn).pack(side='left', padx=3, pady=5)
        self.timeline = tk.Canvas(center, bg='#0f141e', height=315, highlightthickness=0)
        self.timeline.pack(fill='both', expand=False, padx=2, pady=(0,2))
        self.timeline.bind('<Button-1>', self.timeline_click); self.timeline.bind('<B1-Motion>', self.timeline_drag); self.timeline.bind('<ButtonRelease-1>', self.timeline_release)
        self.timeline.bind('<MouseWheel>', self.timeline_wheel)

        right = tk.Frame(main, bg=PANEL, width=285); main.add(right, minsize=230, width=285)
        inspector_head = tk.Frame(right, bg=PANEL, height=42); inspector_head.pack(fill='x'); inspector_head.pack_propagate(False)
        tk.Label(inspector_head, text='INSPECTOR', bg=PANEL, fg='#aab5ca', font=('Segoe UI', 9, 'bold')).pack(side='left', padx=13, pady=12)
        tk.Label(inspector_head, text='CLIP', bg='#29234a', fg='#c4b5fd', font=('Segoe UI', 8, 'bold'), padx=8, pady=3).pack(side='right', padx=12)
        self.inspector = tk.Frame(right, bg=PANEL); self.inspector.pack(fill='both', expand=True, padx=12, pady=(0,10))
        self.status = tk.Label(self.root, text='● Ready  |  CineEditor Studio v0.3', anchor='w', bg='#0d111b', fg='#91a0ba', padx=12, pady=6, font=('Segoe UI', 8))
        self.status.pack(fill='x', side='bottom')

    def focus_filter_control(self):
        if not self._find_selected():
            self.status.config(text='Select a video clip to apply a filter preset.')
            return
        self._show_inspector()
        self.status.config(text='Choose a filter preset in the Inspector and apply it to the selected clip.')

    def show_tool_info(self, tool_name):
        messagebox.showinfo(tool_name, f'{tool_name} tools are planned for the next CineEditor development stage. This build does not pretend these controls are functional yet.')

    def add_text_overlay(self):
        if Image is None:
            messagebox.showerror('Text overlay unavailable', 'Pillow is required. The portable build normally includes it; reinstall the latest build if it is missing.')
            return
        dialog = tk.Toplevel(self.root); dialog.title('Create text overlay'); dialog.configure(bg=PANEL); dialog.geometry('420x300'); dialog.transient(self.root); dialog.grab_set()
        tk.Label(dialog,text='TITLE TEXT',bg=PANEL,fg=FG,font=('Segoe UI',10,'bold')).pack(anchor='w',padx=16,pady=(16,5))
        text_var=tk.StringVar(value='YOUR TITLE'); ttk.Entry(dialog,textvariable=text_var).pack(fill='x',padx=16)
        tk.Label(dialog,text='Duration (seconds)',bg=PANEL,fg=MUTED).pack(anchor='w',padx=16,pady=(12,3))
        duration_var=tk.StringVar(value='5'); ttk.Entry(dialog,textvariable=duration_var).pack(fill='x',padx=16)
        color_var=tk.StringVar(value='#ffffff')
        def choose_color():
            chosen=colorchooser.askcolor(color=color_var.get(),title='Choose title color')
            if chosen and chosen[1]: color_var.set(chosen[1])
        row=tk.Frame(dialog,bg=PANEL); row.pack(fill='x',padx=16,pady=12)
        ttk.Button(row,text='Choose text color',command=choose_color).pack(side='left')
        tk.Label(row,textvariable=color_var,bg=PANEL,fg=FG).pack(side='left',padx=10)
        def create():
            title=text_var.get().strip()
            try: duration=float(duration_var.get())
            except ValueError: messagebox.showerror('Invalid duration','Enter a number of seconds.',parent=dialog); return
            if not title or not 0.2 <= duration <= 600:
                messagebox.showerror('Invalid title','Enter title text and a duration from 0.2 to 600 seconds.',parent=dialog); return
            target=filedialog.asksaveasfilename(parent=dialog,title='Save title overlay',defaultextension='.png',filetypes=[('PNG image','*.png')],initialfile='CineEditor-Title.png')
            if not target:return
            try:
                canvas=Image.new('RGBA',(1280,720),(0,0,0,0)); draw=ImageDraw.Draw(canvas)
                font_path='C:/Windows/Fonts/arialbd.ttf' if os.name=='nt' else '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
                try: font=ImageFont.truetype(font_path,72)
                except Exception: font=ImageFont.load_default()
                box=draw.textbbox((0,0),title,font=font,stroke_width=2); tw,th=box[2]-box[0],box[3]-box[1]
                x=(1280-tw)//2; y=(720-th)//2
                draw.text((x+3,y+4),title,font=font,fill=(0,0,0,170),stroke_width=4,stroke_fill=(0,0,0,150))
                rgb=tuple(int(color_var.get().lstrip('#')[i:i+2],16) for i in (0,2,4))
                draw.text((x,y),title,font=font,fill=rgb+(255,),stroke_width=2,stroke_fill=(15,18,30,230))
                canvas.save(target)
                media={'path':str(Path(target).resolve()),'name':Path(target).name,'duration':duration,'width':1280,'height':720,'fps':'0/1','has_video':False,'has_audio':False,'is_image':True}
                self.project['media'].append(media)
                start=max(self.playhead,max((clip_end(c) for c in self.project['tracks']['V2']),default=0.0))
                clip={'id':f'{time.time_ns()}','path':media['path'],'name':media['name'],'timeline_start':start,'source_in':0.0,'source_out':duration,'volume':1.0,'has_audio':False,'is_image':True}
                self.project['tracks']['V2'].append(clip); self.selected=('V2',clip['id']); self.set_playhead(start); self._refresh_all()
                self.status.config(text='Title overlay created on V2. Move it or adjust its duration on the timeline.')
                dialog.destroy()
            except Exception as e: messagebox.showerror('Title creation failed',str(e),parent=dialog)
        ttk.Button(dialog,text='Create title overlay on timeline',command=create).pack(fill='x',padx=16,pady=12)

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
        clip={'id':f'{time.time_ns()}','path':m['path'],'name':m['name'],'timeline_start':pos,'source_in':0.0,'source_out':float(m['duration']),'volume':1.0,'has_audio':bool(m.get('has_audio',False)),'is_image':bool(m.get('is_image',False))}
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
        rows={'V3':43,'V2':89,'V1':135,'A1':181,'A2':227,'A3':273}
        return min(rows,key=lambda t:abs(rows[t]-y)) if 20<=y<=300 else None
    def _draw_timeline(self):
        cv=self.timeline; cv.delete('all'); w=max(cv.winfo_width(),500); h=315
        cv.create_rectangle(0,0,w,h,fill='#0f141e',outline='')
        rows=[('V3',43),('V2',89),('V1',135),('A1',181),('A2',227),('A3',273)]
        for t,y in rows:
            tint='#19243a' if t.startswith('V') else '#14252a'
            cv.create_rectangle(0,y-17,94,y+19,fill='#151d2a',outline='')
            cv.create_text(13,y,text=t,fill='#b9c5dc' if t.startswith('V') else '#8edbd4',anchor='w',font=('Segoe UI',9,'bold'))
            cv.create_line(96,y+21,w,y+21,fill='#293244')
        max_time=max([self.playhead+5]+[clip_end(c) for tr in TRACKS for c in self.project['tracks'][tr]])
        for sec in range(0,int(max_time)+11):
            x=105+sec*self.zoom
            if x>w:break
            cv.create_line(x,0,x,h,fill='#242b35'); cv.create_text(x+3,10,text=f'{sec//60:02d}:{sec%60:02d}',fill='#788596',anchor='w',font=('Segoe UI',8))
        for track,y in [('V3',27),('V2',73),('V1',119),('A1',165),('A2',211),('A3',257)]:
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
        if self.selected[0].startswith('V'):
            tk.Label(self.inspector,text='COLOR & LOOK PRESET',bg=PANEL,fg='#a78bfa',font=('Segoe UI',9,'bold')).pack(anchor='w',pady=(5,3))
            filter_var=tk.StringVar(value=c.get('filter_preset','None'))
            filter_combo=ttk.Combobox(self.inspector,textvariable=filter_var,values=['None','Cinematic','Monochrome','Vintage','Vivid','Cool','Warm','Soft Blur','Sharpen','Sepia'],state='readonly')
            filter_combo.pack(fill='x',pady=(0,4))
            def apply_filter():
                c['filter_preset']=filter_var.get(); self.status.config(text=f"{filter_var.get()} look applied to {c['name']} for export.")
            ttk.Button(self.inspector,text='Apply look to clip',command=apply_filter).pack(fill='x',pady=(0,8))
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
