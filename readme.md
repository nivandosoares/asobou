# J2ME Terminal

**Play original Java ME games from your Linux terminal.**

Point `j2me` at a folder of MIDlet `.jar` files or open one directly. The player runs games in its own Java ME compatibility runtime, draws inside the terminal, and keeps each game's saves across sessions. No separate desktop emulator is needed.

[Download the Linux .deb](https://github.com/nivandosoares/asobou/releases/tag/j2me-v0.3.2) · [Player guide](j2me-terminal/README.md) · [Release guide](j2me-terminal/docs/publishing.md)

## Start playing

Download `j2me-terminal_0.3.2_all.deb` from the release assets. On Debian or Ubuntu, run these commands from the download directory:

```sh
sudo apt install ./j2me-terminal_0.3.2_all.deb
j2me --list ~/Downloads
j2me ~/Downloads
```

Already know which game you want? Run `j2me /path/to/game.jar`. Bring your own trusted MIDlets; no games are bundled.

## What the terminal does

- **Pixels when supported.** Automatic mode prefers the Kitty graphics protocol and sends the original RGB frame. Sixel is available when the emulator advertises it and Pillow is installed.
- **Text when graphics are unavailable.** Colored blocks work as a fallback. Run `j2me --renderer-info` to see why a renderer was selected. Try `j2me --renderer braille game.jar` for more detail in the same space on a font with Braille support.
- **Phone-style controls.** Use arrows or WASD, Enter to confirm, and Z/X for the soft keys. Persistent game data is stored separately from the JARs.

## Compatibility

The player implements a subset of Java ME APIs. PES 2010 is the first compatibility target; menu navigation and saves have been tested, but full matches and audio are not yet verified. Version 0.3.2 is a pre-release.

## Project and credits

J2ME Terminal is developed by [Nivando Soares](https://github.com/nivandosoares). Its launcher, runtime, tests, and Debian packaging live in [`j2me-terminal/`](j2me-terminal/) under the [MIT license](j2me-terminal/LICENSE).

This repository retains the history and sources of [Asobou by arianrhodsandlot](https://github.com/arianrhodsandlot/asobou), which inspired playing games in the terminal. The original Asobou project has [its own documentation and releases](https://github.com/arianrhodsandlot/asobou); those do not install J2ME Terminal.
