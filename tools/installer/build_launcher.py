#!/usr/bin/env python3
"""Compile DotmSetup.exe from DotmSetup.cs with the .NET Framework compiler."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
DEFAULT_BACKGROUND = os.path.join(PROJECT, "assets", "installer", "background.png")


def find_csc(explicit: str | None) -> str:
    candidates = [explicit,
                  os.path.join(os.environ.get("WINDIR", r"C:\Windows"),
                               "Microsoft.NET", "Framework64", "v4.0.30319", "csc.exe"),
                  os.path.join(os.environ.get("WINDIR", r"C:\Windows"),
                               "Microsoft.NET", "Framework", "v4.0.30319", "csc.exe")]
    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            return candidate
    raise SystemExit("error: csc.exe not found; install .NET Framework 4.x or pass --csc")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--csc", help="path to csc.exe")
    parser.add_argument("--background", default=DEFAULT_BACKGROUND,
                        help="installer background image (default: assets/installer/background.png)")
    parser.add_argument("--out", default=os.path.join(HERE, "DotmSetup.exe"))
    args = parser.parse_args(argv)

    source = os.path.join(HERE, "DotmSetup.cs")
    if not os.path.isfile(source):
        raise SystemExit("error: %s not found" % source)
    background = os.path.abspath(args.background) if args.background else None
    command = [find_csc(args.csc), "/nologo", "/target:winexe", "/optimize+",
               "/codepage:65001", "/r:System.dll", "/r:System.Core.dll",
               "/r:System.Drawing.dll", "/r:System.Windows.Forms.dll",
               "/out:" + os.path.abspath(args.out)]
    if background and os.path.isfile(background):
        command.append("/resource:" + background + ",InstallBg")
    elif background:
        print("warning: background not found: %s" % background, file=sys.stderr)
    command.append(source)
    result = subprocess.run(command, cwd=HERE, capture_output=True, text=True)
    if result.stdout.strip():
        print(result.stdout.rstrip())
    if result.stderr.strip():
        print(result.stderr.rstrip(), file=sys.stderr)
    if result.returncode != 0:
        return result.returncode
    print("launcher: %s (%.1f KB)" % (args.out,
                                      os.path.getsize(args.out) / 1024.0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
