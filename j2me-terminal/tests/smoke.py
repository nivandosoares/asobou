#!/usr/bin/env python3
"""Exercise the packaged catalog, JVM, framebuffer, input, and RMS."""
import argparse
import os
from pathlib import Path
import select
import struct
import subprocess
import tempfile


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
        print("PASS: Debian catalog, MIDlet startup, framebuffer, keypad, and persistent RMS")


if __name__ == "__main__":
    main()
