#!/usr/bin/python3
"""Browse and play local Java ME games in a Linux terminal."""
import argparse
from pathlib import Path
import re
import sys
import zipfile

from terminal_player import play, renderer_info


def manifest_fields(data):
    main_section = re.split(rb"\r?\n\r?\n|\r\r", data, maxsplit=1)[0]
    unfolded = re.sub(rb"(?:\r\n|\n|\r) ", b"", main_section)
    fields = {}
    for line in unfolded.decode("utf-8", errors="replace").splitlines():
        key, separator, value = line.partition(":")
        if separator:
            fields[key.lower()] = value.strip()
    return fields


def midlet_title(path):
    try:
        with zipfile.ZipFile(path) as archive:
            manifest = archive.getinfo("META-INF/MANIFEST.MF")
            if manifest.file_size > 128 * 1024:
                return None
            fields = manifest_fields(archive.read(manifest))
    except (KeyError, OSError, RuntimeError, NotImplementedError, zipfile.BadZipFile):
        return None

    entry = fields.get("midlet-1", "").split(",", 2)
    if len(entry) != 3 or not entry[2].strip():
        return None
    return fields.get("midlet-name") or entry[0].strip() or path.stem


def display_text(value):
    return "".join(char if char.isprintable() else "?" for char in str(value))


def catalog(directory):
    games = []
    for path in directory.rglob("*"):
        if path.suffix.lower() == ".jar" and path.is_file():
            title = midlet_title(path)
            if title is not None:
                games.append((title, path))
    return sorted(games, key=lambda game: (game[0].casefold(), str(game[1])))


def launch(path, args):
    project = Path(__file__).resolve().parent
    installed = project / "j2me-runtime.jar"
    runtime = installed if installed.is_file() else project / "build" / installed.name
    width, height = args.size
    if width is None and path.name.casefold() == "pes_2010_800x480_162221.jar":
        width, height = 480, 800
    if width is None:
        hint = re.search(r"(?:^|[_-])(\d{2,4})x(\d{2,4})(?:[_-]|$)", path.stem)
        width, height = tuple(map(int, hint.groups())) if hint else (240, 320)
        if not (16 <= width <= 1280 and 16 <= height <= 1280):
            width, height = 240, 320
    return play(path, runtime, width, height, args.renderer)


def screen_dimensions(value):
    try:
        width, height = map(int, value.lower().split("x", 1))
        if 16 <= width <= 1280 and 16 <= height <= 1280:
            return width, height
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("Expected WIDTHxHEIGHT, each dimension between 16 and 1280.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", type=Path, default=Path.home() / "Downloads",
                        help="game JAR or library directory (default: Downloads)")
    parser.add_argument("--list", action="store_true", help="list games without running them")
    parser.add_argument("--size", type=screen_dimensions, default=(None, None),
                        help="override the phone screen size, for example 800x480")
    parser.add_argument("--renderer", choices=("auto", "graphic", "sixel", "block", "braille", "ascii"),
                        default="auto")
    parser.add_argument("--renderer-info", action="store_true",
                        help="show which renderer this terminal uses and why, without launching a game")
    args = parser.parse_args()
    if args.renderer_info:
        print(renderer_info(args.renderer))
        return 0
    source = args.source.expanduser()

    if source.is_dir():
        games = catalog(source)
    elif source.is_file() and source.suffix.lower() == ".jar":
        title = midlet_title(source)
        if title is None:
            parser.error("The JAR has no readable MIDlet-1 manifest entry.")
        if not args.list:
            return launch(source, args)
        games = [(title, source)]
    else:
        parser.error("Choose an existing game JAR or library directory.")

    if not games:
        print("No MIDlet JARs found.")
        return 0
    if args.list or not sys.stdin.isatty():
        for title, path in games:
            print(f"{display_text(title)}  {display_text(path)}")
        return 0

    while True:
        print("\nJava ME library\n")
        for index, (title, path) in enumerate(games, 1):
            print(f"{index:3}  {display_text(title)}  [{display_text(path.name)}]")
        try:
            choice = input("\nGame number or q to quit > ").strip()
        except EOFError:
            return 0
        if choice.lower() in {"q", ""}:
            return 0
        try:
            index = int(choice)
        except ValueError:
            index = 0
        if not 1 <= index <= len(games):
            print("Enter a number from the library.")
            continue
        try:
            launch(games[index - 1][1], args)
        except (OSError, ValueError) as error:
            print(error, file=sys.stderr)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        sys.exit(130)
