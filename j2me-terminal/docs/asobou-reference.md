# Asobou architecture reference

This fork retains the upstream Asobou tree and history. These notes describe commit `af9ae20eac7b35763195238bb2fedd4e17d0c073`. [Asobou at the inspected commit](https://github.com/arianrhodsandlot/asobou/tree/af9ae20eac7b35763195238bb2fedd4e17d0c073)

| Upstream code | Responsibility | Application here |
| --- | --- | --- |
| `src/main.rs`, `src/cores.rs`, `src/game_session.rs` | Resolve game and core, set up the session, and coordinate input and emulation timing | Load the entry class named in the original JAR manifest and start a phone-runtime subprocess |
| `src/emulation/libretro.rs` | Load the native libretro core and receive video callbacks | Implement the MIDP APIs the PES JAR references and execute the original bytecode on OpenJDK |
| `src/game_session.rs`, `src/terminal.rs` | Capture frames when the renderer is ready and present them independently of emulation | Keep the newest completed framebuffer on the Java side and stream RGB frames at up to roughly 30 Hz |
| `src/input/` | Translate terminal input into a joypad state | Translate keys into MIDP press and release events |
| `src/renderer/` | Render via Kitty graphics, half-block cells, or ASCII | Implement the same rendering choices with Python's standard library and terminal escape sequences |
| `src/paths.rs` | Resolve directories for installed cores and persistent data | Keep the installed runtime in a Debian-managed directory and game records in XDG user data |

Asobou's libretro frontend and this project's MIDP runtime have different responsibilities. The reusable design idea is to separate the game's framebuffer and control events from the terminal. The implementation here uses the Java standard library for graphics and MIDI and the Python standard library for terminal input, rendering, and cataloging. The Debian package contains this project's code.
