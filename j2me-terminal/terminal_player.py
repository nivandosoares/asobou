"""Linux terminal frontend for the phone runtime."""
import base64
import fcntl
import hashlib
import os
from pathlib import Path
import re
import select
import selectors
import shutil
import struct
import subprocess
import sys
import tempfile
import termios
import time
import tty
import zlib


START = b"\x1b[?1049h\x1b[?25l\x1b[?1002h\x1b[?1006h"
END = b"\x1b[?1006l\x1b[?1002l\x1b[0m\x1b[?25h\x1b[?1049l"
ARROWS = {b"A": -1, b"B": -2, b"C": -4, b"D": -3}
KEYS = {ord("w"): -1, ord("s"): -2, ord("a"): -3, ord("d"): -4,
        13: -5, 10: -5, 32: -5, ord("z"): -6, ord("x"): -7}
KEYS.update({key: key for key in b"0123456789*#"})
ESCAPE_SEQUENCE = re.compile(rb"\x1b\[[0-?]*[ -/]*[@-~]")
GRAPHICS_QUERY = b"\x1b_Gi=31,s=1,v=1,a=q,t=d,f=24;AAAA\x1b\\" + b"\x1b[c"
GRAPHICS_REPLY = re.compile(rb"\x1b_Gi=31;[^\x1b]*\x1b\\")
DEVICE_REPLY = re.compile(rb"\x1b\[\?[0-9;]*c")
BRAILLE_BITS = (1, 8, 2, 16, 4, 32, 64, 128)
MOUSE_SEQUENCE = re.compile(rb"\x1b\[<(\d+);(\d+);(\d+)([Mm])$")


def screen_size():
    size = shutil.get_terminal_size((80, 24))
    return min(300, size.columns), min(140, max(1, size.lines - 1))


def fitted_size(width, height, columns, rows):
    scale = min(columns / width, rows * 2 / height)
    return max(1, round(width * scale)), max(1, round(height * scale / 2))


def cell_frame(pixels, width, height, columns, rows, ascii_only):
    output = bytearray(b"\x1b[H")
    columns, rows = fitted_size(width, height, columns, rows)
    x_offsets = [3 * (x * width // columns) for x in range(columns)]
    for row in range(rows):
        top = (2 * row * height // (2 * rows)) * width * 3
        bottom = ((2 * row + 1) * height // (2 * rows)) * width * 3
        for offset in x_offsets:
            r, g, b = pixels[top + offset:top + offset + 3]
            if ascii_only:
                shades = b" .:-=+*#%@"
                output.append(shades[(r * 30 + g * 59 + b * 11) * (len(shades) - 1) // 25500])
            else:
                r2, g2, b2 = pixels[bottom + offset:bottom + offset + 3]
                output.extend(f"\x1b[38;2;{r};{g};{b};48;2;{r2};{g2};{b2}m▀".encode())
        output.extend(b"\x1b[0m\x1b[K")
        if row + 1 < rows:
            output.extend(b"\r\n")
    output.extend(b"\x1b[J")
    return output


def braille_frame(pixels, width, height, columns, rows):
    """Retain eight spatial samples per cell using two RGB colors."""
    output = bytearray(b"\x1b[H")
    columns, rows = fitted_size(width, height, columns, rows)
    xs = [3*((2*x+1)*width//(4*columns)) for x in range(2*columns)]
    ys = [3*width*((2*y+1)*height//(8*rows)) for y in range(4*rows)]
    for row in range(rows):
        offsets = ys[4*row:4*row+4]
        for x in range(0, len(xs), 2):
            samples = [pixels[y+i:y+i+3] for y in offsets for i in xs[x:x+2]]
            if len(set(samples)) == 1:
                r, g, b = samples[0]
                output.extend(f"\x1b[48;2;{r};{g};{b}m ".encode())
                continue
            # Using the widest RGB channel preserves edges of similar brightness.
            channels = list(zip(*samples))
            values = max(channels, key=lambda c: max(c)-min(c))
            mid = (min(values)+max(values))//2
            mask = 0
            colors = [[], []]
            for color, v, bit in zip(samples, values, BRAILLE_BITS):
                group = int(v > mid)
                colors[group].append(color)
                if group:
                    mask |= bit
            (r, g, b), (fr, fg, fb) = [
                tuple(sum(c)//len(group) for c in zip(*group)) for group in colors
            ]
            output.extend(f"\x1b[38;2;{fr};{fg};{fb};48;2;{r};{g};{b}m{chr(0x2800+mask)}".encode())
        output.extend(b"\x1b[0m\x1b[K")
        if row + 1 < rows:
            output.extend(b"\r\n")
    output.extend(b"\x1b[J")
    return output


def choose_renderer(configured, terminal, keyboard_fd):
    if configured != "auto":
        return configured, b""
    terminal.write(GRAPHICS_QUERY)
    terminal.flush()
    pending = bytearray()
    end = time.monotonic() + 0.2
    while len(pending) < 4096:
        remaining = end - time.monotonic()
        if remaining <= 0 or not select.select([keyboard_fd], [], [], remaining)[0]:
            break
        chunk = os.read(keyboard_fd, 256)
        if not chunk:
            break
        pending.extend(chunk)
        if DEVICE_REPLY.search(pending):
            break
    match = GRAPHICS_REPLY.search(pending)
    renderer = "graphic" if match and match.group().endswith(b";OK\x1b\\") else "block"
    return renderer, DEVICE_REPLY.sub(b"", GRAPHICS_REPLY.sub(b"", pending))


def kitty_frame(pixels, width, height, columns, rows):
    columns, rows = fitted_size(width, height, columns, rows)
    data = base64.b64encode(zlib.compress(pixels, level=1))
    output = bytearray(b"\x1b[H\x1b_Ga=d,d=I,i=1,q=2;\x1b\\")
    for offset in range(0, len(data), 4096):
        more = int(offset + 4096 < len(data))
        first = f"a=T,f=24,o=z,s={width},v={height},c={columns},r={rows},i=1,q=2," if offset == 0 else ""
        output.extend(f"\x1b_G{first}m={more};".encode())
        output.extend(data[offset:offset + 4096])
        output.extend(b"\x1b\\")
    return output


class Keyboard:
    def __init__(self, stream, width, height):
        self.stream = stream
        self.width = width
        self.height = height
        self.pending = b""
        self.held = {}
        self.pointer_down = False

    def event(self, action, first, second=0):
        self.stream.write(struct.pack(">Bii", action, first, second))
        self.stream.flush()

    def press(self, key):
        if key not in self.held:
            self.event(1, key)
        self.held[key] = time.monotonic() + 0.23

    def expire(self):
        now = time.monotonic()
        for key, deadline in list(self.held.items()):
            if deadline <= now:
                self.event(0, key)
                del self.held[key]

    def pointer(self, match):
        button, column, row = map(int, match.groups()[:3])
        if button & 0b11000011:
            return
        columns, rows = fitted_size(self.width, self.height, *screen_size())
        inside = 1 <= column <= columns and 1 <= row <= rows
        if match[4] == b"m":
            if not self.pointer_down:
                return
            self.pointer_down = False
            action = 2
        elif button & 32:
            if not self.pointer_down:
                return
            action = 4
        else:
            if not inside:
                return
            self.pointer_down = True
            action = 3
        x = (2 * column - 1) * self.width // (2 * columns)
        y = (2 * row - 1) * self.height // (2 * rows)
        self.event(action, min(max(x, 0), self.width - 1), min(max(y, 0), self.height - 1))

    def read(self, data):
        self.pending += data
        while self.pending:
            first = self.pending[0]
            if first == 27:
                if self.pending == b"\x1b" or (
                    self.pending.startswith(b"\x1b[") and
                    len(self.pending) < 32 and not ESCAPE_SEQUENCE.match(self.pending)
                ):
                    return True
                if self.pending.startswith(b"\x1b_"):
                    # Ignore graphics replies that arrive after the startup probe.
                    end = self.pending.find(b"\x1b\\", 2)
                    if end < 0 and len(self.pending) < 512:
                        return True
                    if end >= 0:
                        self.pending = self.pending[end+2:]
                        continue
                sequence = ESCAPE_SEQUENCE.match(self.pending)
                if sequence:
                    self.pending = self.pending[sequence.end():]
                    mouse = MOUSE_SEQUENCE.fullmatch(sequence[0])
                    if mouse:
                        self.pointer(mouse)
                        continue
                    key = ARROWS.get(sequence[0][-1:])
                    if key is not None:
                        self.press(key)
                    continue
            self.pending = self.pending[1:]
            if first == ord("q"):
                return False
            if first in KEYS:
                self.press(KEYS[first])
        return True


def data_home():
    root = Path(os.getenv("XDG_DATA_HOME", ""))
    if not root.is_absolute():
        root = Path.home() / ".local" / "share"
    return root / "j2me-terminal"


def play(game, runtime, width, height, renderer):
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise ValueError("Playback requires an interactive Linux terminal.")
    if not runtime.is_file():
        raise ValueError(f"Runtime JAR missing: {runtime}. Build the project or install the Debian package.")
    java = shutil.which("java")
    if java is None:
        raise ValueError("Java 17 or later is required on PATH.")

    digest = hashlib.sha256()
    with game.open("rb") as source:
        for chunk in iter(lambda: source.read(65536), b""):
            digest.update(chunk)
    data = data_home() / "saves" / digest.hexdigest()
    data.mkdir(mode=0o700, parents=True, exist_ok=True)
    command = [java, "-Djava.awt.headless=true", "-jar", str(runtime), str(game.resolve()),
               str(width), str(height), str(data)]
    terminal = sys.stdout.buffer
    keyboard_fd = sys.stdin.fileno()
    original = termios.tcgetattr(keyboard_fd)
    frame_size = width * height * 3
    with (data / ".lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise ValueError("This game is already running.") from error
        with tempfile.TemporaryFile() as log:
            with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=log, bufsize=0, cwd=data, start_new_session=True) as process:
                try:
                    tty.setcbreak(keyboard_fd)
                    renderer, pending = choose_renderer(renderer, terminal, keyboard_fd)
                    terminal.write(START)
                    terminal.flush()
                    keys = Keyboard(process.stdin, width, height)
                    incoming = bytearray()
                    with selectors.DefaultSelector() as events:
                        events.register(keyboard_fd, selectors.EVENT_READ)
                        events.register(process.stdout, selectors.EVENT_READ)
                        running = keys.read(pending)
                        while running:
                            for event, _ in events.select(0.04):
                                if event.fileobj == keyboard_fd:
                                    key_bytes = os.read(keyboard_fd, 256)
                                    if not key_bytes or not keys.read(key_bytes):
                                        running = False
                                        break
                                    continue
                                chunk = os.read(process.stdout.fileno(), 65536)
                                if not chunk:
                                    running = False
                                    break
                                incoming.extend(chunk)
                                if len(incoming) >= frame_size:
                                    frame = bytes(incoming[:frame_size])
                                    del incoming[:frame_size]
                                    display = (frame, width, height, *screen_size())
                                    if renderer == "graphic":
                                        output = kitty_frame(*display)
                                    elif renderer == "braille":
                                        output = braille_frame(*display)
                                    else:
                                        output = cell_frame(*display, renderer == "ascii")
                                    terminal.write(output)
                                    terminal.flush()
                            if running:
                                keys.expire()
                except BrokenPipeError:
                    pass
                finally:
                    termios.tcsetattr(keyboard_fd, termios.TCSADRAIN, original)
                    if renderer == "graphic":
                        terminal.write(b"\x1b_Ga=d,d=I,i=1,q=2;\x1b\\")
                    terminal.write(END)
                    terminal.flush()
                    # communicate closes stdin and drains stdout. Closing stdin
                    # first breaks communicate on Python 3.12.
                    try:
                        process.communicate(input=b"", timeout=2)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.communicate()
            if process.returncode:
                log.seek(0)
                details = log.read(8192).decode(errors="replace")
                print(details or f"Phone runtime exited with status {process.returncode}.", file=sys.stderr)
            return process.returncode
