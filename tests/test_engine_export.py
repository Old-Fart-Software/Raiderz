import importlib.util
from pathlib import Path
import tempfile
import unittest
import wave
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('engine_export', ROOT / 'tools/export_engine_audio.py')
exporter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exporter)


class EngineExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game = exporter.load_game(ROOT / 'raiderz.py')

    def test_pcm_is_the_python_mix_at_every_throttle(self):
        for throttle in range(11):
            with self.subTest(throttle=throttle):
                samples = exporter.render(self.game, throttle)
                np.random.seed(exporter.SEED)
                expected = (self.game.amb_loop(throttle / 10, L=4) * 32767).astype('<i2')
                np.testing.assert_array_equal(samples, expected)
                self.assertEqual(len(samples), 192000)
                self.assertLess(np.max(np.abs(samples.astype(int))), 32767)

    def test_export_is_reproducible_and_does_not_reset_callers_rng(self):
        np.random.seed(7); state = np.random.get_state()
        first = exporter.render(self.game, 3)
        next_value = np.random.random()
        np.random.set_state(state)
        self.assertEqual(next_value, np.random.random())
        np.testing.assert_array_equal(first, exporter.render(self.game, 3))

    def test_wave_bank_has_all_profiles_and_no_special_loop_edge(self):
        with tempfile.TemporaryDirectory() as output:
            manifest = exporter.export(ROOT / 'raiderz.py', output)
            self.assertEqual(len(manifest['profiles']), 11)
            for item in manifest['profiles']:
                with wave.open(str(Path(output) / item['file']), 'rb') as wav:
                    self.assertEqual((wav.getnchannels(), wav.getsampwidth(), wav.getframerate(), wav.getnframes()), (1, 2, 48000, 192000))
                    data = np.frombuffer(wav.readframes(wav.getnframes()), '<i2').astype(float)
                # Circular filtering makes the boundary an ordinary adjacent pair,
                # rather than a reset to zero or a fade-to-silence on each loop.
                edge = abs(data[-1] - data[0])
                self.assertLess(edge, np.max(np.abs(np.diff(data))))
                self.assertGreater(item['rms'], .02)
