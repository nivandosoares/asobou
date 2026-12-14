#!/usr/bin/env python3
"""Exercise the packaged catalog, JVM, framebuffer, input, RMS, and MIDI."""
import argparse
from array import array
import errno
import fcntl
import os
from pathlib import Path
import select
import pty
import struct
import subprocess
import sys
import tempfile
import termios
import time


def frame(stream):
    pixels = bytearray()
    while len(pixels) < 16 * 16 * 3:
        if not select.select([stream], [], [], 10)[0]:
            raise AssertionError("Timed out waiting for a frame")
        chunk = os.read(stream.fileno(), 16 * 16 * 3 - len(pixels))
        if not chunk:
            raise AssertionError("The runtime exited before emitting a frame")
        pixels.extend(chunk)
    return pixels


def launch(runtime, game, save, expected):
    command = ["java", "-Djava.awt.headless=true", "-jar", runtime, game, "16", "16", save]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as player:
        try:
            assert frame(player.stdout) == expected * (16 * 16)
            player.stdin.write(struct.pack(">Bii", 1, -5, 0))
            player.stdin.flush()
            assert frame(player.stdout) == bytes((127, 0, 0)) * (16 * 16)
            player.stdin.close()
            assert player.wait(timeout=10) == 0
        finally:
            if player.poll() is None:
                player.kill()


def check_frontend(launcher, game, root, mode, reply, expected, *,
                   extra_env=None, fire_result=None):
    """Run the installed CLI against a kernel PTY without a terminal window."""
    master, slave = pty.openpty()
    env = dict(os.environ, XDG_DATA_HOME=str(root.resolve()))
    env.update(extra_env or {})
    env.pop("DISPLAY", None)
    env.pop("WAYLAND_DISPLAY", None)
    try:
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
        with subprocess.Popen([launcher, "--size", "16x16", "--renderer", mode, game],
                              stdin=slave, stdout=slave, stderr=slave, env=env) as player:
            try:
                output = bytearray()
                deadline = time.monotonic() + 12

                def await_bytes(marker):
                    while marker not in output:
                        remaining = deadline - time.monotonic()
                        if remaining <= 0 or not select.select([master], [], [], remaining)[0]:
                            raise AssertionError(f"Missing {marker!r}: {output[:300]!r}")
                        try:
                            output.extend(os.read(master, 65536))
                        except OSError as error:
                            if error.errno != errno.EIO:
                                raise
                            raise AssertionError(f"Player exited: {output[:300]!r}") from error

                if reply is not None:
                    await_bytes(b";AAAA")
                    os.write(master, reply)
                await_bytes(expected)
                # Resize a static game without sending a gameplay key. The
                # cached frame must repaint even if the MIDlet draws nothing.
                output.clear()
                fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 18, 60, 0, 0))
                await_bytes(b"\x1b[2J")
                await_bytes(expected)
                if fire_result is not None:
                    output.clear()
                    os.write(master, b" ")
                    await_bytes(fire_result)
                os.write(master, b"q")
                # Keep draining: a block frame can exceed the PTY buffer and
                # the player cannot process q until its output unblocks.
                await_bytes(b"\x1b[?1049l")
                exit_code = player.wait(timeout=6)
                assert exit_code == 0, f"Player exited with {exit_code}: {output[-500:]!r}"
            finally:
                if player.poll() is None:
                    player.kill()
    finally:
        os.close(slave)
        os.close(master)


def build_fixture(work, runtime, fixture_name, title, filename):
    classes = work / fixture_name
    classes.mkdir()
    source = Path(__file__).with_name(fixture_name + ".java")
    subprocess.run(["javac", "--release", "17", "-classpath", runtime,
                    "-d", classes, source], check=True)
    manifest = work / (fixture_name + ".MF")
    manifest.write_text(f"Manifest-Version: 1.0\nMIDlet-Name: {title}\n"
                        f"MIDlet-1: {title},,{fixture_name}\n\n")
    game = work / filename
    subprocess.run(["jar", "--create", "--file", game, "--manifest", manifest,
                    "-C", classes, "."], check=True)
    return game


def check_midi(launcher, runtime, work, capture):
    game = build_fixture(work, runtime, "MidiSmokeMIDlet", "MIDI Smoke Test", "midi.jar")
    config = work / "no-audio.conf"
    config.write_text("pcm.!default { type hw card 127 }\n")
    initial = b"\x1b[48;2;0;127;0m "
    if Path("/dev/snd").exists():
        print("SKIP: the missing-device MIDI test needs a runner without /dev/snd")
    else:
        check_frontend(launcher, game, work / "midi-no-device", "block", None, initial,
                       extra_env={"ALSA_CONFIG_PATH": str(config)}, fire_result=b"\x1b[48;2;0;0;127m ")
        print("PASS: MIDI reports the missing audio device and exits cleanly via PTY")
    if not capture:
        return

    raw = work / "capture.raw"
    config = work / "capture.conf"
    config.write_text('pcm.!default {\n'
                      '    type file\n'
                      '    slave.pcm { type null }\n'
                      f'    file "{raw}"\n'
                      '    format "raw"\n'
                      '}\n')
    check_frontend(launcher, game, work / "midi-capture", "block", None, initial,
                   extra_env={"ALSA_CONFIG_PATH": str(config)}, fire_result=b"\x1b[48;2;127;0;0m ")
    samples = array("h", raw.read_bytes())
    if sys.byteorder != "little":
        samples.byteswap()
    signal = sum(abs(sample) > 64 for sample in samples)
    assert signal > 1000, f"ALSA capture contains only {signal} samples above the signal floor"
    print(f"PASS: MIDI start/stop/close and {signal} non-silent PCM samples through ALSA")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("--midi-capture", action="store_true",
                        help="also verify PCM samples through an isolated ALSA file sink")
    args = parser.parse_args()
    package = args.package.resolve()
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        root = work / "package"
        subprocess.run(["dpkg-deb", "-x", package, root], check=True)
        launcher = root / "usr/bin/j2me"
        runtime = root / "usr/share/j2me-terminal/j2me-runtime.jar"
        game = build_fixture(work, runtime, "SmokeMIDlet", "Smoke Test", "test game.jar")
        listing = subprocess.check_output([launcher, "--list", work], text=True)
        assert listing.strip() == f"Smoke Test  {game}"
        save = work / "save"
        launch(runtime, game, save, bytes((0, 127, 0)))
        launch(runtime, game, save, bytes((0, 0, 127)))
        da = b"\x1b[?1;2c"
        check_frontend(launcher, game, work/"graphics", "auto",
                       b"\x1b_Gi=31;OK\x1b\\" + da, b"a=T,f=24")
        check_frontend(launcher, game, work/"fallback", "auto", da, b"\x1b[48;2;0;127;0m ")
        check_frontend(launcher, game, work/"ascii", "ascii", None, b"\x1b[H-")
        check_frontend(launcher, game, work/"braille", "braille", None, b"\x1b[48;2;0;127;0m ")
        try:
            import PIL
        except ImportError:
            pass
        else:
            check_frontend(launcher, game, work/"sixel", "auto",
                           b"\x1b[6;16;8t\x1b[?65;1;4;22c", b'\x1bP0;0;0q"1;1;')
        print("PASS: package, framebuffer, keypad, RMS, and terminal paths via PTY")
        check_midi(launcher, runtime, work, args.midi_capture)


if __name__ == "__main__":
    main()
