# J2ME Terminal: player guide

Browse and play original Java ME MIDlet JARs in a Linux terminal. The Python frontend manages the library, display, and input; the headless Java runtime runs the game and produces RGB frames.

## Install on Debian or Ubuntu

Download the [0.3.2 pre-release](https://github.com/nivandosoares/asobou/releases/tag/j2me-v0.3.2) and run these commands from the directory containing the package:

```sh
sudo apt install ./j2me-terminal_0.3.2_all.deb
j2me --list ~/Downloads
j2me ~/Downloads
```

To skip the catalog, pass a trusted game directly: `j2me /path/to/game.jar`. The package includes the frontend and runtime; APT resolves their dependencies.

## Build from source

From `j2me-terminal/`, use Python 3, `build-essential`, JDK 17 or newer, `dpkg-dev`, and `debhelper`. Run `make deb` to build the package in `dist/`. To run directly from the checkout, use `make` followed by `python3 j2me.py ~/Downloads`.

### Test the packaged MIDI path

Run `python3 tests/smoke.py dist/*.deb` with a JDK available. On a Linux
runner without `/dev/snd`, the test presses Fire to start an original MIDI
note, checks that the MIDlet can recover from the missing audio device, and
verifies that the runtime exits cleanly.

On Linux with OpenJDK's ALSA backend, add `--midi-capture` to route the
note to a temporary file sink and check for non-silent PCM samples. This
tests synthesized output without speakers; it does not validate game audio.

## Display and controls

The launcher reads a resolution from a filename when available and otherwise uses 240×320. The reference PES JAR has a misleading filename, so the launcher defaults that file to the 480×800 portrait size declared by the game code. Set `--size WIDTHxHEIGHT` to override the automatic choice. The default probes for the Kitty graphics protocol and sends the full RGB frame if supported. On text-only terminals, it uses colored quadrants. Run `j2me --renderer-info` to see what was detected without opening a game. On terminals that advertise Sixel and report cell geometry, auto mode uses Sixel when Pillow (Debian: `python3-pil`) is available. Kitty graphics take priority; plain terminals fall back to text. Use `--renderer sixel` to override capability detection only if you know your terminal supports it. Sixel uses an indexed palette of up to 256 colors and fits the same terminal area as text mode. It does not alter the game or its logical resolution.

Try `--renderer braille` for eight detail samples per cell instead of four, at the same display size; this requires a font that supports Braille. You can also force `graphic`, `sixel`, `block`, or `ascii`.

| Terminal key | Phone input |
| --- | --- |
| Arrow keys or W/A/S/D | Direction pad |
| Enter or Space | Fire / confirm |
| Z / X | Left / right soft key |
| 0–9, `*`, `#` | Numeric keypad |
| Left mouse click or drag | Phone pointer input |
| Q or Ctrl+C | Leave playback |

The terminal infers key release from a short timeout. Keyboard repeat settings affect held-key behavior. Pointer input requires a terminal that supports SGR mouse reporting.

## Game library and saves

The launcher scans a folder recursively for JARs with a `MIDlet-1` entry. The original files stay in place. In-game RMS saves are under `${XDG_DATA_HOME:-$HOME/.local/share}/j2me-terminal/saves/`. The subfolder name is the SHA-256 of the JAR, so moving the same file preserves its saves. Each game runs in a separate JVM with access to your account’s files and processes. Use JARs you trust.

## Runtime and compatibility

The frontend owns the terminal and hands keys to the child JVM. The JVM loads the game class from its manifest, exposes the implemented MIDP APIs, and returns RGB frames. Java's image and 2D APIs render into a headless framebuffer. The runtime implements the PES graphics calls, named RMS record stores, and MIDI playback where Java has an audio device. A terminal does not need an X11 or Wayland session.

PES 2010 is the first compatibility target. A smoke test opened the main menu and the UEFA Competitions submenu and created an RMS configuration record. A full match and audible playback still need testing. Games using networking, vendor-specific extensions, or other MIDP APIs may need additional work. Once a game runs, use the same JAR and data directory when comparing compatibility across revisions.

The `.deb` is available as a direct GitHub Releases download. See the [release guide](docs/publishing.md) for verification, package publication, and other distribution channels.

J2ME Terminal is developed by [Nivando Soares](https://github.com/nivandosoares) and licensed under [MIT](LICENSE). [Asobou by arianrhodsandlot](https://github.com/arianrhodsandlot/asobou) inspired the terminal workflow; its original sources and license are retained at the repository root. Games are not included.

## Maintenance checks

GitHub Actions builds the Debian source and binary packages on changes to this project and every Monday. The smoke test uses an original MIDlet and checks catalog discovery, framebuffer output, key input, and an RMS record across two runs. Run the same check locally with `make deb`, `python3 tests/renderers.py`, and `python3 tests/smoke.py dist/*.deb` in a clean checkout.

The [maintenance prompt](docs/maintenance-prompt.md) defines the separate weekly Codex review. It leaves changes for review in a local checkout. Publication and package signing stay under the maintainer’s control.

### Detail in text modes

Block mode uses four area samples and two colors per cell (quadrant glyphs). Braille uses eight area samples with two colors. ASCII uses four area samples to choose an ASCII shade or preserve a strong edge. These modes share the existing terminal footprint; they cannot display every source pixel or recreate missing game artwork. Kitty still receives the full RGB framebuffer.
