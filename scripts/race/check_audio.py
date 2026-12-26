"""Read-only full asset check after mixing and importing. Requires NumPy and FFmpeg.

Run .venv/bin/python scripts/race/check_audio.py in the full checkout.
Public checkouts intentionally omit the recordings, bank and Unreal packages.
"""
import base64
import json
from pathlib import Path
import subprocess
import tempfile
import wave

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
QUICK = ROOT / "site/public/quick"
RACE = ROOT / "world/race"
CONTENT = ROOT / "unreal/Content/Race"
DRIVERS = "Savta Shuki Avi Motti Gila Dudu Noga Kobi Simcha".split()
WINNERS = {f"V_{driver}_Win" for driver in DRIVERS}
BANK = WINNERS | set("""
Motor_Idle Motor_Low Motor_Mid Motor_High Tarmac Turbo Scrub DryWind Surf
Boulevard Alley Crowd Beep Go Gold Bump Slap Shield Click Tick Finish Bell Music_Balagan
""".split())
FULL = BANK | set("""
Bean Bonk Boost Cough Engine_High Engine_Idle Engine_Low Engine_Mid Full Horn
Music_Finish Music_Menu Music_Pure NaNach_Bridge NaNach_Burst NaNach_Gift
NaNach_NoDespair NaNach_Savta NaNach_Smile NaNach_Song NaNach_Traffic Pickup
Rattle Rumble Sea ShieldPop Shower Sizzle Skid Splat Squash Throw Whistle Wind
""".split()) | {f"NaNach_Sea_{i}" for i in range(8)} | {f"NaNach_Word_{i}" for i in range(5)} | {
    f"V_{driver}_{kind}" for driver in DRIVERS for kind in ("Start", "Hit", "Ouch")
}


def source(path, rate):
    with wave.open(str(path), "rb") as wav:
        channels, width, hz, frames = wav.getparams()[:4]
        raw = wav.readframes(frames)
    if (width != 2 or hz != rate or channels not in (1, 2)
            or len(raw) != frames * channels * width or not frames):
        raise ValueError(f"{path.name}: invalid PCM format or truncated data")
    return np.frombuffer(raw, "<i2").reshape(-1, channels).astype(np.float32) / 32768


def signal(name, samples):
    if not np.isfinite(samples).all() or np.any(samples.std(axis=0) < 1e-5):
        raise ValueError(f"{name}: invalid or silent channel")
    peak = np.abs(samples).max()
    if peak >= 32767 / 32768:
        count = np.count_nonzero(np.abs(samples) >= 32767 / 32768)
        print(f"{name}: {count} samples at or beyond full scale")
    return peak


def compare(name, encoded, pcm):
    # Force MP3 input and decode to float so overshoots remain measurable.
    # Give FFmpeg seekable input for gapless length metadata, without a named file.
    with tempfile.TemporaryFile() as stream:
        stream.write(base64.b64decode(encoded, validate=True))
        stream.seek(0)
        data = subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-f", "mp3", "-i", "/dev/fd/0",
            "-f", "f32le", "pipe:1",
        ], stdin=stream, stdout=subprocess.PIPE, check=True, timeout=15)
    clip = np.frombuffer(data.stdout, "<f4")
    # The music crossfade removes the first 40 ms and replaces the final 40 ms.
    duration = min(len(pcm) / 48000, 6 if name == "Crowd" else 30)
    start = 0
    if name == "Music_Balagan":
        duration = 64 * 60 / 132
        start = round(.04 * 48000)
    # Report excess encoder padding separately. Never accept shortened audio.
    extra = len(clip) - round(duration * 24000)
    if extra > 1:
        print(f"{name}: {extra} extra decoded samples ({extra / 24:.3f} ms)")
    if extra < -1 or extra >= 576:
        raise ValueError(f"{name}: expected {duration:.3f}s, decoded {len(clip)/24000:.3f}s")
    peak = signal(name + ".mp3", clip)
    # Compare time-aligned waveforms, allowing for downmix and lossy encoding.
    ref = pcm[start:start + round(duration * 48000):2].mean(axis=1)
    n = min(len(clip), len(ref))
    similarity = np.corrcoef(ref[:n], clip[:n])[0, 1]
    if not similarity > .75:
        raise ValueError(f"{name}: wrong or damaged recording (correlation {similarity:.3f})")
    return peak, similarity


def main():
    script = (QUICK / "race-bank.js").read_text().strip()
    if not script.startswith("window.raceBank=") or not script.endswith(";"):
        raise ValueError("Unexpected race-bank.js wrapper")
    bank = json.loads(script[len("window.raceBank="):-1])
    paths = {p.stem: p for p in (RACE / "audio").glob("*.wav")}
    if FULL - paths.keys():
        raise ValueError(f"Missing WAVs: {sorted(FULL - paths.keys())}")
    winners = {n for n in paths if n.startswith("V_") and n.endswith("_Win")}
    if (BANK | winners) != bank.keys():
        raise ValueError(f"Unexpected or missing bank keys: {sorted((BANK | winners) ^ bank.keys())}")
    size = sum(p.stat().st_size for p in QUICK.rglob("*") if p.is_file())
    if size >= 2_000_000:
        raise ValueError(f"Quick assets exceed budget: {size}")
    paths["Uman_Niggun"] = RACE / "uman/audio/Uman_Niggun.wav"
    peaks, clips, lengths = [], [], {}
    for name, path in sorted(paths.items()):
        uman = name == "Uman_Niggun"
        package = CONTENT / ("Uman" if uman else "Audio") / (name + ".uasset")
        with package.open("rb") as file:
            if file.read(4) != bytes.fromhex("c1832a9e"):
                raise ValueError(f"{package}: invalid Unreal package header")
        rate = 24000 if uman else 48000
        pcm = source(path, rate)
        lengths[name] = len(pcm) / rate
        peaks.append(signal(path.name, pcm))
        if name in bank:
            clips.append(compare(name, bank[name], pcm))
    for prefix in ("Motor_", "V_", "Music_", "NaNach_", "Uman_", ""):
        times = [t for key, t in lengths.items() if key.startswith(prefix)]
        print(f"{prefix or 'All'} {len(times)} WAVs, {min(times):.3f} to {max(times):.3f}s")
    print(f"{len(paths)} Unreal headers, {len(clips)} MP3s, {size:,} Quick bytes")
    print(f"Peak WAV {max(peaks):.4f}, MP3 {max(p for p, _ in clips):.4f}, "
          f"minimum source correlation {min(c for _, c in clips):.3f}")


if __name__ == "__main__":
    main()
