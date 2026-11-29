"""Regression for silent first tracks and preservation of the original media."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from lolreplay_mix_preview import mix_args

class MixPreviewTests(unittest.TestCase):
    def test_args_preserve_video_and_tracks(self):
        args=mix_args('/tmp/input.mp4','/tmp/mix.mkv',6)
        graph=args[args.index('-filter_complex')+1]
        self.assertIn('amix=inputs=6',graph)
        self.assertIn('alimiter',graph)
        self.assertIn('0:v:0',args)
        self.assertIn('0:a',args)
        self.assertEqual(args[args.index('-c')+1],'copy')
        self.assertEqual(args[args.index('-c:a:0')+1],'aac')
        for count in (0,1,17,True):
            with self.assertRaises(ValueError): mix_args('a','b',count)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg required')
    def test_silent_first_track(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); original=root/'source.mp4'; mixed=root/'mix.mkv'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=black:s=160x90:r=25:d=1','-f','lavfi','-i','anullsrc=r=48000:cl=stereo','-f','lavfi','-i','sine=frequency=440:duration=1','-map','0:v','-map','1:a','-map','2:a','-c:v','libx264','-threads','1','-c:a','aac','-t','1',str(original)],check=True,timeout=20)
            before=hashlib.sha256(original.read_bytes()).digest()
            subprocess.run(['ffmpeg',*mix_args(original,mixed,2)],check=True,timeout=20)
            result=subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(mixed)],text=True,timeout=10)
            streams=json.loads(result)['streams']; audio=[s for s in streams if s['codec_type']=='audio']
            self.assertEqual(len(audio),3)
            self.assertEqual(audio[0]['disposition']['default'],1)
            self.assertTrue(all(not s['disposition']['default'] for s in audio[1:]))
            self.assertEqual(next(s for s in streams if s['codec_type']=='video')['codec_name'],'h264')
            result=subprocess.run(['ffmpeg','-nostdin','-i',str(mixed),'-map','0:a:0','-af','volumedetect','-f','null','-'],capture_output=True,text=True,check=True,timeout=10)
            import re
            match=re.search(r'max_volume: (-?[0-9.]+)',result.stderr)
            self.assertIsNotNone(match); self.assertGreater(float(match.group(1)),-40)
            self.assertEqual(hashlib.sha256(original.read_bytes()).digest(),before)

if __name__=='__main__': unittest.main()
