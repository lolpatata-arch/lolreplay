"""Temporary mixed-audio preview; never writes into the clip library."""
import json
import os
from pathlib import Path
import shutil
import tempfile
from PySide6.QtCore import QObject,QProcess,QTimer,QUrl
from lolreplay_i18n import t

def mix_args(source,target,tracks):
    if type(tracks) is not int or not 2<=tracks<=16: raise ValueError('Invalid preview track count')
    graph=';'.join(f'[0:a:{i}]aresample=48000,aformat=channel_layouts=stereo[a{i}]' for i in range(tracks))
    graph+=';'+''.join(f'[a{i}]' for i in range(tracks))+f'amix=inputs={tracks}:duration=longest:normalize=0,alimiter=limit=0.95:level=false[mix]'
    args=['-nostdin','-hide_banner','-v','error','-y','-filter_complex_threads','1','-threads','1','-protocol_whitelist','file,pipe','-i',str(source),'-filter_complex',graph,'-map','0:v:0','-map','[mix]','-map','0:a','-c','copy','-c:a:0','aac','-b:a:0','320k','-metadata:s:a:0','title=lolreplay_mix','-disposition:a:0','default']
    for i in range(1,tracks+1): args+=['-disposition:a:'+str(i),'0']
    return args+['-f','matroska',str(target)]

class MixedPreview(QObject):
    """Start only when playback is requested. One temporary preview per player."""
    def __init__(self,player,status):
        super().__init__(player); self.player=player; self.status=status
        self.path=None; self.tracks=None; self.ready=False; self.directory=None
        self.job=None; self.pending=None; self.seek_position=0; self.loading=False
        self.load_timer=QTimer(self); self.load_timer.setSingleShot(True); self.load_timer.timeout.connect(self.load_failed)
        self.player.mediaStatusChanged.connect(self.media_status)

    def clear(self):
        self.pending=None; self.loading=False; self.load_timer.stop()
        job=self.job; self.job=None
        if job is not None:
            job['proc'].kill()
        self.player.stop(); self.player.setSource(QUrl())
        if self.directory is not None:
            self.directory.cleanup(); self.directory=None
        self.path=None; self.tracks=None; self.ready=False

    def load(self,path,tracks=None):
        self.clear()
        if path:
            self.path=str(path); self.tracks=tracks; self.ready=tracks is not None and tracks<=1
            self.player.setSource(QUrl.fromLocalFile(self.path))

    def pause(self):
        self.pending=None
        self.player.pause()

    def request(self,callback):
        if not self.path: return
        if self.ready:
            if self.loading: self.pending=callback
            else: callback()
            return
        self.pending=callback
        if self.job is not None: return
        if self.tracks is None:
            self.start('probe','ffprobe',['-v','error','-protocol_whitelist','file,pipe','-select_streams','a','-show_entries','stream=index','-of','json',self.path])
        else: self.render()

    def render(self):
        if self.tracks<=1:
            self.ready=True; self.complete(); return
        if self.tracks>16: self.fallback('Too many audio tracks'); return
        directory=None
        try:
            cache=Path(os.environ.get('XDG_CACHE_HOME',str(Path.home()/'.cache')))/'lolreplay'
            cache.mkdir(parents=True,exist_ok=True,mode=0o700)
            if shutil.disk_usage(cache).free < Path(self.path).stat().st_size*1.2+64*1024**2:
                raise OSError('Not enough space for temporary audio preview')
            directory=tempfile.TemporaryDirectory(prefix='preview-',dir=cache)
            target=Path(directory.name)/'mix.mkv'
            self.status(t('Preparing all audio tracks…'))
            self.start('mix','ffmpeg',mix_args(self.path,target,self.tracks),directory,target)
        except (OSError,ValueError) as exc:
            if directory is not None: directory.cleanup()
            self.fallback(str(exc))

    def start(self,kind,program,args,directory=None,target=None):
        proc=QProcess(self); timer=QTimer(proc); timer.setSingleShot(True)
        job={'proc':proc,'kind':kind,'directory':directory,'target':target,'timer':timer}
        self.job=job
        timer.timeout.connect(proc.kill)
        proc.finished.connect(lambda code,status:self.finished(job,code))
        proc.errorOccurred.connect(lambda error:self.finished(job,-1) if error==QProcess.ProcessError.FailedToStart else None)
        proc.start(program,args); timer.start(8000 if kind=='probe' else 180000)

    def finished(self,job,code):
        if job.get('finished'): return
        job['finished']=True; job['timer'].stop(); proc=job['proc']
        raw=bytes(proc.readAllStandardOutput()); error=bytes(proc.readAllStandardError()).decode(errors='replace')[-500:]
        proc.deleteLater()
        directory=job['directory']
        if job is not self.job:
            if directory is not None: directory.cleanup()
            return
        self.job=None
        if code!=0:
            if directory is not None: directory.cleanup()
            self.fallback(error or 'Preview preparation failed'); return
        if job['kind']=='probe':
            try: self.tracks=len(json.loads(raw)['streams'])
            except (ValueError,KeyError,TypeError): self.fallback('Cannot read audio tracks'); return
            self.render(); return
        target=job['target']
        if not target.is_file() or target.stat().st_size==0:
            directory.cleanup(); self.fallback('Empty audio preview'); return
        self.seek_position=self.player.position(); self.directory=directory; self.ready=True; self.loading=True
        self.player.stop(); self.load_timer.start(10000); self.player.setSource(QUrl.fromLocalFile(str(target)))

    def media_status(self,status):
        if not self.loading: return
        from PySide6.QtMultimedia import QMediaPlayer
        if status in (QMediaPlayer.MediaStatus.LoadedMedia,QMediaPlayer.MediaStatus.BufferedMedia):
            self.loading=False; self.load_timer.stop(); self.player.setActiveAudioTrack(0); self.player.setPosition(self.seek_position)
            self.status(t('All audio tracks ready')); self.complete()
        elif status==QMediaPlayer.MediaStatus.InvalidMedia:
            self.load_failed()

    def load_failed(self):
        if not self.loading: return
        self.loading=False; self.load_timer.stop(); self.ready=True
        self.player.setSource(QUrl.fromLocalFile(self.path))
        if self.directory is not None: self.directory.cleanup(); self.directory=None
        self.status(t('Mixed preview unavailable; select an individual track.')); self.complete()

    def complete(self):
        callback=self.pending; self.pending=None
        if callback is not None: callback()

    def fallback(self,error):
        self.ready=True; self.status(t('Mixed preview unavailable; select an individual track.')+' '+error); self.complete()

    def listen(self,index):
        self.request(lambda:self.player.setActiveAudioTrack(index+(1 if self.directory is not None and self.player.source().toLocalFile()==str(Path(self.directory.name)/'mix.mkv') else 0)))

    def shutdown(self):
        job=self.job
        self.clear()
        if job is not None and not job.get('finished'):
            job['proc'].waitForFinished(1000)
