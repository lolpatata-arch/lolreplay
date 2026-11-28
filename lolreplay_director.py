"""Non-destructive local multi-clip project model and export pipeline."""
import copy
import json
import math
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import uuid
from lolreplay_export import probe
import lolreplay_storage as storage

MAX_CLIPS=12
MAX_DURATION=3600
MAX_PROJECT=256*1024
SIZES={'landscape':(1920,1080),'vertical':(1080,1920),'square':(1080,1080)}

def empty():
    return {'schema':1,'clips':[],'music':'','music_gain':25,'aspect':'landscape','fps':60}

def number(value,low,high):
    if type(value) not in (int,float) or not math.isfinite(value) or not low<=value<=high:
        raise ValueError('Invalid project number')
    return float(value)

def local_path(value,optional=False):
    if optional and value=='': return ''
    if not isinstance(value,str) or len(value)>4096 or '\x00' in value or not Path(value).is_absolute():
        raise ValueError('Expected absolute local media path')
    return value

def validate(data):
    if not isinstance(data,dict) or type(data.get('schema')) is not int or data.get('schema')!=1 or not isinstance(data.get('clips'),list) or len(data['clips'])>MAX_CLIPS:
        raise ValueError('Invalid Director project')
    out=empty()
    if not isinstance(data.get('aspect'),str) or data.get('aspect') not in SIZES or type(data.get('fps')) is not int or data.get('fps') not in (30,60): raise ValueError('Invalid project format')
    out.update(aspect=data['aspect'],fps=data['fps'],music=local_path(data.get('music',''),True),music_gain=number(data.get('music_gain',25),0,100))
    for clip in data['clips']:
        if not isinstance(clip,dict): raise ValueError('Invalid segment')
        start=number(clip.get('start'),0,MAX_DURATION); end=number(clip.get('end'),0,MAX_DURATION)
        if end-start<.1: raise ValueError('Segment is too short')
        title=clip.get('title','')
        if not isinstance(title,str) or len(title)>200 or any(ord(c)<32 for c in title): raise ValueError('Invalid title')
        gains=clip.get('tracks',[])
        if not isinstance(gains,list) or len(gains)>16: raise ValueError('Invalid audio tracks')
        out['clips'].append({'path':local_path(clip.get('path')),'start':start,'end':end,
            'volume':number(clip.get('volume',100),0,100),'fade':number(clip.get('fade',0),0,5),
            'zoom':number(clip.get('zoom',1),1,3),'title':title,'tracks':[number(v,0,100) for v in gains]})
    if duration(out)>MAX_DURATION: raise ValueError('Project exceeds one hour')
    return out

def duration(data):
    return sum(c['end']-c['start'] for c in data['clips'])

class History:
    def __init__(self,data=None):
        self.value=validate(data if data is not None else empty()); self.past=[]; self.future=[]
    def commit(self,value):
        value=validate(value)
        if value==self.value: return
        self.past=(self.past+[copy.deepcopy(self.value)])[-50:]; self.future=[]; self.value=value
    def undo(self):
        if self.past: self.future.append(self.value); self.value=self.past.pop()
    def redo(self):
        if self.future: self.past.append(self.value); self.value=self.future.pop()

def load(path):
    with Path(path).open('rb') as f: data=f.read(MAX_PROJECT+1)
    if len(data)>MAX_PROJECT: raise ValueError('Project file is too large')
    return validate(json.loads(data))

def save(path,data):
    path=Path(path); value=validate(data)
    fd,name=tempfile.mkstemp(prefix='.director-',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(value,f,ensure_ascii=False,indent=2); f.write('\n'); f.flush(); os.fsync(f.fileno())
        os.replace(name,path)
    finally:
        Path(name).unlink(missing_ok=True)

def segment_args(clip,tracks,aspect,fps,index):
    """Normalize every segment to the same video/audio format for safe concatenation."""
    w,h=SIZES[aspect]; length=clip['end']-clip['start']; fade=min(clip['fade'],length/2)
    args=['-hide_banner','-nostdin','-v','error','-filter_complex_threads','2','-y','-ss',f"{clip['start']:.6f}",'-threads','2','-protocol_whitelist','file,pipe','-i',clip['path']]
    zoom=clip['zoom']
    vf=f'scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1'
    if zoom>1: vf+=f',crop=trunc(iw/{zoom:.4f}/2)*2:trunc(ih/{zoom:.4f}/2)*2,scale={w}:{h},setsar=1'
    vf+=f',fps={fps},tpad=stop_mode=clone:stop_duration={length:.6f},trim=duration={length:.6f},setpts=PTS-STARTPTS'
    if clip['title']: vf+=f",drawtext=textfile=title-{index}.txt:expansion=none:fontcolor=white:fontsize={max(24,h//23)}:box=1:boxcolor=black@0.65:boxborderw=12:x=(w-tw)/2:y=h-th-60"
    if fade>0: vf+=f',fade=t=in:st=0:d={fade:.6f},fade=t=out:st={length-fade:.6f}:d={fade:.6f}'
    filters=[f'[0:v:0]{vf}[v]']
    for i in range(tracks):
        gain=clip['volume']/100*(clip['tracks'][i]/100 if i<len(clip['tracks']) else 1)
        filters.append(f'[0:a:{i}]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,asetpts=PTS-STARTPTS,volume={gain:.4f}[a{i}]')
    if tracks>1: filters.append(''.join(f'[a{i}]' for i in range(tracks))+f'amix=inputs={tracks}:duration=longest:normalize=0,alimiter=limit=0.95:level=false[mix]'); audio='[mix]'
    elif tracks==1: audio='[a0]'
    else: filters.append('anullsrc=r=48000:cl=stereo[silence]'); audio='[silence]'
    af=f'apad,atrim=duration={length:.6f},asetpts=PTS-STARTPTS'
    if fade>0: af+=f',afade=t=in:st=0:d={fade:.6f},afade=t=out:st={length-fade:.6f}:d={fade:.6f}'
    filters.append(audio+af+'[a]')
    return args+['-filter_complex',';'.join(filters),'-map','[v]','-map','[a]','-t',f'{length:.6f}','-c:v','libx264','-threads','4','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-c:a','aac','-ar','48000','-ac','2','-b:a','192k','-map_metadata','-1',f'segment-{index:02}.mp4']

def join_args(data):
    args=['-hide_banner','-nostdin','-v','error','-y','-f','concat','-safe','1','-i','segments.txt']
    if data['music']:
        length=duration(data)
        args+=['-stream_loop','-1','-protocol_whitelist','file,pipe','-i',data['music'],'-filter_complex',f'[1:a:0]aresample=48000,aformat=channel_layouts=stereo,volume={data["music_gain"]/100:.4f}[m];[0:a:0][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95:level=false[a]','-map','0:v:0','-map','[a]','-c:v','copy','-c:a','aac','-b:a','192k','-t',f'{length:.6f}']
    else: args+=['-map','0:v:0','-map','0:a:0','-c','copy']
    return args+['-movflags','+faststart','-map_metadata','-1','result.mp4']

# Signal handlers must not wait on subprocess locks or do filesystem work.
_cancel_requested=False
_cancel_file=None

def cancelled(signum,frame):
    global _cancel_requested
    _cancel_requested=True

def check_cancel():
    if _cancel_requested or (_cancel_file is not None and _cancel_file.exists()):
        raise InterruptedError('Export cancelled')

def stop_child(child):
    if child.poll() is not None: return
    try: child.terminate()
    except ProcessLookupError: pass
    try: child.wait(timeout=2)
    except subprocess.TimeoutExpired:
        try: child.kill()
        except ProcessLookupError: pass
        child.wait()

def run_ffmpeg(args,folder):
    check_cancel()
    with (folder/'ffmpeg.log').open('wb') as log:
        child=subprocess.Popen(['ffmpeg',*args],cwd=folder,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=log)
        try:
            while True:
                check_cancel()
                try: code=child.wait(timeout=.1); break
                except subprocess.TimeoutExpired: continue
            check_cancel()
        finally:
            stop_child(child)
    if code:
        with (folder/'ffmpeg.log').open('rb') as log:
            log.seek(max(0,(folder/'ffmpeg.log').stat().st_size-3000))
            raise RuntimeError(log.read().decode(errors='replace') or 'FFmpeg failed')

def export_project(data,library):
    check_cancel()
    data=validate(data)
    if not data['clips']: raise ValueError('Add at least one clip')
    library=Path(library); storage.config_check(library); token=storage.read_config().get('library_id')
    signatures={}
    for c in data['clips']:
        p=Path(c['path'])
        if p.suffix.lower() not in ('.mp4','.mkv','.webm','.mov') or p.is_symlink() or p.resolve().parent!=library.resolve(): raise ValueError('Choose clips from the current library')
        signatures[p]=storage.signature(p)
    if data['music']:
        p=Path(data['music'])
        if p.suffix.lower() not in ('.mp3','.wav','.flac','.ogg','.m4a','.aac'): raise ValueError('Unsupported music file')
        signatures[p]=storage.signature(p)
    def check_sources():
        check_cancel()
        storage.check(library,token)
        for p,s in signatures.items():
            if storage.signature(p)!=s: raise ValueError('Source changed during export: '+p.name)
    with tempfile.TemporaryDirectory(prefix='director-',dir=storage.staging()) as tmp:
        folder=Path(tmp)
        for i,c in enumerate(data['clips']):
            check_sources()
            length,tracks,video=probe(c['path'])
            check_cancel()
            if not video or c['end']>length+.04 or tracks>16: raise ValueError('Invalid source duration or tracks')
            if c['title']: (folder/f'title-{i}.txt').write_text(c['title'],encoding='utf-8')
            print(f'PROGRESS {i}/{len(data["clips"])+1}',flush=True)
            run_ffmpeg(segment_args(c,tracks,data['aspect'],data['fps'],i),folder)
        check_sources()
        (folder/'segments.txt').write_text(''.join(f"file segment-{i:02}.mp4\n" for i in range(len(data['clips']))))
        print(f'PROGRESS {len(data["clips"])}/{len(data["clips"])+1}',flush=True)
        run_ffmpeg(join_args(data),folder)
        result=folder/'result.mp4'; actual,tracks,video=probe(result)
        check_cancel()
        if not video or not tracks or abs(actual-duration(data))>max(.5,duration(data)*.02): raise ValueError('Export validation failed')
        target=library/('director-'+uuid.uuid4().hex[:12]+'.mp4')
        try:
            check_sources(); storage.config_check(library); check_cancel()
            # Once atomic publication starts, finish it rather than interrupt a transfer.
            print('PUBLISHING',flush=True)
            storage.publish(result,target,token)
        except BaseException:
            if result.exists():
                recovered=storage.staging()/target.name; result.rename(recovered)
                print('RECOVERY '+str(recovered),flush=True)
            raise
        print('SAVED '+str(target),flush=True)

if __name__=='__main__':
    signal.signal(signal.SIGTERM,cancelled); signal.signal(signal.SIGINT,cancelled)
    try:
        if len(sys.argv) not in (3,4): raise ValueError('Expected project file, library and optional cancellation marker')
        if len(sys.argv)==4: _cancel_file=Path(sys.argv[3])
        try: os.nice(5)
        except OSError: pass
        check_cancel()
        export_project(load(sys.argv[1]),sys.argv[2])
    except InterruptedError:
        print('CANCELLED',flush=True); sys.exit(2)
    except Exception as exc:
        print(str(exc),file=sys.stderr,flush=True); sys.exit(1)
