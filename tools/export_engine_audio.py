#!/usr/bin/env python3
"""Export the game's Python engine mix as deterministic, cyclic mobile PCM."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import wave

os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')
import numpy as np

RATE = 48000
SECONDS = 4
SEED = 20261214


def load_game(source):
    spec = importlib.util.spec_from_file_location('raiderz_engine_source', source)
    game = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(game)
    game.SR = RATE
    return game


def render(game, throttle):
    # Shared noise and oscillator phases make neighboring profiles crossfade well.
    state = np.random.get_state()
    try:
        np.random.seed(SEED)
        samples = game.amb_loop(throttle / 10, L=SECONDS)
    finally:
        np.random.set_state(state)
    if len(samples) != RATE * SECONDS or not np.isfinite(samples).all():
        raise ValueError('Invalid engine waveform')
    if np.max(np.abs(samples)) >= 1:
        raise ValueError('Engine waveform clips; adjust the source mix before exporting')
    return (samples * 32767).astype('<i2')


def export(source, output):
    source, output = Path(source).resolve(), Path(output)
    game = load_game(source)
    output.mkdir(parents=True, exist_ok=True)
    try:
        commit = subprocess.check_output(['git', '-C', str(source.parent), 'log', '-1', '--format=%H', '--', source.name], text=True, stderr=subprocess.DEVNULL).strip()
    except subprocess.CalledProcessError:
        commit = None
    manifest = dict(sourceRepository='https://github.com/Old-Fart-Software/Raiderz', sourceFile=source.name,
                    sourceCommit=commit, sourceSHA256=hashlib.sha256(source.read_bytes()).hexdigest(),
                    generatorSHA256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    sampleRate=RATE, channels=1, bitsPerSample=16, frames=RATE * SECONDS,
                    seconds=SECONDS, seed=SEED, profiles=[])
    for throttle in range(11):
        samples = render(game, throttle)
        name = f'engine-{throttle}.wav'
        path = output / name
        with wave.open(str(path), 'wb') as wav:
            wav.setparams((1, 2, RATE, len(samples), 'NONE', 'not compressed'))
            wav.writeframes(samples.tobytes())
        manifest['profiles'].append(dict(throttle=throttle, file=name,
            sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            peak=round(float(np.max(np.abs(samples.astype(float)))) / 32767, 6),
            rms=round(float(np.sqrt(np.mean((samples.astype(float) / 32767) ** 2))), 6)))
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[1] / 'raiderz.py')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = export(args.source, args.output)
    print(f"Exported {len(result['profiles'])} engine profiles: {RATE} Hz, mono PCM16, {SECONDS}s")
