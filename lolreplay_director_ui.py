"""Director project editor. Existing single-clip editor remains independent."""
import copy
from pathlib import Path
import sys
import tempfile
from PySide6.QtCore import QProcess,Qt,QUrl
from PySide6.QtGui import QColor,QDesktopServices,QPainter
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QGridLayout,QLabel,QPushButton,
    QListWidget,QDoubleSpinBox,QLineEdit,QComboBox,QFileDialog,QMessageBox,QProgressBar,
    QScrollArea,QWidget,QInputDialog)
import lolreplay_director as model
from lolreplay_export import probe
from lolreplay_i18n import t

def button(text,fn):
    b=QPushButton(t(text)); b.clicked.connect(fn); return b

class SequenceBar(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent); self.data=[]; self.selected=-1; self.setMinimumHeight(55)
        self.setAccessibleName(t('Project sequence'))
    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        total=sum(c['end']-c['start'] for c in self.data)
        if total<=0: return
        width=max(1,self.width()-4); offset=2.
        for i,c in enumerate(self.data):
            span=(c['end']-c['start'])/total*width
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor('#b72445' if i==self.selected else '#4d5366'))
            p.drawRoundedRect(int(offset),3,max(1,int(span)-2),27,4,4)
            if span>27:
                p.setPen(QColor('#ffffff')); p.drawText(int(offset)+5,21,str(i+1))
            offset+=span
        p.setPen(self.palette().text().color()); p.drawText(3,49,f'{total:.2f} s')
        p.end()

class Director(QDialog):
    def __init__(self,window):
        super().__init__(window); self.window=window; self.history=model.History()
        self.saved=copy.deepcopy(self.history.value); self.project_path=None; self.loaded=-1; self.updating=False
        self.proc=QProcess(self); self.proc.finished.connect(self.finished); self.proc.errorOccurred.connect(self.failed)
        self.proc.readyReadStandardOutput.connect(self.read_output); self.proc.readyReadStandardError.connect(self.read_error)
        self.work=None; self.buffer=''; self.errors=''; self.saved_output=''; self.recovery=''
        self.setWindowTitle('lolreplay — DIRECTOR'); self.resize(900,680)
        root=QVBoxLayout(self); self.tools=QWidget(); tools=QVBoxLayout(self.tools); tools.setContentsMargins(0,0,0,0); root.addWidget(self.tools,1)
        row=QHBoxLayout()
        for name,fn in [('New project',self.new),('Open project',self.open),('Save project',self.save),('Undo',self.undo),('Redo',self.redo)]: row.addWidget(button(name,fn))
        tools.addLayout(row)
        hint=QLabel(t('Combine local clips in sequence. Titles, zoom and fades are rendered on export. Originals are kept.')); hint.setWordWrap(True); tools.addWidget(hint)
        edit_hint=QLabel(t('Apply edits before switching segments, saving or exporting.')); edit_hint.setWordWrap(True); tools.addWidget(edit_hint)
        self.sequence=SequenceBar(); tools.addWidget(self.sequence)
        self.list=QListWidget(); self.list.setAccessibleName(t('Project sequence')); self.list.currentRowChanged.connect(self.select); tools.addWidget(self.list,2)
        row=QHBoxLayout()
        for name,fn in [('Add clip',self.add),('Remove',self.remove),('Move up',lambda:self.move(-1)),('Move down',lambda:self.move(1)),('Open original',self.preview)]: row.addWidget(button(name,fn))
        tools.addLayout(row)
        scroll=QScrollArea(); scroll.setWidgetResizable(True); panel=QWidget(); grid=QGridLayout(panel); scroll.setWidget(panel); tools.addWidget(scroll,3)
        self.start=self.spin(0,3600,3,.1); self.end=self.spin(0,3600,3,.1); self.volume=self.spin(0,100,0,5); self.fade=self.spin(0,5,2,.1); self.zoom=self.spin(1,3,2,.1); self.title=QLineEdit(); self.title.setMaxLength(200)
        for i,(name,w) in enumerate([('Trim start in seconds',self.start),('Trim end in seconds',self.end),('Original audio volume',self.volume),('Fade in and out (seconds)',self.fade),('Center zoom',self.zoom),('Overlay title',self.title)]):
            lab=QLabel(t(name)); lab.setWordWrap(True); grid.addWidget(lab,i,0); grid.addWidget(w,i,1); w.setAccessibleName(t(name))
        self.track_btn=button('Audio track gains',self.track_gains); grid.addWidget(self.track_btn,6,0,1,2)
        self.apply_btn=button('Apply segment changes',self.apply); grid.addWidget(self.apply_btn,7,0,1,2)
        self.aspect=QComboBox()
        for key,name in [('landscape','Landscape 16:9'),('vertical','Vertical 9:16'),('square','Square 1:1')]: self.aspect.addItem(t(name),key)
        self.fps=QComboBox()
        for value in (30,60): self.fps.addItem(str(value)+' FPS',value)
        self.music=QLabel(''); self.music.setWordWrap(True); self.music.setTextFormat(Qt.TextFormat.PlainText); self.music_gain=self.spin(0,100,0,5)
        grid.addWidget(QLabel(t('Export format')),8,0); grid.addWidget(self.aspect,8,1)
        grid.addWidget(QLabel('FPS'),9,0); grid.addWidget(self.fps,9,1)
        grid.addWidget(self.music,10,0,1,2); grid.addWidget(button('Add music…',self.choose_music),11,0); grid.addWidget(button('Remove music',self.remove_music),11,1)
        grid.addWidget(QLabel(t('Music volume')),12,0); grid.addWidget(self.music_gain,12,1)
        grid.addWidget(button('Apply project settings',self.apply_settings),13,0,1,2)
        self.status=QLabel(''); self.status.setWordWrap(True); self.status.setTextFormat(Qt.TextFormat.PlainText); root.addWidget(self.status)
        self.progress=QProgressBar(); self.progress.setRange(0,100); root.addWidget(self.progress)
        row=QHBoxLayout(); self.export_btn=button('Export project',self.export); self.cancel_btn=button('Cancel export',self.cancel); self.cancel_btn.setEnabled(False); row.addWidget(self.export_btn); row.addWidget(self.cancel_btn); row.addWidget(button('Close',self.reject)); root.addLayout(row)
        self.refresh()

    @staticmethod
    def spin(lo,hi,decimals,step):
        w=QDoubleSpinBox(); w.setRange(lo,hi); w.setDecimals(decimals); w.setSingleStep(step); w.setKeyboardTracking(False); return w

    def data(self): return copy.deepcopy(self.history.value)
    def commit(self,data,index=None):
        try: self.history.commit(data)
        except ValueError as exc: self.status.setText(str(exc)); return False
        self.refresh(index); return True

    def refresh(self,index=None):
        if index is None: index=self.list.currentRow()
        self.updating=True; self.list.clear()
        data=self.history.value
        for i,c in enumerate(data['clips']):
            self.list.addItem(f"{i+1:02}   {Path(c['path']).name}  ·  {c['start']:.2f}–{c['end']:.2f} s")
        self.list.setCurrentRow(min(max(0,index),len(data['clips'])-1)); self.updating=False
        self.aspect.setCurrentIndex(self.aspect.findData(data['aspect'])); self.fps.setCurrentIndex(self.fps.findData(data['fps'])); self.music_gain.setValue(data['music_gain'])
        self.music.setText(t('Local music')+': '+(Path(data['music']).name if data['music'] else t('No music selected')))
        self.select(self.list.currentRow()); self.export_btn.setEnabled(bool(data['clips']) and self.work is None)
        self.status.setText(f"{len(data['clips'])}/{model.MAX_CLIPS} · {model.duration(data):.2f} s"+(' *' if self.saved!=data else ''))

    def select(self,index):
        if self.updating: return
        self.loaded=index; clips=self.history.value['clips']; valid=0<=index<len(clips)
        for w in (self.start,self.end,self.volume,self.fade,self.zoom,self.title,self.apply_btn,self.track_btn): w.setEnabled(valid)
        if valid:
            c=clips[index]
            for k,w in [('start',self.start),('end',self.end),('volume',self.volume),('fade',self.fade),('zoom',self.zoom)]: w.setValue(c[k])
            self.title.setText(c['title'])
        self.sequence.data=clips; self.sequence.selected=index; self.sequence.update()

    def add(self):
        if len(self.history.value['clips'])>=model.MAX_CLIPS: self.status.setText(t('Project clip limit reached')); return
        name,_=QFileDialog.getOpenFileName(self,t('Add clip'),str(self.window.out),'Video (*.mp4 *.mkv *.webm *.mov)')
        if not name: return
        try:
            p=Path(name)
            if p.is_symlink() or p.resolve().parent!=self.window.out.resolve(): raise ValueError('Choose clips from the current library')
            length,tracks,video=probe(p)
            if not video or length<.1 or tracks>16: raise ValueError('Unsupported clip')
            data=self.data(); data['clips'].append({'path':str(p.resolve()),'start':0,'end':min(length,model.MAX_DURATION-model.duration(data)),'volume':100,'fade':0,'zoom':1,'title':'','tracks':[100]*tracks})
            self.commit(data,len(data['clips'])-1)
        except Exception as exc: self.status.setText(str(exc))

    def apply(self):
        if self.loaded<0: return
        data=self.data(); c=data['clips'][self.loaded]
        c.update(start=self.start.value(),end=self.end.value(),volume=self.volume.value(),fade=self.fade.value(),zoom=self.zoom.value(),title=self.title.text())
        self.commit(data,self.loaded)

    def track_gains(self):
        if self.loaded<0: return
        data=self.data(); c=data['clips'][self.loaded]
        text,ok=QInputDialog.getText(self,t('Audio track gains'),t('Track gains in percent, separated by commas:'),text=', '.join(str(round(v)) for v in c['tracks']))
        if not ok: return
        try:
            gains=[float(x.strip()) for x in text.split(',') if x.strip()]
            if len(gains)!=len(c['tracks']): raise ValueError('Enter one gain per recorded track')
            c['tracks']=gains; self.commit(data,self.loaded)
        except ValueError as exc: self.status.setText(str(exc))

    def remove(self):
        i=self.list.currentRow()
        if i>=0:
            data=self.data(); data['clips'].pop(i); self.commit(data,i)

    def move(self,step):
        i=self.list.currentRow(); j=i+step; data=self.data()
        if 0<=i<len(data['clips']) and 0<=j<len(data['clips']):
            data['clips'][i],data['clips'][j]=data['clips'][j],data['clips'][i]; self.commit(data,j)

    def preview(self):
        if self.loaded>=0: QDesktopServices.openUrl(QUrl.fromLocalFile(self.history.value['clips'][self.loaded]['path']))

    def apply_settings(self):
        data=self.data(); data.update(aspect=self.aspect.currentData(),fps=self.fps.currentData(),music_gain=self.music_gain.value()); self.commit(data)
    def choose_music(self):
        name,_=QFileDialog.getOpenFileName(self,t('Add music…'),str(Path.home()),'Audio (*.mp3 *.wav *.flac *.ogg *.m4a *.aac)')
        if name:
            data=self.data(); data['music']=str(Path(name).resolve()); self.commit(data)
    def remove_music(self):
        data=self.data(); data['music']=''; self.commit(data)

    def undo(self): self.history.undo(); self.refresh()
    def redo(self): self.history.redo(); self.refresh()
    def discard(self):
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
    def save(self):
        if self.project_path is None:
            name,_=QFileDialog.getSaveFileName(self,t('Save project'),str(Path.home()/'untitled.lolreplay-project.json'),'Director (*.lolreplay-project.json)')
            if not name: return
            if not name.endswith('.lolreplay-project.json'): name+='.lolreplay-project.json'
            target=Path(name)
            if target.exists() and QMessageBox.question(self,t('Replace project?'),t('Replace existing project file?'),QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes: return
        else: target=self.project_path
        try: model.save(target,self.data()); self.saved=self.data(); self.project_path=target; self.refresh()
        except Exception as exc: self.status.setText(str(exc))

    def export(self):
        if self.work is not None or not self.history.value['clips']: return
        try:
            self.work=tempfile.TemporaryDirectory(prefix='lolreplay-director-ui-')
            job=Path(self.work.name)/'job.json'; model.save(job,self.data())
            self.buffer=''; self.errors=''; self.saved_output=''; self.recovery=''; self.progress.setValue(0)
            self.tools.setEnabled(False); self.export_btn.setEnabled(False); self.cancel_btn.setEnabled(True)
            self.status.setText(t('Exporting project…'))
            self.proc.start(sys.executable,[str(Path(model.__file__).resolve()),str(job),str(self.window.out)])
        except Exception as exc:
            self.clear_work(); self.status.setText(str(exc))

    def read_output(self):
        self.buffer+=bytes(self.proc.readAllStandardOutput()).decode(errors='replace')
        lines=self.buffer.split('\n'); self.buffer=lines.pop()
        for line in lines:
            if line.startswith('PROGRESS '):
                try:
                    a,b=map(int,line[9:].split('/')); self.progress.setValue(min(99,round(100*a/b)))
                    self.status.setText(t('Rendering segment')+f' {a+1}/{b}')
                except (ValueError,ZeroDivisionError): pass
            elif line.startswith('SAVED '): self.saved_output=line[6:]
            elif line.startswith('RECOVERY '): self.recovery=line[9:]
    def read_error(self): self.errors=(self.errors+bytes(self.proc.readAllStandardError()).decode(errors='replace'))[-4000:]
    def cancel(self):
        if self.work is not None: self.cancel_btn.setEnabled(False); self.status.setText(t('Cancelling export…')); self.proc.terminate()
    def clear_work(self):
        if self.work is not None: self.work.cleanup(); self.work=None
        self.tools.setEnabled(True); self.cancel_btn.setEnabled(False); self.export_btn.setEnabled(bool(self.history.value['clips']))
    def finished(self,code,status):
        if self.work is None: return
        self.read_output(); self.read_error(); self.clear_work()
        if code==0 and self.saved_output:
            self.progress.setValue(100); self.status.setText(t('Changes saved: ')+self.saved_output); self.window.refresh_library(force=True)
        else:
            self.progress.setValue(0); self.status.setText((t('Export retained locally: ')+self.recovery+' · ' if self.recovery else '')+(self.errors.strip() or t('Export cancelled. Original unchanged.')))
    def failed(self,error):
        if error==QProcess.ProcessError.FailedToStart: self.clear_work(); self.status.setText(self.proc.errorString())
    def reject(self):
        if self.work is not None: self.status.setText(t('Cancel or finish export before closing.')); return
        if self.discard(): super().reject()
    def closeEvent(self,event):
        event.ignore(); self.reject()
