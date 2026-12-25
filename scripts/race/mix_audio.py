"""Prepare original race recordings for Unreal and the offline Quick Race.

Run with the folder containing the eight unedited WAVs as its argument.
Existing voice, radio, and gameplay files stay intact. Run import_audio.py
through the Unreal commandlet after preparing the new WAVs.
"""
import argparse
import base64
import json
from pathlib import Path
import subprocess
import tempfile
import wave

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
RATE = 48000
QUICK = ROOT / "site/public/quick"
WAV = ROOT / "world/race/audio"


def load(path, channels=1, filters="anull"):
    data = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", str(path), "-af", filters, "-ac", str(channels),
        "-ar", str(RATE), "-f", "f32le", "-",
    ])
    return np.frombuffer(data, "<f4").reshape(-1, channels).astype(float)


def loop(x, overlap):
    n = round(overlap * RATE)
    if len(x) < 3 * n:
        raise ValueError("Source too short for crossfade")
    angle = np.linspace(0, np.pi / 2, n)[:, None]
    return np.concatenate((x[n:-n], x[-n:] * np.cos(angle) + x[:n] * np.sin(angle)))


def level(x, rms):
    x = x - x.mean(axis=0)
    if x.std() < 1e-6:
        raise ValueError("Silent source")
    x = np.tanh(x * rms / x.std())
    return x * min(.91 / abs(x).max(), 1.)


def write(folder, name, samples):
    data = np.round(samples * 32767).astype("<i2").tobytes()
    path = folder / (name + ".wav")
    with wave.open(str(path), "wb") as out:
        out.setparams((samples.shape[1], 2, RATE, 0, "NONE", ""))
        out.writeframes(data)
    print(name, round(len(samples) / RATE, 2), "s", round(20 * np.log10(samples.std()), 1), "dB RMS")


def motor(take, times, frequencies, target):
    # De-ramp the recorded firing pulses before runtime pitch follows wheel speed.
    t = np.arange(round(times[0] * RATE), round(times[-1] * RATE))
    position = np.cumsum(np.interp(t / RATE, times, frequencies)) / target
    source = np.interp(np.arange(1, position[-1]), position, t)
    x = np.interp(source, np.arange(len(take)), take[:, 0])[:, None]
    return level(loop(x, .14), .155)


def prepare(src, dest):
    for name, source, cutoff in [
        ("Alley", "stone", 110), ("Surf", "coast", 85),
        ("Boulevard", "boulevard", 105), ("DryWind", "desert", 90),
    ]:
        x = load(src / (source + ".wav"), 2, f"highpass=f={cutoff}")
        write(dest, name, level(loop(x, 1.4), .092))
    x = load(src / "road.wav", 1, "highpass=f=155,lowpass=f=5100")
    write(dest, "Tarmac", level(loop(x[2*RATE:7*RATE], .47), .115))
    x = load(src / "drift.wav", 1, "highpass=f=560:p=2,highpass=f=480,lowpass=f=6800")
    write(dest, "Scrub", level(loop(x[int(5.10*RATE):int(6.23*RATE)], .24), .125))
    x = load(src / "boost.wav", 1, "highpass=f=58")
    x = x[max(0, np.argmax(abs(x[:, 0]) > .025) - 240):int(1.55*RATE)]
    x[-2400:] *= np.linspace(1, 0, 2400)[:, None]
    write(dest, "Turbo", level(x, .157))
    x = load(src / "intake.wav", 1, "highpass=f=56,lowpass=f=7800")
    for name, times, freq, rpm in [
        ("Idle", [.1, .42, .89, 1.2, 1.62], [40, 40, 43, 45, 48], 2600),
        ("Low", [2.51, 3.14, 3.6, 4.12], [82, 84, 80, 82], 5200),
        ("Mid", [4.55, 4.875, 5.125, 5.375, 5.625, 5.875, 6.02], [91, 99, 106, 113, 118, 124, 126], 8400),
        ("High", [7.04, 7.375, 7.625, 7.91], [179, 184, 187, 189], 11800),
    ]:
        write(dest, "Motor_" + name, motor(x, times, freq, rpm / 60))


def quick_bank(folder):
    # Inline compressed clips in a local script so file:// WKWebView needs no fetch.
    bank = {}
    winners = sorted(p.stem for p in WAV.glob("V_*_Win.wav"))
    for n in ("Motor_Idle", "Motor_Low", "Motor_Mid", "Motor_High", "Tarmac", "Turbo",
              "Scrub", "DryWind", "Surf", "Boulevard", "Alley", "Crowd", "Beep", "Go",
              "Gold", "Bump", "Slap", "Shield", "Click", "Tick", "Finish", "Bell",
              "Music_Balagan", *winners):
        p = folder / (n + ".wav")
        if not p.is_file():
            p = WAV / p.name
        # Seekable output keeps gapless playback metadata (MP3 encoder delay).
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "clip.mp3"
            # A full 16-bar phrase of the 132 BPM station, with a short overlap.
            if n == "Music_Balagan":
                track = load(p, 2)[:round(RATE * (64*60/132 + .04))]
                write(Path(tmp), n, loop(track, .04))
                p = Path(tmp) / p.name
            subprocess.run([
                "ffmpeg", "-v", "error", "-i", str(p), "-t", "6" if n == "Crowd" else "30",
                "-ac", "1", "-ar", "24000", "-codec:a", "libmp3lame", "-b:a", "48k" if n in winners else "64k",
                str(target),
            ], check=True)
            bank[n] = base64.b64encode(target.read_bytes()).decode("ascii")
    output = QUICK / "race-bank.js"
    data = "window.raceBank=" + json.dumps(bank, separators=(",", ":")) + ";\n"
    size = len(data) + sum(f.stat().st_size for f in QUICK.rglob("*") if f.is_file() and f != output)
    if size >= 2_000_000:
        raise ValueError(f"Quick assets exceed budget: {size}")
    output.write_text(data)
    print("Quick bundle", size, "bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--out", type=Path, default=WAV)
    parser.add_argument("--quick", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    prepare(args.source, args.out)
    if args.quick:
        quick_bank(args.out)
