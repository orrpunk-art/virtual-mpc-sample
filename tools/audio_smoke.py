# /// script
# requires-python = ">=3.10"
# dependencies = ["websockets>=14,<17"]
# ///
"""Check the guest ALSA playback path through the bridge and QEMU PCM WebSocket."""
import argparse
import math
from array import array
from pathlib import Path
import shlex
from struct import pack
import subprocess
import sys
import time
import wave


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lab

RATE = 44100
FRAMES = 2 * RATE


def reference_tones():
    """Two distinct stereo sweeps with short fades to avoid clicks at either end."""
    frames = bytearray()
    for i in range(FRAMES):
        t = i / RATE
        level = 8000 * min(1, i / 441, (FRAMES - 1 - i) / 441)
        left = int(level * math.sin(math.tau * (220 * t + 35 * t * t)))
        right = int(level * math.sin(math.tau * (330 * t + 50 * t * t)))
        frames.extend(pack("<hh", left, right))
    return bytes(frames)


def compare(raw, captured):
    samples = array("h")
    samples.frombytes(raw)
    if sys.byteorder != "little":
        samples.byteswap()
    # The bridge converts signed PCM to float and back with a 32767 output scale.
    expected = b"".join(pack("<h", int(x / 32768 * 32767)) for x in samples)
    if max(map(abs, samples)) < 100 or samples[::2] == samples[1::2]:
        raise ValueError("choose a non-silent excerpt with distinct stereo channels")
    if captured.find(expected) >= 0:
        return
    swapped = bytearray(expected)
    swapped[0::4], swapped[2::4] = expected[2::4], expected[0::4]
    swapped[1::4], swapped[3::4] = expected[3::4], expected[1::4]
    if captured.find(swapped) >= 0:
        raise ValueError("left and right channels swapped")
    if not any(captured):
        raise ValueError("host capture was silent or empty")
    # Compare positions of distinctive stereo windows near both ends.
    window = 256 * 4
    if len(expected) >= 2 * window:
        start = captured.find(expected[:window])
        end = captured.find(expected[-window:])
        if start >= 0 and end > start:
            delta = (end - start + window - len(expected)) // 4
            if delta:
                raise ValueError(f"capture has {abs(delta)} net {'missing' if delta < 0 else 'extra'} "
                                 "stereo frames between matching start and end windows")
    raise ValueError("excerpt did not match all stereo frames in order (lost, inserted or altered audio)")


def main():
    from websockets.sync.client import connect

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--start", type=float, default=0)
    parser.add_argument("--ssh-port", type=int, default=lab.PORTS["ssh"])
    parser.add_argument("--pcm-port", type=int, default=lab.PORTS["pcm"])
    parser.add_argument("--guest-aplay", default="aplay")
    parser.add_argument("--capture", type=Path)
    args = parser.parse_args()
    if args.source:
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-ss", str(args.start), "-i", str(args.source),
                                       "-t", "2", "-ar", str(RATE), "-ac", "2", "-f", "s16le", "-"])
    else:
        raw = reference_tones()
    if len(raw) != FRAMES * 4:
        parser.error("source must contain two seconds of audio at the selected start")
    lab.PORTS["ssh"] = args.ssh_port
    player = shlex.quote(args.guest_aplay)
    lab.guest(f'command -v {player} >/dev/null || {{ echo "guest aplay missing" >&2; exit 1; }}')
    lab.guest('grep -qx closed /proc/asound/Loopback/pcm0p/sub0/status || '
              '{ echo "guest playback device is busy; use an idle test VM" >&2; exit 1; }')
    remote = shlex.quote(lab.guest("mktemp /tmp/mpclab-audio.XXXXXX").decode().strip())
    captured = bytearray()
    try:
        # Silence gives the bridge time to attach and flush its last partial chunk.
        lab.guest(f"cat > {remote}", data=bytes(RATE * 4 * 2) + raw + bytes(RATE * 4))
        with connect(f"ws://{lab.HOST}:{args.pcm_port}", subprotocols=["binary"], compression=None,
                     open_timeout=5, close_timeout=1) as stream:
            command = f"{player} -q -D hw:Loopback,0,0 -t raw -f S16_LE -r {RATE} -c 2 {remote}"
            with subprocess.Popen(["ssh", *lab.ssh_base(), "root@" + lab.HOST, command]) as playback:
                deadline = time.monotonic() + 20
                try:
                    while time.monotonic() < deadline:
                        if playback.poll() is not None:
                            deadline = min(deadline, time.monotonic() + 0.5)
                        try:
                            captured.extend(stream.recv(timeout=0.3))
                        except TimeoutError:
                            if playback.poll() is not None:
                                break
                    playback.wait(timeout=1)
                    if playback.returncode:
                        raise RuntimeError(f"guest playback exited {playback.returncode}")
                finally:
                    if playback.poll() is None:
                        playback.kill()
    finally:
        lab.guest(f"rm -f {remote}")
    if args.capture:
        with wave.open(str(args.capture), "wb") as wav:
            wav.setparams((2, 2, RATE, 0, "NONE", "not compressed"))
            wav.writeframes(captured)
    compare(raw, captured)
    print(f"PASS: {FRAMES} consecutive stereo frames matched the reference in channel order")


if __name__ == "__main__":
    main()
