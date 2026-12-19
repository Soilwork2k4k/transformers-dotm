#!/usr/bin/env python3
"""Stage and pack the builder edition (source build, no game data).

The archive contains the port sources, the port patches plan, the
localization plan and the toolchain scripts. It never contains ISO, xex, *.xxx, Coalesced.*, the
prebuilt port or the delta pack from the public installer.

Example:
    py -3 tools/make_builder.py
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from make_payload import copy_python  # noqa: E402

ROOT_FILES = ("BuildDotm.cmd", "README_BUILDER.md", "README_BUILDER.en.md",
              "LICENSE", "THIRD_PARTY_NOTICES.md", "THIRD_PARTY_NOTICES.ru.md")
BUILD_FILES = ("CMakeLists.txt", "CMakePresets.json", "build.cmd",
               "check_env.cmd", "transformers_dotm_manifest.toml")
BUILDER_MODULES = ("build_game.py", "builder_launch.py", "port_files.py",
                   "toolchain.py", "ui_strings.py", "ruplan.py", "delta.py")
RU_MODULES = ("coalx.py", "pkg.py", "lzo1x.py", "subsrewrite.py",
              "upkprops.py")
TOOL_FILES = ("check_ru.py", "configure_manifest.py", "patch_xex.py",
              "patch_render_540p.cmake", "switch_language.ps1", "xdvdfs.py")
SKIP_DIRS = {"__pycache__", ".git", "out", "generated", "payload",
             "payload_builder", "dist", "dist_builder", "_build", "pack",
             "logs", ".pytest_cache"}
FORBIDDEN_SUFFIXES = (".xex", ".xxx", ".iso", ".bik", ".xbe")
FORBIDDEN_NAMES = ("default.xex", "dotm_setup.exe", "dotm_setup.zip")


def copy_file(source: str, target: str) -> None:
    if not os.path.isfile(source):
        raise SystemExit("error: missing %s" % source)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    shutil.copy2(source, target)


def copy_tree(source: str, target: str) -> int:
    count = 0
    for root, dirs, names in os.walk(source):
        dirs[:] = [name for name in dirs if name not in SKIP_DIRS]
        rel = os.path.relpath(root, source)
        destination = target if rel == "." else os.path.join(target, rel)
        os.makedirs(destination, exist_ok=True)
        for name in names:
            if name.lower().endswith((".pyc", ".pyo", ".log")):
                continue
            copy_file(os.path.join(root, name), os.path.join(destination, name))
            count += 1
    return count


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=os.path.join(PROJECT, "dist_builder",
                                                      "DOTM_Builder"))
    parser.add_argument("--zip", default=os.path.join(PROJECT, "dist_builder",
                                                      "DOTM_Builder.zip"))
    parser.add_argument("--plan", default=os.path.join(PROJECT,
                                                       "payload_builder", "ruplan"))
    parser.add_argument("--portplan", default=os.path.join(PROJECT,
                                                           "payload_builder",
                                                           "portplan"))
    parser.add_argument("--python", default=sys.base_prefix,
                        help="Python installation to bundle")
    parser.add_argument("--no-python", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)

    plan = os.path.abspath(args.plan)
    if not os.path.isfile(os.path.join(plan, "manifest.json")):
        raise SystemExit("error: ruplan not found: %s" % plan)
    portplan = os.path.abspath(args.portplan)
    if not os.path.isfile(os.path.join(portplan, "manifest.json")):
        raise SystemExit("error: portplan not found: %s" % portplan)
    out = os.path.abspath(args.out)
    if os.path.exists(out):
        if not args.force:
            raise SystemExit("error: %s exists (use --force)" % out)
        shutil.rmtree(out)
    os.makedirs(out)

    for name in ROOT_FILES:
        copy_file(os.path.join(PROJECT, name), os.path.join(out, name))
    for name in BUILD_FILES:
        copy_file(os.path.join(PROJECT, name), os.path.join(out, name))
    copy_tree(os.path.join(PROJECT, "src"), os.path.join(out, "src"))
    copy_tree(os.path.join(PROJECT, "examples"), os.path.join(out, "examples"))
    copy_tree(os.path.join(PROJECT, "assets"), os.path.join(out, "assets"))
    copy_tree(os.path.join(PROJECT, "LICENSES"), os.path.join(out, "LICENSES"))

    for name in BUILDER_MODULES:
        copy_file(os.path.join(PROJECT, "tools", "builder", name),
                  os.path.join(out, "tools", "builder", name))
    for name in RU_MODULES:
        copy_file(os.path.join(PROJECT, "tools", "ru", name),
                  os.path.join(out, "tools", "ru", name))
    for name in TOOL_FILES:
        copy_file(os.path.join(PROJECT, "tools", name),
                  os.path.join(out, "tools", name))

    portplan_files = copy_tree(portplan, os.path.join(out, "portplan"))
    print("portplan: %d file(s)" % portplan_files)
    plan_files = copy_tree(plan, os.path.join(out, "ruplan"))
    print("ruplan: %d file(s)" % plan_files)

    if args.no_python:
        print("python: skipped")
    else:
        count = copy_python(args.python, os.path.join(out, "python"))
        print("python: %d files" % count)

    problems = []
    for root, _, names in os.walk(out):
        for name in names:
            lower = name.lower()
            if lower in FORBIDDEN_NAMES or lower.endswith(FORBIDDEN_SUFFIXES):
                problems.append(os.path.join(root, name))
            if lower.startswith("coalesced."):
                problems.append(os.path.join(root, name))
    if problems:
        for item in problems:
            print("error: forbidden game data:", item)
        return 1

    zip_path = os.path.abspath(args.zip)
    os.makedirs(os.path.dirname(zip_path), exist_ok=True)
    if os.path.exists(zip_path):
        os.remove(zip_path)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for root, dirs, names in os.walk(out):
            dirs.sort()
            for name in sorted(names):
                path = os.path.join(root, name)
                rel = os.path.relpath(path, os.path.dirname(out))
                archive.write(path, rel)
    total = sum(os.path.getsize(os.path.join(root, name))
                for root, _, names in os.walk(out) for name in names)
    print("builder: %.1f MB -> %s" % (total / 1048576.0, out))
    print("archive: %.1f MB -> %s" % (os.path.getsize(zip_path) / 1048576.0,
                                      zip_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
