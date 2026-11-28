"""Director model and short real FFmpeg render regression."""
import ast
import copy
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import lolreplay_director as d
from lolreplay_export import probe
ROOT=Path(__file__).resolve().parent

def sample(path='/tmp/clip.mp4'):
    return {'path':path,'start':0,'end':.6,'volume':70,'fade':.1,'zoom':1.2,'title':'','tracks':[100]}

class DirectorTests(unittest.TestCase):
    def test_history_project_roundtrip(self):
        h=d.History(); data=d.empty(); data['clips']=[sample()]
        h.commit(data); self.assertAlmostEqual(d.duration(h.value),.6)
        data['clips'][0]['title']='literal %: title'; h.commit(data)
        h.undo(); self.assertEqual(h.value['clips'][0]['title'],''); h.redo()
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'project.json'; d.save(p,h.value)
            self.assertEqual(d.load(p),h.value)
        h.undo(); new=copy.deepcopy(h.value); new['fps']=30; h.commit(new); self.assertFalse(h.future)

    def test_reject_invalid(self):
        for field,value in [('start',float('nan')),('end',.01),('path','https://example.com/video'),('zoom',4),('tracks',[101]),('title','line\nbreak')]:
            data=d.empty(); clip=sample(); clip[field]=value; data['clips']=[clip]
            with self.assertRaises(ValueError): d.validate(data)
        data=d.empty(); data['clips']=[sample()]*13
        with self.assertRaises(ValueError): d.validate(data)

    def test_arguments(self):
        c=sample(); c['title']="a:b, 'literal' %"
        args=d.segment_args(c,2,'landscape',30,1)
        graph=args[args.index('-filter_complex')+1]
        self.assertIn('textfile=title-1.txt:expansion=none',graph)
        self.assertNotIn(c['title'],graph)
        self.assertIn('amix=inputs=2',graph)
        self.assertIn('afade=t=out',graph)
        self.assertIn('anullsrc',d.segment_args(c,0,'square',30,1)[d.segment_args(c,0,'square',30,1).index('-filter_complex')+1])
        self.assertIn('file,pipe',args)

    def test_manifest_and_syntax(self):
        import install
        for filename in ('lolreplay_director.py','lolreplay_director_ui.py'):
            self.assertIn(filename,install.PROGRAM_FILES)
            ast.parse((ROOT/filename).read_text())
        self.assertIn('self.open_director',(ROOT/'lolreplay-ui').read_text())

    def test_cancel_before_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp); marker=folder/'cancel'; marker.touch()
            with patch.object(d,'_cancel_file',marker),patch.object(d,'_cancel_requested',False),patch.object(d.subprocess,'Popen') as start:
                with self.assertRaises(InterruptedError): d.run_ffmpeg([],folder)
                start.assert_not_called()

    def test_cancel_running_child(self):
        import sys
        import threading
        import time
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp); marker=folder/'cancel'
            child=subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)'])
            timer=threading.Timer(.2,marker.touch); timer.start()
            try:
                start=time.monotonic()
                with patch.object(d,'_cancel_file',marker),patch.object(d,'_cancel_requested',False),patch.object(d.subprocess,'Popen',return_value=child):
                    with self.assertRaises(InterruptedError): d.run_ffmpeg([],folder)
                self.assertIsNotNone(child.poll())
                self.assertLess(time.monotonic()-start,5)
            finally:
                timer.cancel(); timer.join()
                if child.poll() is None: child.kill(); child.wait()

    def test_visual_editor_auto_apply(self):
        import importlib.util
        import os
        import sys
        if importlib.util.find_spec('PySide6') is None: self.skipTest('Qt unavailable')
        script = """
from pathlib import Path
from PySide6.QtWidgets import QApplication,QWidget
import lolreplay_director_ui as ui
import lolreplay_director as model
ui.QMediaPlayer=None
app=QApplication([])
window=QWidget(); window.out=Path('/tmp'); window.snapshot=[]; window.thumbs={}
d=ui.Director(window)
data=model.empty()
data['clips']=[{'path':'/tmp/a.mp4','start':0,'end':2,'tracks':[100]}, {'path':'/tmp/b.mp4','start':0,'end':3,'tracks':[100]}]
d.media_info={'/tmp/a.mp4':(2,1,True),'/tmp/b.mp4':(3,1,True)}
d.history.commit(data); d.refresh(0)
d.volume.setValue(55)
assert d.history.value['clips'][0]['volume']==55
d.start_slider.setValue(500)
assert d.history.value['clips'][0]['start']==.5
d.move(1)
assert d.history.value['clips'][1]['path']=='/tmp/a.mp4'
d.undo()
assert d.history.value['clips'][0]['path']=='/tmp/a.mp4'
d.list.setCurrentRow(0)
d.title.setText('New title'); d.flush_edits()
assert d.history.value['clips'][0]['title']=='New title'
d.saved=d.data(); d.reject()
"""
        result=subprocess.run([sys.executable,'-c',script],cwd=ROOT,env={**os.environ,'QT_QPA_PLATFORM':'offscreen'},capture_output=True,text=True,timeout=25)
        self.assertEqual(result.returncode,0,result.stdout+'\n'+result.stderr)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg required')
    def test_render_two_segments(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            for name,with_audio in [('a.mp4',True),('b.mp4',False)]:
                args=['ffmpeg','-v','error','-y','-f','lavfi','-i','color=c=red:s=160x90:r=30:d=1']
                if with_audio: args+=['-f','lavfi','-i','sine=frequency=440:duration=1','-c:a','aac']
                args+=['-c:v','libx264','-pix_fmt','yuv420p','-threads','1','-t','1',str(folder/name)]
                subprocess.run(args,check=True,timeout=20)
            data=d.empty(); data['fps']=30; data['clips']=[sample(str(folder/'a.mp4')),sample(str(folder/'b.mp4'))]
            with patch.dict(d.SIZES,{'landscape':(160,90)}):
                for i,c in enumerate(data['clips']):
                    _,tracks,_=probe(c['path'])
                    subprocess.run(['ffmpeg',*d.segment_args(c,tracks,'landscape',30,i)],cwd=folder,check=True,timeout=30)
                (folder/'segments.txt').write_text('file segment-00.mp4\nfile segment-01.mp4\n')
                subprocess.run(['ffmpeg',*d.join_args(data)],cwd=folder,check=True,timeout=30)
            length,tracks,video=probe(folder/'result.mp4')
            self.assertTrue(video); self.assertEqual(tracks,1); self.assertAlmostEqual(length,1.2,delta=.25)

if __name__=='__main__': unittest.main()
