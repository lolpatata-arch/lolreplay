import unittest
from unittest.mock import patch
from pathlib import Path
import tempfile
import lolreplay_mic as m

class MicTests(unittest.TestCase):
    def setUp(self):
        self.cfg={'microphone':True,'audio_mode':'auto','mic_filter':'gentle'}

    def test_opt_in_and_mixed(self):
        self.assertFalse(m.enabled({}))
        self.assertTrue(m.enabled(self.cfg))
        self.assertFalse(m.enabled(dict(self.cfg,audio_mode='mixed')))
        self.assertFalse(m.enabled(dict(self.cfg,microphone=False)))

    def test_validation(self):
        for bad in ({'mic_threshold_db':True},{'mic_threshold_db':-90},{'mic_keep_raw':1},{'mic_filter':'invalid'}):
            with self.assertRaises(ValueError): m.validate(bad)

    def test_only_mic_reencoded(self):
        args=m.ffmpeg_args('in.mp4','out.mp4',2,self.cfg)
        self.assertIn('-filter:a:2',args)
        self.assertIn('-c:a:2',args)
        self.assertEqual(args[args.index('-c')+1],'copy')
        self.assertNotIn('-filter:a:0',args)
        self.assertIn('agate=',m.filter_chain(self.cfg))

    def test_unknown_layout_preserves_source(self):
        with tempfile.TemporaryDirectory() as d:
            source=Path(d)/'clip.mp4'; source.write_bytes(b'original')
            with patch.object(m,'probe',return_value=[{'codec_type':'audio'}]):
                with self.assertRaises(ValueError): m.process_clip(source,self.cfg,2)
            self.assertEqual(source.read_bytes(),b'original')

    def test_native_rnnoise_voice_detection(self):
        cfg=dict(self.cfg,mic_filter='rnnoise',mic_vad=87,mic_grace_ms=220,mic_lookback_ms=60)
        chain=m.filter_chain(cfg)
        self.assertIn('sample_rates=48000:channel_layouts=mono',chain)
        self.assertIn('noise_suppressor_mono',chain)
        self.assertIn('c0=87|c1=220|c2=60|c3=0|c4=0',chain)
        self.assertIn('latency=1',chain)
        self.assertNotIn('agate=',chain)
        for key,value in [('mic_vad',100),('mic_grace_ms',-1),('mic_lookback_ms',201)]:
            with self.assertRaises(ValueError): m.validate(dict(cfg,**{key:value}))

    def test_missing_native_plugin_is_explicit(self):
        cfg=dict(self.cfg,mic_filter='rnnoise')
        with tempfile.TemporaryDirectory() as d:
            with patch.object(m,'PLUGIN',Path(d)/'missing.so'):
                with self.assertRaisesRegex(RuntimeError,'noise-suppression-for-voice'):
                    m.prepare_model(cfg,Path(d))

    def test_native_rnnoise_preflight_when_available(self):
        if not m.PLUGIN.is_file(): self.skipTest('System RNNoise LADSPA plugin not installed')
        with tempfile.TemporaryDirectory() as d:
            m.prepare_model(dict(self.cfg,mic_filter='rnnoise'),Path(d))
