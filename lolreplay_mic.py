"""Opt-in microphone-only clip processing. Never modify desktop audio."""
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import uuid

PROFILES = ('off', 'gentle', 'balanced', 'rnnoise')
PLUGIN = Path('/usr/lib/ladspa/librnnoise_ladspa.so')

def validate(cfg):
    profile=cfg.get('mic_filter','off')
    if profile not in PROFILES: raise ValueError('Invalid microphone filter')
    threshold=cfg.get('mic_threshold_db',-45)
    if type(threshold) is not int or not -65<=threshold<=-25: raise ValueError('Microphone threshold must be -65 to -25 dB')
    if type(cfg.get('mic_keep_raw',False)) is not bool: raise ValueError('Invalid original clip preference')
    for key,default,low,high in [('mic_vad',85,0,99),('mic_grace_ms',180,0,1000),('mic_lookback_ms',60,0,200)]:
        value=cfg.get(key,default)
        if type(value) is not int or not low<=value<=high:
            raise ValueError(f'Invalid {key}: expected {low}–{high}')
    model=cfg.get('mic_model','')
    if not isinstance(model,str) or '\x00' in model: raise ValueError('Invalid RNNoise model path')
    return cfg

def enabled(cfg):
    return cfg.get('microphone',False) and cfg.get('mic_filter','off')!='off' and cfg.get('audio_mode','mixed')!='mixed'

def filter_chain(cfg):
    validate(cfg)
    profile=cfg.get('mic_filter','off')
    if profile=='off': return 'anull'
    if profile=='rnnoise' and not cfg.get('mic_model'):
        controls=f"c0={cfg.get('mic_vad',85)}|c1={cfg.get('mic_grace_ms',180)}|c2={cfg.get('mic_lookback_ms',60)}|c3=0|c4=0"
        return f'aformat=sample_rates=48000:channel_layouts=mono,highpass=f=80,ladspa=file={PLUGIN}:plugin=noise_suppressor_mono:controls={controls}:latency=1'
    threshold=10**(cfg.get('mic_threshold_db',-45)/20)
    denoise={'gentle':'afftdn=nr=6:nf=-50','balanced':'afftdn=nr=12:nf=-50','rnnoise':'arnndn=m=model.rnnn:mix=0.85'}[profile]
    return f'highpass=f=80,{denoise},agate=threshold={threshold:.8f}:ratio=2:range=0.125:attack=5:release=250'

def prepare_model(cfg,work):
    if cfg.get('mic_filter')=='rnnoise' and not cfg.get('mic_model'):
        if not PLUGIN.is_file():
            raise RuntimeError('RNNoise plugin missing: install noise-suppression-for-voice (Arch)')
        p=subprocess.run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i','anullsrc=r=48000:cl=mono','-t','0.5','-af',filter_chain(cfg),'-f','null','-'],capture_output=True,text=True,timeout=10)
        if p.returncode: raise RuntimeError('RNNoise unavailable: '+p.stderr[-500:])
    elif cfg.get('mic_filter')=='rnnoise':
        model=Path(cfg.get('mic_model','')).expanduser().resolve(strict=True)
        if not model.is_file() or not 0<model.stat().st_size<=32*1024*1024:
            raise ValueError('Choose a valid local FFmpeg RNNoise model')
        shutil.copyfile(model,work/'model.rnnn')

def probe(path):
    p=subprocess.run(['ffprobe','-v','error','-show_streams','-of','json',str(path)],capture_output=True,text=True,check=True,timeout=10)
    return json.loads(p.stdout)['streams']

def audio_tracks(streams):
    return [s for s in streams if s.get('codec_type')=='audio']

def ffmpeg_args(source,dest,index,cfg):
    return ['ffmpeg','-nostdin','-v','error','-n','-i',str(source),'-map','0','-map_metadata','0',
            '-c','copy',f'-filter:a:{index}',filter_chain(cfg),f'-c:a:{index}','aac',f'-b:a:{index}','192k',
            f'-metadata:s:a:{index}','title=Microphone (filtered)',str(dest)]

def process_clip(source,cfg,expected_tracks):
    """Fail closed on unexpected layout. Return optional path of unmodified copy."""
    if not enabled(cfg): return None
    source=Path(source).resolve(strict=True)
    if type(expected_tracks) is not int or not 2<=expected_tracks<=10:
        raise ValueError('Microphone track layout unavailable; restart replay')
    before=probe(source)
    if len(audio_tracks(before))!=expected_tracks:
        raise ValueError('Unexpected audio track count; keeping original clip')
    identity=source.stat()
    raw=None
    with tempfile.TemporaryDirectory(prefix='.lolreplay-mic-',dir=source.parent) as temp:
        work=Path(temp); dest=work/'clean.mp4'
        prepare_model(cfg,work)
        args=ffmpeg_args(source,dest,expected_tracks-1,cfg)
        if shutil.which('nice'): args=['nice','-n','10',*args]
        p=subprocess.run(args,cwd=work,capture_output=True,text=True,timeout=65)
        if p.returncode: raise RuntimeError('Microphone filtering failed: '+p.stderr[-500:])
        after=probe(dest)
        if len(before)!=len(after) or [s.get('codec_type') for s in before]!=[s.get('codec_type') for s in after]:
            raise RuntimeError('Filtered clip stream layout changed')
        mic=audio_tracks(before)[-1]['index']
        for original,result in zip(before,after):
            if original['index']!=mic and original.get('codec_name')!=result.get('codec_name'):
                raise RuntimeError('Unrelated stream codec changed')
        current=source.stat()
        if (identity.st_dev,identity.st_ino,identity.st_size,identity.st_mtime_ns)!=(current.st_dev,current.st_ino,current.st_size,current.st_mtime_ns):
            raise RuntimeError('Original clip changed during processing')
        if not dest.stat().st_size: raise RuntimeError('Empty filtered clip')
        if cfg.get('mic_keep_raw',False):
            raw=source.with_name(source.stem+'-raw-'+uuid.uuid4().hex[:8]+source.suffix)
            os.link(source,raw)
        try:
            os.replace(dest,source)
        except OSError:
            if raw is not None: raw.unlink(missing_ok=True)
            raise
    return raw

def preview(source,cfg):
    """Record five seconds on explicit request; play raw then filtered locally."""
    validate(cfg)
    if not shutil.which('paplay'): raise RuntimeError('Preview requires paplay')
    with tempfile.TemporaryDirectory(prefix='lolreplay-mic-preview-') as temp:
        work=Path(temp); raw=work/'raw.wav'; filtered=work/'filtered.wav'
        prepare_model(cfg,work)
        subprocess.run(['ffmpeg','-nostdin','-v','error','-f','pulse','-i',source,'-t','5','-ar','48000',str(raw)],check=True,timeout=10)
        subprocess.run(['ffmpeg','-nostdin','-v','error','-i',str(raw),'-af',filter_chain(cfg),str(filtered)],cwd=work,check=True,timeout=10)
        print('A: original microphone',flush=True)
        subprocess.run(['paplay',str(raw)],check=True,timeout=9)
        print('B: filtered microphone ('+cfg.get('mic_filter','off')+')',flush=True)
        subprocess.run(['paplay',str(filtered)],check=True,timeout=9)
