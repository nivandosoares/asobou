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


try:
    from PIL import Image
except ImportError:
    Image = None


START = b"\x1b[?1049h\x1b[?25l\x1b[?1002h\x1b[?1006h"
END = b"\x1b[?1006l\x1b[?1002l\x1b[0m\x1b[?25h\x1b[?1049l"
ARROWS = {b"A": -1, b"B": -2, b"C": -4, b"D": -3}
KEYS = {ord("w"): -1, ord("s"): -2, ord("a"): -3, ord("d"): -4,
        13: -5, 10: -5, 32: -5, ord("z"): -6, ord("x"): -7}
KEYS.update({key: key for key in b"0123456789*#"})
ESCAPE_SEQUENCE = re.compile(rb"\x1b\[[0-?]*[ -/]*[@-~]")
KITTY_QUERY = b"\x1b_Gi=31,s=1,v=1,a=q,t=d,f=24;AAAA\x1b\\"
GRAPHICS_QUERY = KITTY_QUERY + b"\x1b[16t\x1b[c"
CELL_REPLY = re.compile(rb"\x1b\[6;([0-9]{1,3});([0-9]{1,3})t")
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


QUADRANTS = " ▘▝▀▖▌▞▛▗▚▐▜▄▙▟█"
ASCII_SHADES = b" .:-=+*#%@"


def sample_grid(pixels, width, height, columns, rows):
    """Use area samples instead of discarding all but one pixel per region."""
    if Image is not None:
        image = Image.frombytes("RGB", (width, height), pixels)
        return image.resize((columns, rows), Image.Resampling.BOX).tobytes()
    # Keep the text renderers functional on minimal installations without
    # Pillow. Four stratified taps per region approximate the same area.
    x_grid = [(3*((4*x+1)*width//(4*columns)), 3*((4*x+3)*width//(4*columns)))
              for x in range(columns)]
    result = bytearray()
    for y in range(rows):
        first = 3*width*((4*y+1)*height//(4*rows))
        second = 3*width*((4*y+3)*height//(4*rows))
        for left, right in x_grid:
            for channel in range(3):
                result.append((pixels[first+left+channel] + pixels[first+right+channel]
                               + pixels[second+left+channel] + pixels[second+right+channel]+2)//4)
    return result


def two_color_cell(samples, bits, glyph):
    if len(set(map(bytes, samples))) == 1:
        r, g, b = samples[0]
        return f"\x1b[48;2;{r};{g};{b}m ".encode()
    channels = list(zip(*samples))
    values = max(channels, key=lambda c: max(c)-min(c))
    midpoint = (min(values)+max(values))//2
    mask = 0
    colors = [[], []]
    for color, v, bit in zip(samples, values, bits):
        group = int(v > midpoint)
        colors[group].append(color)
        if group:
            mask |= bit
    (r, g, b), (fr, fg, fb) = [
        tuple(sum(c)//len(group) for c in zip(*group)) for group in colors
    ]
    return f"\x1b[38;2;{fr};{fg};{fb};48;2;{r};{g};{b}m{glyph(mask)}".encode()


def ascii_character(samples):
    a, b, c, d = [(54*r + 183*g + 19*b) >> 8 for r, g, b in samples]
    # Distinguish a strong edge from a flat gray patch of equal average
    # brightness. Stick to plain ASCII glyphs for restricted terminals.
    strength, glyph = max(((abs(a+c-b-d), ord("|")), (abs(a+b-c-d), ord("-")),
                           (abs(a+d-b-c), ord(chr(92) if a+d>b+c else "/"))))
    if strength >= 150 and max(a,b,c,d)-min(a,b,c,d) >= 85:
        return glyph
    return ASCII_SHADES[((a+b+c+d)*(len(ASCII_SHADES)-1)+510)//1020]


def text_frame(pixels, width, height, columns, rows, mode):
    columns, rows = fitted_size(width,height,columns,rows)
    bands = 4 if mode == "braille" else 2
    stride = columns*6
    grid = sample_grid(pixels,width,height,2*columns,bands*rows)
    output = bytearray(b"\x1b[H")
    for row in range(rows):
        for col in range(columns):
            start = bands*row*stride+col*6
            samples = tuple(bytes(grid[i:i+3]) for band in range(bands)
                            for i in (start+band*stride,start+band*stride+3))
            if mode == "ascii":
                output.append(ascii_character(samples))
            elif mode == "braille":
                output.extend(two_color_cell(samples,BRAILLE_BITS,lambda mask: chr(0x2800+mask)))
            else:
                output.extend(two_color_cell(samples,(1,2,4,8),QUADRANTS.__getitem__))
        output.extend(b"\x1b[0m\x1b[K")
        if row + 1 < rows:
            output.extend(b"\r\n")
    output.extend(b"\x1b[J")
    return output


def cell_frame(pixels, width, height, columns, rows, ascii_only):
    return text_frame(pixels,width,height,columns,rows,"ascii" if ascii_only else "block")


def braille_frame(pixels, width, height, columns, rows):
    return text_frame(pixels,width,height,columns,rows,"braille")


def cell_pixels(fd):
    """Read pixel geometry from the PTY where the emulator supplies it."""
    try:
        rows, columns, width, height = struct.unpack(
            "HHHH", fcntl.ioctl(fd, termios.TIOCGWINSZ, b"\0" * 8)
        )
    except OSError:
        return None
    if min(rows, columns, width, height):
        return (width // columns or 1, height // rows or 1)
    return None


def choose_renderer(configured, terminal, keyboard_fd):
    """Return renderer, buffered keyboard input, cell pixel size, and reason."""
    if configured not in ("auto", "sixel"):
        return configured, b"", None, "selected explicitly"
    if configured == "sixel" and Image is None:
        raise ValueError("Sixel requires python3-pil.")
    terminal.write(GRAPHICS_QUERY)
    terminal.flush()
    pending = bytearray()
    end = time.monotonic() + 0.25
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
    graphics = GRAPHICS_REPLY.search(pending)
    device = DEVICE_REPLY.search(pending)
    metric = CELL_REPLY.search(pending)
    geometry = cell_pixels(keyboard_fd)
    if not geometry and metric and all(int(v) for v in metric.groups()):
        geometry = tuple(int(v) for v in metric.groups()[::-1])
    keys = GRAPHICS_REPLY.sub(b"", DEVICE_REPLY.sub(b"", CELL_REPLY.sub(b"", pending)))
    if configured == "auto" and graphics and graphics[0].endswith(b";OK\x1b\\"):
        return "graphic", keys, None, "Kitty graphics probe returned OK"
    supports_sixel = device and b"4" in device[0][3:-1].split(b";")[1:]
    if configured == "sixel" or supports_sixel:
        if geometry and Image is not None:
            return "sixel", keys, geometry, (
                "selected explicitly" if configured == "sixel" else "terminal advertises Sixel"
            )
        reason = ("Sixel requires python3-pil" if Image is None
                  else "terminal did not report pixel geometry for Sixel")
        if configured == "sixel":
            raise ValueError(reason)
        return "block", keys, None, reason
    return "block", keys, None, "terminal did not confirm Kitty or Sixel graphics"


def renderer_info(configured):
    if configured not in ("auto", "sixel"):
        return f"{configured}: selected explicitly"
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise ValueError("Renderer detection requires an interactive Linux terminal.")
    fd = sys.stdin.fileno()
    original = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        renderer, _, geometry, reason = choose_renderer(configured, sys.stdout.buffer, fd)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, original)
    suffix = f" ({geometry[0]}x{geometry[1]} pixels per cell)" if geometry else ""
    return f"{renderer}: {reason}{suffix}"


SIXEL_RUN = re.compile(rb"(.)\1{3,}")


def sixel_frame(pixels, width, height, columns, rows, geometry):
    """Draw opaque Sixel into the same cell footprint as the text fallback."""
    columns, rows = fitted_size(width, height, columns, rows)
    area_w, area_h = columns * geometry[0], rows * geometry[1]
    scale = min(area_w / width, area_h / height, 1)
    w, h = max(1, round(width * scale)), max(1, round(height * scale))
    image = Image.frombytes("RGB", (width, height), pixels)
    if (w, h) != (width, height):
        image = image.resize((w, h), Image.Resampling.LANCZOS)
    indexed = image.quantize(colors=256, method=Image.Quantize.FASTOCTREE)
    palette = indexed.getpalette()
    # Sixel palette channels use percentages rather than 8-bit intensities.
    output = bytearray(f'\x1b[H\x1bP0;0;0q"1;1;{w};{h}'.encode())
    indices = indexed.tobytes()
    for color in sorted(set(indices)):
        r, g, b = ((100 * c + 127) // 255 for c in palette[3*color:3*color+3])
        output.extend(f"#{color};2;{r};{g};{b}".encode())
    empty = b"?" * w
    for y in range(0, h, 6):
        planes = {}
        for offset, bit in enumerate((1, 2, 4, 8, 16, 32)):
            if y + offset >= h:
                break
            start = (y + offset) * w
            for x, color in enumerate(indices[start:start+w]):
                plane = planes.get(color)
                if plane is None:
                    plane = planes[color] = bytearray(empty)
                plane[x] = ((plane[x] - 63) | bit) + 63
        for i, (color, plane) in enumerate(planes.items()):
            if i:
                output.extend(b"$")
            output.extend(f"#{color}".encode())
            output.extend(SIXEL_RUN.sub(
                lambda m: f"!{len(m[0])}".encode() + m[1], plane.rstrip(b"?")
            ))
        if y + 6 < h:
            output.extend(b"-")
    output.extend(b"\x1b\\")
    return output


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
                    renderer, pending, cell_geometry, _ = choose_renderer(renderer, terminal, keyboard_fd)
                    last_viewport = None
                    last_frame = None
                    frame = None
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
                                complete = len(incoming) // frame_size * frame_size
                                if complete:
                                    frame = bytes(incoming[complete-frame_size:complete])
                                    del incoming[:complete]
                            if not running:
                                break
                            keys.expire()
                            if frame is None:
                                continue
                            size = screen_size()
                            geometry = (cell_pixels(keyboard_fd) or cell_geometry
                                        if renderer == "sixel" else None)
                            viewport = (size, geometry)
                            if frame == last_frame and viewport == last_viewport:
                                continue
                            if last_viewport is not None and viewport != last_viewport:
                                terminal.write(b"\x1b[2J")
                            display = (frame, width, height, *size)
                            if renderer == "graphic":
                                output = kitty_frame(*display)
                            elif renderer == "sixel":
                                output = sixel_frame(*display, geometry)
                            elif renderer == "braille":
                                output = braille_frame(*display)
                            else:
                                output = cell_frame(*display, renderer == "ascii")
                            terminal.write(output)
                            terminal.flush()
                            last_frame, last_viewport = frame, viewport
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
