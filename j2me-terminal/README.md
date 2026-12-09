# Java ME Terminal Library

A Linux terminal launcher and Java ME compatibility runtime for original MIDlet JARs. The terminal workflow is based on [Asobou by arianrhodsandlot](https://github.com/arianrhodsandlot/asobou), the upstream project of this GitHub fork. The game catalog, runtime, and terminal frontend use Python and Java standard libraries. [Asobou architecture reference](docs/asobou-reference.md)

[Nivando Soares](https://github.com/nivandosoares) is the Java ME project author and Debian maintainer. The public package contact is `sidvandoni@gmail.com`.

## Build and install on Linux

From the root of this fork, enter `j2me-terminal/`. Use a Debian or Ubuntu build machine with Python 3, `build-essential`, a JDK 17 or newer, `dpkg-dev`, and `debhelper`. The resulting package includes the terminal frontend and phone runtime. APT supplies Python and a headless Java runtime. The same architecture-independent Debian package can be installed on Linux machines that have those dependencies.

```bash
make deb
sudo apt install ./dist/j2me-terminal_0.3.0_all.deb
j2me --list ~/Downloads
j2me ~/Downloads
```

Run from the checkout with `make` and `python3 j2me.py ~/Downloads`. To launch a single game after installation, pass its JAR path.

```bash
j2me ~/Downloads/pes_2010_800x480_162221.jar
```

## Display and controls

The launcher reads a resolution from a filename when available and otherwise uses 240×320. The reference PES JAR has a misleading filename, so the launcher defaults that file to the 480×800 portrait size declared by the game code. Set `--size WIDTHxHEIGHT` to override the automatic choice. The default probes for the Kitty graphics protocol and sends the full RGB frame if supported. On other terminals, it uses colored half-blocks. Try `--renderer braille` for eight detail samples per cell instead of two, at the same display size; this requires a font that supports Braille. You can also force `graphic`, `block`, or `ascii`.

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

The Debian package can be published through GitHub Releases. See the [publishing guide](docs/publishing.md) for the APT, Debian archive, and Snap Store paths.

The repository-root MIT license is Asobou’s upstream license. The Java ME player source is licensed under [MIT](LICENSE); games are not included.

## Maintenance checks

GitHub Actions builds the Debian source and binary packages on changes to this project and every Monday. The smoke test uses an original MIDlet and checks catalog discovery, framebuffer output, key input, and an RMS record across two runs. Run the same check locally with `make deb` and `python3 tests/smoke.py dist/*.deb` in a clean checkout.

The [maintenance prompt](docs/maintenance-prompt.md) defines the separate weekly Codex review. It leaves changes for review in a local checkout. Publication and package signing stay under the maintainer’s control.
