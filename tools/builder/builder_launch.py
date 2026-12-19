#!/usr/bin/env python3
"""Interactive launcher for the DOTM builder edition.

Asks for the ISO, the decrypted TU0 default.xex and an empty output folder,
applies the codegen patch to a private copy of the xex, then runs the local
builder: extracts the game, applies the port plan and the Russian
localization plan, compiles the port from sources and verifies the
installation.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
BUILD_GAME = os.path.join(HERE, "build_game.py")
PATCH_XEX = os.path.join(ROOT, "tools", "patch_xex.py")
RUPLAN = os.path.join(ROOT, "ruplan")
PORTPLAN = os.path.join(ROOT, "portplan")
WORK = os.path.join(ROOT, "_build")
XEX_SIZE = 26_591_232


class LaunchError(RuntimeError):
    pass


def clean(value: str) -> str:
    return value.strip().strip('"').strip("'")


def ask(label: str, value: str | None, required: bool = True) -> str:
    if value:
        return os.path.abspath(clean(value))
    while True:
        try:
            answer = input(label).strip()
        except EOFError:
            answer = ""
        answer = clean(answer)
        if answer:
            return os.path.abspath(answer)
        if not required:
            return ""
        print("  value is required")


def check_iso(path: str) -> None:
    if not os.path.isfile(path):
        raise LaunchError("ISO not found: %s" % path)
    size = os.path.getsize(path)
    if size < 100 * 1024 * 1024:
        raise LaunchError("file is too small for a full Xbox 360 ISO: %s" % path)


def check_xex(path: str) -> None:
    if not os.path.isfile(path):
        raise LaunchError("default.xex not found: %s" % path)
    if os.path.getsize(path) != XEX_SIZE:
        raise LaunchError("default.xex must be the decrypted base TU0 image "
                          "(%d bytes); got %d" % (XEX_SIZE, os.path.getsize(path)))
    with open(path, "rb") as handle:
        if handle.read(4) != b"XEX2":
            raise LaunchError("default.xex is not an XEX2 image: %s" % path)


def check_out(path: str) -> None:
    if os.path.exists(path):
        if not os.path.isdir(path):
            raise LaunchError("installation path is not a folder: %s" % path)
        if os.listdir(path):
            raise LaunchError("installation folder must be empty: %s" % path)


def check_rexsdk(path: str) -> str:
    path = os.path.abspath(path)
    candidates = (os.path.join(path, "rexglueConfig.cmake"),
                  os.path.join(path, "lib", "cmake", "rexglue",
                               "rexglueConfig.cmake"),
                  os.path.join(path, "cmake", "rexglueConfig.cmake"))
    if not any(os.path.isfile(item) for item in candidates):
        raise LaunchError("ReXGlue SDK 0.15.0 not found at %s\n"
                          "Point it to rexglue-sdk-0.15.0\\win-amd64" % path)
    return path


def prepare_xex(source: str) -> str:
    os.makedirs(WORK, exist_ok=True)
    target = os.path.join(WORK, "codegen.xex")
    shutil.copy2(source, target)
    result = subprocess.run([sys.executable, PATCH_XEX, "--input", target,
                             "--no-backup"], cwd=ROOT, text=True)
    if result.returncode != 0:
        raise LaunchError("could not apply the codegen patch to default.xex")
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--iso")
    parser.add_argument("--xex", help="decrypted TU0 default.xex")
    parser.add_argument("--out", help="empty installation folder")
    parser.add_argument("--rexsdk", default=os.environ.get("REXSDK_DIR"))
    parser.add_argument("--no-shortcut", action="store_true")
    args = parser.parse_args(argv)

    try:
        if not os.path.isfile(os.path.join(PORTPLAN, "manifest.json")):
            raise LaunchError("portplan is missing: %s" % PORTPLAN)
        if not os.path.isfile(os.path.join(RUPLAN, "manifest.json")):
            raise LaunchError("ruplan is missing: %s" % RUPLAN)
        print("Transformers: Dark of the Moon - builder edition")
        print("Building the port, port patches and the Russian localization from your own files.")
        print()
        iso = ask("ISO (base TU0): ", args.iso)
        check_iso(iso)
        xex = ask("Decrypted default.xex: ", args.xex)
        check_xex(xex)
        out = ask("Empty installation folder: ", args.out)
        check_out(out)
        rexsdk = check_rexsdk(ask("ReXGlue SDK win-amd64: ", args.rexsdk))
        print()

        codegen_xex = prepare_xex(xex)
        env = os.environ.copy()
        env["REXSDK_DIR"] = rexsdk
        command = [sys.executable, BUILD_GAME, "install",
                   "--iso", iso, "--out", out, "--build-port",
                   "--xex", codegen_xex,
                   "--portplan", PORTPLAN, "--ruplan", RUPLAN]
        if args.no_shortcut:
            command.append("--no-shortcut")
        print("Running the local builder; the first build can take a long time.")
        print()
        result = subprocess.run(command, cwd=ROOT, env=env)
        if result.returncode != 0:
            raise LaunchError("builder failed; see %TEMP%\\DOTM_Builder.log")
        print()
        print("Installed: %s" % out)
        print("Launch Binaries\\transformers_dotm.exe or the desktop shortcut.")
        return 0
    except LaunchError as exc:
        print()
        print("error:", exc)
        return 1
    except KeyboardInterrupt:
        print("\ncancelled")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
