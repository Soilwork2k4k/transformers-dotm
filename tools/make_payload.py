#!/usr/bin/env python3
"""Stage the files that the public DOTM setup carries.

The payload has no game image, no default.xex and no extracted game data.
It only contains the prebuilt ReXGlue port, the delta pack that turns a stock
ISO into the Russian build, the installer scripts and a small Python runtime.

Layout:

    payload/
      python/       portable Python runtime for the builder
      tools/        build_game.py, check_ru.py and their modules
      port/         transformers_dotm.exe, rex*.dll, CRT and TOML template
      pack/         manifest.json and delta patches
      examples/     transformer_dotm.toml template
      assets/       optional icon

Example:
    py -3 tools/make_payload.py --port-dir out/build/win-amd64/Release --out payload
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "builder"))

from port_files import (  # noqa: E402
    PORT_EXE, TOML_NAME, copy_port, copy_runtime, find_runtime_dir, prepare_toml,
)

BUILDER_MODULES = ("build_game.py", "port_files.py", "delta.py", "toolchain.py",
                   "ui_strings.py")
PYTHON_FILES = ("python.exe", "python3.dll", "python314.dll", "vcruntime140.dll",
                "vcruntime140_1.dll", "LICENSE.txt")
PYTHON_LIB_SKIP = {
    "test", "tests", "site-packages", "__pycache__", "idlelib", "ensurepip",
    "venv", "pydoc_data", "tkinter", "turtledemo", "lib2to3", "distutils",
}
PYTHON_DLL_SKIP = ("_tkinter.pyd", "tcl86t.dll", "tk86t.dll", "tcl90t.dll",
                   "tk90t.dll")
SKIP_SUFFIXES = (".pyc", ".pyo", ".pdb", ".lib", ".exp")
SKIP_DIRS = {"__pycache__", ".git"}


def remove(path: str) -> None:
    if os.path.isdir(path):
        shutil.rmtree(path)
    elif os.path.exists(path):
        os.remove(path)


def copy_tree_filtered(source: str, target: str, skip_dirs: set[str],
                       skip_suffixes: tuple[str, ...]) -> None:
    os.makedirs(target, exist_ok=True)
    for name in os.listdir(source):
        src = os.path.join(source, name)
        dst = os.path.join(target, name)
        if os.path.isdir(src):
            if name in skip_dirs:
                continue
            copy_tree_filtered(src, dst, skip_dirs, skip_suffixes)
            continue
        if name.lower().endswith(skip_suffixes):
            continue
        shutil.copy2(src, dst)


def copy_python(python_root: str, dst: str) -> int:
    root = os.path.abspath(python_root)
    if not os.path.isfile(os.path.join(root, "python.exe")):
        raise SystemExit("error: %s does not look like a Python installation" % root)
    os.makedirs(dst, exist_ok=True)
    copied = 0
    for name in PYTHON_FILES:
        source = os.path.join(root, name)
        if not os.path.isfile(source):
            if name == "LICENSE.txt":
                continue
            raise SystemExit("error: Python file missing: %s" % source)
        shutil.copy2(source, os.path.join(dst, name))
        copied += 1

    dlls = os.path.join(root, "DLLs")
    if not os.path.isdir(dlls):
        raise SystemExit("error: Python DLLs folder missing: %s" % dlls)
    copy_tree_filtered(dlls, os.path.join(dst, "DLLs"), set(), PYTHON_DLL_SKIP)
    copied += sum(len(names) for _, _, names in os.walk(os.path.join(dst, "DLLs")))

    lib = os.path.join(root, "Lib")
    if not os.path.isdir(lib):
        raise SystemExit("error: Python Lib folder missing: %s" % lib)
    copy_tree_filtered(lib, os.path.join(dst, "Lib"), PYTHON_LIB_SKIP, SKIP_SUFFIXES)
    copied += sum(len(names) for _, _, names in os.walk(os.path.join(dst, "Lib")))
    return copied


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port-dir", required=True,
                        help="folder with the built transformers_dotm.exe and its DLLs")
    parser.add_argument("--pack", default=os.path.join(HERE, "builder", "pack"),
                        help="delta pack folder (default: tools/builder/pack)")
    parser.add_argument("--python", default=sys.base_prefix,
                        help="Python installation to copy (default: this interpreter)")
    parser.add_argument("--runtime-dir",
                        help="folder with the MSVC runtime DLLs "
                             "(default: auto-detect Visual Studio redist)")
    parser.add_argument("--no-runtime", action="store_true",
                        help="do not add the MSVC runtime DLLs")
    parser.add_argument("--no-python", action="store_true",
                        help="do not copy Python (for a local test with system Python)")
    parser.add_argument("--out", default="payload", help="output payload folder")
    parser.add_argument("--force", action="store_true",
                        help="replace the output folder if it already exists")
    args = parser.parse_args(argv)

    port_dir = os.path.abspath(args.port_dir)
    if not os.path.isfile(os.path.join(port_dir, PORT_EXE)):
        raise SystemExit("error: %s not found in %s" % (PORT_EXE, port_dir))
    pack = os.path.abspath(args.pack)
    if not os.path.isfile(os.path.join(pack, "manifest.json")):
        raise SystemExit("error: pack manifest not found: %s" % pack)

    out = os.path.abspath(args.out)
    if os.path.exists(out):
        if not args.force:
            raise SystemExit("error: %s already exists (use --force)" % out)
        remove(out)
    os.makedirs(out)

    port_out = os.path.join(out, "port")
    os.makedirs(port_out)
    copied = copy_port(port_dir, port_out, PROJECT)
    if not args.no_runtime:
        runtime = find_runtime_dir(args.runtime_dir)
        if runtime:
            added = copy_runtime(runtime, port_out)
            print("MSVC runtime: %d DLL(s)" % added)
        else:
            print("warning: MSVC runtime not found")

    toml_template = os.path.join(PROJECT, "examples", TOML_NAME)
    if not os.path.isfile(toml_template):
        candidate = os.path.join(port_dir, TOML_NAME)
        if not os.path.isfile(candidate):
            raise SystemExit("error: TOML template not found")
        toml_template = candidate
    with open(os.path.join(port_out, TOML_NAME), "w", encoding="utf-8",
              newline="") as handle:
        handle.write(prepare_toml(toml_template, 12))
    os.makedirs(os.path.join(out, "examples"), exist_ok=True)
    shutil.copy2(toml_template, os.path.join(out, "examples", TOML_NAME))

    tools_out = os.path.join(out, "tools")
    builder_out = os.path.join(tools_out, "builder")
    os.makedirs(builder_out)
    for name in BUILDER_MODULES:
        shutil.copy2(os.path.join(HERE, "builder", name),
                     os.path.join(builder_out, name))
    for name in ("check_ru.py", "update_runtime_hashes.py", "xdvdfs.py",
                 "switch_language.ps1"):
        shutil.copy2(os.path.join(HERE, name), os.path.join(tools_out, name))
    ru_out = os.path.join(tools_out, "ru")
    os.makedirs(ru_out, exist_ok=True)
    for name in ("coalx.py", "pkg.py", "lzo1x.py"):
        shutil.copy2(os.path.join(HERE, "ru", name),
                     os.path.join(ru_out, name))

    assets_out = os.path.join(out, "assets")
    os.makedirs(assets_out, exist_ok=True)
    for name in ("README.md", "dotm.ico"):
        source = os.path.join(PROJECT, "assets", name)
        if os.path.isfile(source):
            shutil.copy2(source, os.path.join(assets_out, name))

    for name in ("THIRD_PARTY_NOTICES.md", "THIRD_PARTY_NOTICES.ru.md"):
        source = os.path.join(PROJECT, name)
        if not os.path.isfile(source):
            raise SystemExit("error: %s not found" % source)
        shutil.copy2(source, os.path.join(out, name))
    licenses = os.path.join(PROJECT, "LICENSES")
    if not os.path.isdir(licenses):
        raise SystemExit("error: %s not found" % licenses)
    shutil.copytree(licenses, os.path.join(out, "LICENSES"))

    print("pack: %d file(s)" % sum(len(names) for _, _, names in os.walk(pack)))
    shutil.copytree(pack, os.path.join(out, "pack"),
                    ignore=shutil.ignore_patterns(*SKIP_DIRS))

    if args.no_python:
        print("python: skipped")
    else:
        count = copy_python(args.python, os.path.join(out, "python"))
        print("python: %d files" % count)

    required = [
        os.path.join("tools", "builder", "build_game.py"),
        os.path.join("tools", "check_ru.py"),
        os.path.join("tools", "switch_language.ps1"),
        os.path.join("tools", "ru", "coalx.py"),
        os.path.join("tools", "ru", "pkg.py"),
        os.path.join("tools", "ru", "lzo1x.py"),
        os.path.join("port", PORT_EXE),
        os.path.join("port", TOML_NAME),
        os.path.join("pack", "manifest.json"),
        os.path.join("examples", TOML_NAME),
        "THIRD_PARTY_NOTICES.md",
        os.path.join("LICENSES", "ReXGlue-LICENSE.txt"),
    ]
    if not args.no_python:
        required.append(os.path.join("python", "python.exe"))
    missing = [name for name in required
               if not os.path.isfile(os.path.join(out, name))]
    if missing:
        raise SystemExit("error: payload is missing %s" % ", ".join(missing))

    total = sum(os.path.getsize(os.path.join(root, name))
                for root, _, names in os.walk(out) for name in names)
    print("payload: %.1f MB -> %s" % (total / 1048576.0, out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
