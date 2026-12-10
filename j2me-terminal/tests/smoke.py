#!/usr/bin/env python3
"""Exercise the packaged catalog, JVM, framebuffer, input, and RMS."""
import argparse
import errno
import fcntl
import os
from pathlib import Path
import select
import pty
import struct
import subprocess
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


def check_frontend(launcher, game, root, mode, reply, expected):
    """Run the installed CLI against a kernel PTY without a terminal window."""
    master, slave = pty.openpty()
    env = dict(os.environ, XDG_DATA_HOME=str(root.resolve()))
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    package = parser.parse_args().package.resolve()
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        root = work / "package"
        subprocess.run(["dpkg-deb", "-x", package, root], check=True)
        launcher = root / "usr/bin/j2me"
        runtime = root / "usr/share/j2me-terminal/j2me-runtime.jar"
        classes = work / "classes"
        classes.mkdir()
        fixture = Path(__file__).with_name("SmokeMIDlet.java")
        subprocess.run(["javac", "--release", "17", "-classpath", runtime,
                        "-d", classes, fixture], check=True)
        manifest = work / "MANIFEST.MF"
        manifest.write_text("Manifest-Version: 1.0\nMIDlet-Name: Smoke Test\n"
                            "MIDlet-1: Smoke Test,,SmokeMIDlet\n\n")
        game = work / "test game.jar"
        subprocess.run(["jar", "--create", "--file", game, "--manifest", manifest,
                        "-C", classes, "."], check=True)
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


if __name__ == "__main__":
    main()
