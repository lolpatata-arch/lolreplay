"""Visual Director workspace, with automatic committed edits and original-clip preview."""
import copy
from pathlib import Path
import sys
import tempfile
from PySide6.QtCore import QProcess,Qt,QUrl,QSize,Signal,QTimer
from PySide6.QtGui import QColor,QDesktopServices,QPainter,QIcon,QShortcut,QKeySequence
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QGridLayout,QLabel,QPushButton,
    QListWidget,QListWidgetItem,QDoubleSpinBox,QLineEdit,QComboBox,QFileDialog,QMessageBox,QProgressBar,
    QScrollArea,QWidget,QSlider,QSplitter,QTabWidget,QAbstractItemView,QSizePolicy,QStyle)
import lolreplay_director as model
from lolreplay_export import probe
from lolreplay_i18n import t
try:
    from PySide6.QtMultimedia import QMediaPlayer,QAudioOutput
    from PySide6.QtMultimediaWidgets import QVideoWidget
except (ImportError,OSError):
    QMediaPlayer=QAudioOutput=QVideoWidget=None

def button(text,fn):
    b=QPushButton(t(text)); b.clicked.connect(fn); return b

def label(text):
    w=QLabel(t(text)); w.setWordWrap(True); w.setTextFormat(Qt.TextFormat.PlainText); return w

def clock(seconds):
    seconds=max(0,seconds)
    return f'{int(seconds)//60}:{seconds%60:04.1f}'

class SequenceBar(QWidget):
    selectedClip=Signal(int)
    def __init__(self,parent=None):
        super().__init__(parent); self.data=[]; self.selected=-1; self.setMinimumHeight(64)
        self.setAccessibleName(t('Project sequence')); self.setToolTip(t('Click a segment to edit it'))
    def segments(self):
        total=sum(c['end']-c['start'] for c in self.data)
        if total<=0: return
        width=max(1,self.width()-4); offset=2.
        for i,c in enumerate(self.data):
            span=(c['end']-c['start'])/total*width
            yield i,c,offset,span
            offset+=span
    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:
            for i,c,x,w in self.segments():
                if x<=event.position().x()<x+w: self.selectedClip.emit(i); return
        super().mousePressEvent(event)
    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.data:
            p.setPen(self.palette().text().color()); p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,t('Add clips to build your video')); p.end(); return
        for i,c,x,w in self.segments():
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor('#b72445' if i==self.selected else '#4d5366'))
            p.drawRoundedRect(int(x),4,max(1,int(w)-2),36,5,5)
            if w>35:
                p.setPen(QColor('#ffffff')); text=f'{i+1}  '+Path(c['path']).stem
                p.drawText(int(x)+6,27,p.fontMetrics().elidedText(text,Qt.TextElideMode.ElideRight,max(1,int(w)-14)))
        p.setPen(self.palette().text().color()); p.drawText(3,57,clock(sum(c['end']-c['start'] for c in self.data)))
        p.end()

class Director(QDialog):
    def __init__(self,window):
        super().__init__(window); self.window=window; self.history=model.History()
        self.saved=copy.deepcopy(self.history.value); self.project_path=None; self.loaded=-1; self.updating=False; self.media_info={}; self.preview_path=None
        self.proc=QProcess(self); self.proc.finished.connect(self.finished); self.proc.errorOccurred.connect(self.failed)
        self.proc.readyReadStandardOutput.connect(self.read_output); self.proc.readyReadStandardError.connect(self.read_error)
        self.work=None; self.cancelling=False; self.publishing=False; self.buffer=''; self.errors=''; self.saved_output=''; self.recovery=''
        self.setWindowTitle('lolreplay — DIRECTOR'); self.resize(1000,720)
        root=QVBoxLayout(self); self.tools=QWidget(); tools=QVBoxLayout(self.tools); tools.setContentsMargins(0,0,0,0); root.addWidget(self.tools,1)
        row=QHBoxLayout()
        for name,fn in [('New project',self.new),('Open project',self.open),('Save project',self.save)]: row.addWidget(button(name,fn))
        row.addStretch(); self.undo_btn=button('Undo',self.undo); self.redo_btn=button('Redo',self.redo); row.addWidget(self.undo_btn); row.addWidget(self.redo_btn); tools.addLayout(row)
        tools.addWidget(label('1. Add clips  →  2. Edit a clip  →  3. Export video'))
        split=QSplitter(Qt.Orientation.Horizontal); split.setChildrenCollapsible(False)
        left=QWidget(); l=QVBoxLayout(left); l.setContentsMargins(0,0,0,0)
        self.preview_title=label('Select a clip'); l.addWidget(self.preview_title)
        self.player=None
        if QMediaPlayer is not None:
            self.video=QVideoWidget(); self.video.setMinimumSize(100,90); self.video.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Expanding)
            from lolreplay_sound_ui import AutoAudioTrack
            from lolreplay_mix_preview import MixedPreview
            l.addWidget(self.video,1); self.player=QMediaPlayer(self); self.auto_audio=AutoAudioTrack(self.player); self.mix_preview=MixedPreview(self.player,lambda message:self.status.setText(message)); self.audio=QAudioOutput(self); self.audio.setVolume(.4)
            existing=getattr(window,'audio',None)
            if existing is not None: self.audio.setDevice(existing.device())
            self.player.setAudioOutput(self.audio); self.player.setVideoOutput(self.video)
            self.player.positionChanged.connect(self.preview_position); self.player.playbackStateChanged.connect(self.preview_state)
        else: l.addWidget(label('Preview unavailable. Open the original clip.'),1)
        row=QHBoxLayout(); self.play_btn=button('Play selection',self.preview); row.addWidget(self.play_btn)
        self.open_btn=button('Open original',self.open_original); row.addWidget(self.open_btn); self.preview_time=label(''); row.addWidget(self.preview_time); row.addStretch(); l.addLayout(row)
        l.addWidget(label('Preview shows the original trim. Effects appear in the exported video.'))
        split.addWidget(left)
        right=QWidget(); rr=QVBoxLayout(right); rr.setContentsMargins(0,0,0,0)
        self.inspector=QTabWidget(); rr.addWidget(self.inspector)
        clip_page=QWidget(); form=QVBoxLayout(clip_page); scroll=QScrollArea(); scroll.setWidgetResizable(True); scroll.setWidget(clip_page); self.inspector.addTab(scroll,t('Edit clip'))
        self.edit_hint=label('Select a clip in the timeline to edit it.'); form.addWidget(self.edit_hint)
        self.start=self.spin(0,3600,3,.1); self.end=self.spin(0,3600,3,.1)
        self.start_slider=QSlider(Qt.Orientation.Horizontal); self.end_slider=QSlider(Qt.Orientation.Horizontal)
        for title,spin,slider in [('Start of clip',self.start,self.start_slider),('End of clip',self.end,self.end_slider)]:
            spin.setSuffix(' s'); spin.setAccessibleName(t(title)); slider.setAccessibleName(t(title)); row=QHBoxLayout(); row.addWidget(label(title),1); row.addWidget(spin); form.addLayout(row); form.addWidget(slider)
            slider.valueChanged.connect(lambda v,w=spin,s=slider:self.trim_slider(w,s,v)); slider.sliderReleased.connect(self.commit_trim)
            spin.editingFinished.connect(self.commit_trim)
        self.trim_reset=button('Reset trim',self.reset_trim); form.addWidget(self.trim_reset)
        self.volume=self.make_slider(form,'Clip volume',0,100,'%','volume')
        self.zoom=self.make_slider(form,'Zoom',100,300,'%','zoom')
        self.fade=QComboBox(); self.fade.setAccessibleName(t('Fade in and out'))
        for value,name in [(0,'Off'),(.25,'0.25 s'),(.5,'0.5 s'),(1,'1 s'),(2,'2 s'),(5,'5 s')]: self.fade.addItem(t(name) if value==0 else name,value)
        form.addWidget(label('Fade in and out')); form.addWidget(self.fade); self.fade.currentIndexChanged.connect(self.change_fade)
        form.addWidget(label('Text on video')); self.title=QLineEdit(); self.title.setPlaceholderText(t('Optional title…')); self.title.setMaxLength(200); self.title.editingFinished.connect(self.commit_title); form.addWidget(self.title)
        self.track_btn=button('Individual audio tracks',self.track_gains); form.addWidget(self.track_btn); form.addStretch()
        music_page=QWidget(); music_layout=QVBoxLayout(music_page); self.inspector.addTab(music_page,t('Music'))
        self.music=label('No music selected'); music_layout.addWidget(self.music)
        music_layout.addWidget(button('Add music…',self.choose_music)); music_layout.addWidget(button('Remove music',self.remove_music))
        self.music_gain=self.make_slider(music_layout,'Music volume',0,100,'%','music_gain')
        music_layout.addWidget(label('Music plays across the whole video.')); music_layout.addStretch()
        split.addWidget(right); split.setStretchFactor(0,3); split.setStretchFactor(1,2); split.setSizes([560,380]); tools.addWidget(split,4)
        row=QHBoxLayout(); self.add_btn=button('+ Add clips',self.add); self.add_btn.setObjectName('primary'); row.addWidget(self.add_btn); row.addWidget(button('Remove from project',self.remove)); row.addWidget(button('Move up',lambda:self.move(-1))); row.addWidget(button('Move down',lambda:self.move(1))); row.addStretch(); tools.addLayout(row)
        self.sequence=SequenceBar(); self.sequence.selectedClip.connect(lambda i:self.list.setCurrentRow(i)); tools.addWidget(self.sequence)
        self.list=QListWidget(); self.list.setAccessibleName(t('Project sequence')); self.list.setIconSize(QSize(88,50)); self.list.setFlow(QListWidget.Flow.LeftToRight); self.list.setWrapping(False); self.list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove); self.list.setDefaultDropAction(Qt.DropAction.MoveAction); self.list.setMaximumHeight(98); self.list.setMinimumHeight(76)
        self.list.currentRowChanged.connect(self.select); self.list.model().rowsMoved.connect(self.reorder); tools.addWidget(self.list)
        tools.addWidget(label('Drag clips to reorder them. Click a clip to edit.'))
        row=QHBoxLayout(); row.addWidget(label('Video format'))
        self.aspect=QComboBox()
        for key,name in [('landscape','Landscape 16:9'),('vertical','Vertical 9:16'),('square','Square 1:1')]: self.aspect.addItem(t(name),key)
        self.fps=QComboBox()
        for value in (30,60): self.fps.addItem(str(value)+' FPS',value)
        self.aspect.currentIndexChanged.connect(self.apply_settings); self.fps.currentIndexChanged.connect(self.apply_settings)
        row.addWidget(self.aspect); row.addWidget(self.fps); row.addStretch(); tools.addLayout(row)
        self.status=label(''); root.addWidget(self.status)
        self.progress=QProgressBar(); self.progress.setRange(0,100); self.progress.hide(); root.addWidget(self.progress)
        row=QHBoxLayout(); self.export_btn=button('Export video',self.export); self.export_btn.setObjectName('primary'); self.cancel_btn=button('Cancel export',self.cancel); self.cancel_btn.hide(); row.addWidget(self.export_btn,1); row.addWidget(self.cancel_btn); row.addWidget(button('Close',self.reject)); root.addLayout(row)
        self.shortcuts=[]
        for key,fn in [('Ctrl+S',self.save),('Ctrl+Z',self.undo),('Ctrl+Shift+Z',self.redo)]:
            shortcut=QShortcut(QKeySequence(key),self); shortcut.activated.connect(lambda fn=fn:fn() if self.work is None else None); self.shortcuts.append(shortcut)
        self.refresh()

    @staticmethod
    def spin(lo,hi,decimals,step):
        w=QDoubleSpinBox(); w.setRange(lo,hi); w.setDecimals(decimals); w.setSingleStep(step); w.setKeyboardTracking(False); return w

    def make_slider(self,layout,name,low,high,suffix,key):
        row=QHBoxLayout(); row.addWidget(label(name)); row.addStretch(); value=label(''); row.addWidget(value); layout.addLayout(row)
        slider=QSlider(Qt.Orientation.Horizontal); slider.setRange(low,high); slider.setAccessibleName(t(name)); layout.addWidget(slider)
        slider.valueChanged.connect(lambda v:value.setText(str(v)+suffix))
        slider.valueChanged.connect(lambda v,s=slider,k=key:self.slider_commit(k,v) if not s.isSliderDown() else None)
        slider.sliderReleased.connect(lambda s=slider,k=key:self.slider_commit(k,s.value()))
        value.setText(str(slider.value())+suffix)
        slider.value_label=value
        return slider

    def slider_commit(self,key,value):
        if self.updating: return
        if key=='music_gain':
            data=self.data(); data[key]=value; self.commit(data,refresh=False)
        else: self.change_field(key,value/100 if key=='zoom' else value)

    def data(self): return copy.deepcopy(self.history.value)
    def commit(self,data,index=None,refresh=True):
        try: self.history.commit(data)
        except ValueError as exc: self.status.setText(str(exc)); return False
        if refresh: self.refresh(index)
        else:
            self.update_summary()
            if self.loaded>=0 and self.loaded<self.list.count():
                self.list.item(self.loaded).setText(self.clip_label(self.loaded,self.history.value['clips'][self.loaded]))
        return True

    def clip_label(self,i,c): return f"{i+1}. {Path(c['path']).stem[:28]}\n{clock(c['end']-c['start'])}"
    def clip_icon(self,path):
        for key,pix in getattr(self.window,'thumbs',{}).items():
            if isinstance(key,tuple) and key and key[0]==path: return QIcon(pix)
        return self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPlay)

    def refresh(self,index=None):
        if index is None: index=self.list.currentRow()
        self.updating=True; self.list.clear()
        data=self.history.value
        for i,c in enumerate(data['clips']):
            item=QListWidgetItem(self.clip_icon(c['path']),self.clip_label(i,c)); item.setData(Qt.ItemDataRole.UserRole,i); item.setToolTip(Path(c['path']).name); self.list.addItem(item)
        self.list.setCurrentRow(min(max(0,index),len(data['clips'])-1))
        self.aspect.setCurrentIndex(self.aspect.findData(data['aspect'])); self.fps.setCurrentIndex(self.fps.findData(data['fps'])); self.music_gain.setValue(round(data['music_gain']))
        self.music.setText(Path(data['music']).name if data['music'] else t('No music selected'))
        self.updating=False; self.select(self.list.currentRow()); self.update_summary()

    def update_summary(self):
        data=self.history.value
        self.sequence.data=data['clips']; self.sequence.selected=self.loaded; self.sequence.update()
        self.undo_btn.setEnabled(bool(self.history.past)); self.redo_btn.setEnabled(bool(self.history.future))
        self.export_btn.setEnabled(bool(data['clips']) and self.work is None)
        self.status.setText(t('{0} clips · {1} total',len(data['clips']),clock(model.duration(data)))+(' · '+t('Unsaved project') if self.saved!=data else ''))

    def info(self,path):
        if path not in self.media_info:
            self.media_info[path]=probe(path)
        return self.media_info[path]

    def select(self,index):
        if self.updating: return
        self.loaded=index; clips=self.history.value['clips']; valid=0<=index<len(clips)
        self.updating=True
        for w in (self.start,self.end,self.start_slider,self.end_slider,self.volume,self.fade,self.zoom,self.title,self.trim_reset,self.track_btn,self.play_btn,self.open_btn): w.setEnabled(valid)
        if valid:
            c=clips[index]; self.preview_title.setText(Path(c['path']).name); self.edit_hint.setText(t('Changes apply automatically'))
            try: length=min(model.MAX_DURATION,self.info(c['path'])[0])
            except Exception: length=c['end']
            maximum=max(c['end'],length)
            for w,slider,key in ((self.start,self.start_slider,'start'),(self.end,self.end_slider,'end')):
                w.setMaximum(maximum); w.setValue(c[key]); slider.setRange(0,round(maximum*1000)); slider.setValue(round(c[key]*1000))
            self.volume.setValue(round(c['volume'])); self.zoom.setValue(round(c['zoom']*100)); self.title.setText(c['title'])
            idx=self.fade.findData(c['fade'])
            if idx<0: self.fade.addItem(f"{c['fade']:g} s",c['fade']); idx=self.fade.count()-1
            self.fade.setCurrentIndex(idx); self.track_btn.setEnabled(len(c['tracks'])>1)
            if self.player and self.preview_path!=c['path']:
                self.mix_preview.load(c['path']); self.preview_path=c['path']
            if self.player: self.player.pause(); self.player.setPosition(round(c['start']*1000))
        else:
            self.preview_title.setText(t('Select a clip')); self.edit_hint.setText(t('Select a clip in the timeline to edit it.'))
            if self.player: self.mix_preview.clear(); self.preview_path=None
        self.updating=False; self.sequence.data=clips; self.sequence.selected=index; self.sequence.update()

    def trim_slider(self,spin,slider,value):
        if self.updating: return
        spin.setValue(value/1000)
        if not slider.isSliderDown(): self.commit_trim()
    def commit_trim(self):
        if self.updating or self.loaded<0: return
        data=self.data(); c=data['clips'][self.loaded]
        start,end=self.start.value(),self.end.value()
        if end-start<.1:
            self.select(self.loaded); self.status.setText(t('Keep at least 0.1 seconds of the clip.')); return
        c.update(start=start,end=end)
        if self.commit(data,refresh=False):
            self.updating=True; self.start_slider.setValue(round(start*1000)); self.end_slider.setValue(round(end*1000)); self.updating=False
            if self.player: self.player.pause(); self.player.setPosition(round(start*1000))
        else: self.select(self.loaded)
    def reset_trim(self):
        if self.loaded<0: return
        try:
            c=self.history.value['clips'][self.loaded]; length=min(model.MAX_DURATION,self.info(c['path'])[0]); self.start.setValue(0); self.end.setValue(length); self.commit_trim()
        except Exception as exc: self.status.setText(str(exc))
    def change_field(self,key,value):
        if self.updating or self.loaded<0: return
        data=self.data(); data['clips'][self.loaded][key]=value
        if not self.commit(data,refresh=False): self.select(self.loaded)
    def change_fade(self,*_):
        if self.fade.currentData() is not None: self.change_field('fade',self.fade.currentData())
    def commit_title(self): self.change_field('title',self.title.text())

    def reorder(self,*_):
        if self.updating: return
        QTimer.singleShot(0,self.finish_reorder)
    def finish_reorder(self):
        if self.updating or self.work is not None: return
        data=self.data(); order=[self.list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.list.count())]
        if sorted(order)==list(range(len(data['clips']))):
            data['clips']=[data['clips'][i] for i in order]; self.commit(data,self.list.currentRow())

    def add(self):
        if len(self.history.value['clips'])>=model.MAX_CLIPS: self.status.setText(t('Project clip limit reached')); return
        picker=QDialog(self); picker.setWindowTitle(t('Choose clips from your library')); picker.resize(650,470); layout=QVBoxLayout(picker)
        layout.addWidget(label('Select one or more clips, then add them to the timeline.'))
        items=QListWidget(); items.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection); items.setIconSize(QSize(120,68)); layout.addWidget(items,1)
        for key in getattr(self.window,'snapshot',None) or []:
            path=key[0]; item=QListWidgetItem(self.clip_icon(path),Path(path).name); item.setData(Qt.ItemDataRole.UserRole,path); items.addItem(item)
        paths=[]
        def choose():
            paths.extend(item.data(Qt.ItemDataRole.UserRole) for item in items.selectedItems()); picker.accept()
        def browse():
            names,_=QFileDialog.getOpenFileNames(picker,t('Add clip'),str(self.window.out),'Video (*.mp4 *.mkv *.webm *.mov)')
            if names: paths.extend(names); picker.accept()
        row=QHBoxLayout(); row.addWidget(button('Browse files…',browse)); row.addWidget(button('Cancel',picker.reject)); row.addWidget(button('+ Add clips',choose)); layout.addLayout(row)
        if picker.exec()!=QDialog.DialogCode.Accepted: return
        data=self.data(); errors=[]
        for name in paths:
            if len(data['clips'])>=model.MAX_CLIPS: errors.append(t('Project clip limit reached')); break
            try:
                p=Path(name)
                if p.is_symlink() or p.resolve().parent!=self.window.out.resolve(): raise ValueError('Choose clips from the current library')
                path=str(p.resolve()); length,tracks,video=self.info(path)
                if not video or length<.1 or tracks>16: raise ValueError('Unsupported clip')
                end=min(length,model.MAX_DURATION-model.duration(data))
                if end<.1: raise ValueError('Project duration limit reached')
                data['clips'].append({'path':path,'start':0,'end':end,'volume':100,'fade':0,'zoom':1,'title':'','tracks':[100]*tracks})
            except Exception as exc: errors.append(Path(name).name+': '+str(exc))
        self.commit(data,len(data['clips'])-1)
        if errors: self.status.setText(' · '.join(errors[:3]))

    def track_gains(self):
        if self.loaded<0: return
        data=self.data(); c=data['clips'][self.loaded]; dialog=QDialog(self); dialog.setWindowTitle(t('Individual audio tracks')); layout=QVBoxLayout(dialog); sliders=[]
        for i,gain in enumerate(c['tracks']):
            row=QHBoxLayout(); row.addWidget(QLabel(t('Audio track {0}',i+1))); s=QSlider(Qt.Orientation.Horizontal); s.setRange(0,100); s.setValue(round(gain)); v=QLabel(str(round(gain))+'%'); s.valueChanged.connect(lambda n,w=v:w.setText(str(n)+'%')); row.addWidget(s,1); row.addWidget(v); layout.addLayout(row); sliders.append(s)
        layout.addWidget(button('Done',dialog.accept))
        if dialog.exec()==QDialog.DialogCode.Accepted:
            c['tracks']=[s.value() for s in sliders]; self.commit(data,refresh=False)

    def remove(self):
        i=self.list.currentRow()
        if i>=0:
            data=self.data(); data['clips'].pop(i); self.commit(data,i)
    def move(self,step):
        i=self.list.currentRow(); j=i+step; data=self.data()
        if 0<=i<len(data['clips']) and 0<=j<len(data['clips']):
            data['clips'][i],data['clips'][j]=data['clips'][j],data['clips'][i]; self.commit(data,j)
    def open_original(self):
        if self.loaded>=0: QDesktopServices.openUrl(QUrl.fromLocalFile(self.history.value['clips'][self.loaded]['path']))
    def preview(self):
        if self.loaded<0: return
        if not self.player: self.open_original(); return
        if self.player.playbackState()==QMediaPlayer.PlaybackState.PlayingState or self.mix_preview.pending is not None: self.mix_preview.pause(); return
        self.mix_preview.request(self.play_ready)
    def play_ready(self):
        if self.loaded<0 or self.work is not None: return
        c=self.history.value['clips'][self.loaded]
        if not c['start']*1000<=self.player.position()<c['end']*1000: self.player.setPosition(round(c['start']*1000))
        self.player.play()
    def preview_position(self,ms):
        self.preview_time.setText(clock(ms/1000))
        if self.loaded>=0 and not self.updating and self.player.playbackState()==QMediaPlayer.PlaybackState.PlayingState:
            if ms>=self.history.value['clips'][self.loaded]['end']*1000: self.player.pause()
    def preview_state(self,state): self.play_btn.setText(t('Pause') if state==QMediaPlayer.PlaybackState.PlayingState else t('Play selection'))

    def apply_settings(self,*_):
        if self.updating: return
        data=self.data(); data.update(aspect=self.aspect.currentData(),fps=self.fps.currentData()); self.commit(data,refresh=False)
    def choose_music(self):
        name,_=QFileDialog.getOpenFileName(self,t('Add music…'),str(Path.home()),'Audio (*.mp3 *.wav *.flac *.ogg *.m4a *.aac)')
        if name:
            data=self.data(); data['music']=str(Path(name).resolve()); self.commit(data)
    def remove_music(self):
        data=self.data(); data['music']=''; self.commit(data)
    def undo(self): self.history.undo(); self.refresh()
    def redo(self): self.history.redo(); self.refresh()
    def discard(self):
        self.flush_edits()
        if self.saved==self.history.value: return True
        return QMessageBox.question(self,t('Unsaved project'),t('Discard unsaved project changes?'),QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes
    def new(self):
        if self.discard():
            self.history=model.History(); self.saved=self.data(); self.project_path=None; self.refresh()
    def open(self):
        if not self.discard(): return
        name,_=QFileDialog.getOpenFileName(self,t('Open project'),str(Path.home()),'Director (*.lolreplay-project.json)')
        if name:
            try: self.history=model.History(model.load(name)); self.saved=self.data(); self.project_path=Path(name); self.refresh()
            except Exception as exc: self.status.setText(str(exc))
    def flush_edits(self):
        if self.loaded>=0:
            self.start.interpretText(); self.end.interpretText()
            if self.title.text()!=self.history.value['clips'][self.loaded]['title']: self.commit_title()
            c=self.history.value['clips'][self.loaded]
            if abs(self.start.value()-c['start'])>.00051 or abs(self.end.value()-c['end'])>.00051: self.commit_trim()

    def save(self):
        self.flush_edits()
        if self.project_path is None:
            name,_=QFileDialog.getSaveFileName(self,t('Save project'),str(Path.home()/'untitled.lolreplay-project.json'),'Director (*.lolreplay-project.json)')
            if not name: return
            if not name.endswith('.lolreplay-project.json'): name+='.lolreplay-project.json'
            target=Path(name)
            if target.exists() and QMessageBox.question(self,t('Replace project?'),t('Replace existing project file?'),QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes: return
        else: target=self.project_path
        try: model.save(target,self.data()); self.saved=self.data(); self.project_path=target; self.update_summary()
        except Exception as exc: self.status.setText(str(exc))

    def export(self):
        if self.work is not None or not self.history.value['clips']: return
        self.flush_edits()
        try:
            if self.player: self.mix_preview.pause()
            self.progress.show(); self.cancel_btn.show()
            self.work=tempfile.TemporaryDirectory(prefix='lolreplay-director-ui-')
            job=Path(self.work.name)/'job.json'; model.save(job,self.data())
            self.cancelling=False; self.publishing=False; self.buffer=''; self.errors=''; self.saved_output=''; self.recovery=''; self.progress.setRange(0,100); self.progress.setValue(0)
            self.tools.setEnabled(False); self.export_btn.setEnabled(False); self.cancel_btn.setEnabled(True)
            self.status.setText(t('Exporting project…'))
            self.proc.start(sys.executable,[str(Path(model.__file__).resolve()),str(job),str(self.window.out),str(Path(self.work.name)/'cancel')])
        except Exception as exc:
            self.clear_work(); self.status.setText(str(exc))

    def read_output(self):
        self.buffer+=bytes(self.proc.readAllStandardOutput()).decode(errors='replace')
        lines=self.buffer.split('\n'); self.buffer=lines.pop()
        for line in lines:
            if line.startswith('PROGRESS '):
                try:
                    a,b=map(int,line[9:].split('/')); self.progress.setValue(min(99,round(100*a/b)))
                    if not self.cancelling: self.status.setText(t('Rendering segment')+f' {a+1}/{b}')
                except (ValueError,ZeroDivisionError): pass
            elif line=='PUBLISHING':
                self.publishing=True; self.cancel_btn.setEnabled(False); self.status.setText(t('Finishing export safely…'))
            elif line.startswith('SAVED '): self.saved_output=line[6:]
            elif line.startswith('RECOVERY '): self.recovery=line[9:]
    def read_error(self): self.errors=(self.errors+bytes(self.proc.readAllStandardError()).decode(errors='replace'))[-4000:]
    def cancel(self):
        if self.work is None or self.cancelling or self.publishing: return
        try: (Path(self.work.name)/'cancel').touch()
        except OSError as exc: self.status.setText(str(exc)); return
        self.cancelling=True; self.cancel_btn.setEnabled(False); self.progress.setRange(0,0)
        self.status.setText(t('Cancelling export…'))
    def clear_work(self):
        if self.work is not None: self.work.cleanup(); self.work=None
        self.cancelling=False; self.publishing=False; self.progress.setRange(0,100)
        self.tools.setEnabled(True); self.cancel_btn.setEnabled(False); self.cancel_btn.hide(); self.export_btn.setEnabled(bool(self.history.value['clips']))
    def finished(self,code,status):
        if self.work is None: return
        self.read_output(); self.read_error(); was_cancelled=self.cancelling; self.clear_work()
        if code==0 and self.saved_output:
            self.progress.setValue(100); self.status.setText(t('Changes saved: ')+self.saved_output); self.window.refresh_library(force=True)
        elif code==2 or (was_cancelled and not self.errors and not self.recovery):
            self.progress.setValue(0); self.status.setText(t('Export cancelled. Original unchanged.'))
        else:
            self.progress.setValue(0); self.status.setText((t('Export retained locally: ')+self.recovery+' · ' if self.recovery else '')+(self.errors.strip() or t('Export cancelled. Original unchanged.')))
    def failed(self,error):
        if error==QProcess.ProcessError.FailedToStart: self.clear_work(); self.status.setText(self.proc.errorString())
    def reject(self):
        if self.work is not None:
            if not self.publishing: self.cancel()
            return
        if self.discard():
            if self.player: self.mix_preview.shutdown()
            super().reject()
    def closeEvent(self,event):
        event.ignore(); self.reject()
