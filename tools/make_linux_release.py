#!/usr/bin/env python3
"""Build the Linux release tarball with the prebuilt port and installer scripts.

The archive carries the Linux port binary and its shared libraries, the
portplan/ruplan patch plans, the installer scripts and notices. It never
carries the ISO, default.xex or extracted game data: the installer extracts
those from the player's own copy at install time.

Example:
    py -3 tools/make_linux_release.py --port-dir "D:\\build-linux" --out-dir dist_linux
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import sys
import tarfile
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "builder"))

from port_files import LINUX_EXE, TOML_NAME, copy_port, prepare_toml  # noqa: E402

DEFAULT_NAME = "DOTM_Linux_beta_0.2"
VERSION_LABEL = "Linux beta 0.2"
BUILDER_MODULES = ("build_game.py", "port_files.py", "delta.py", "toolchain.py",
                   "ui_strings.py", "ruplan.py")
TOOL_FILES = ("check_ru.py", "xdvdfs.py")
RU_MODULES = ("coalx.py", "pkg.py", "lzo1x.py", "subsrewrite.py", "upkprops.py")
NOTICES = ("THIRD_PARTY_NOTICES.md", "THIRD_PARTY_NOTICES.ru.md")
DOCS = ("README_LINUX.md", "README_LINUX.en.md")
FORBIDDEN_EXTENSIONS = (".xex", ".iso", ".xxx", ".int", ".bik")
FORBIDDEN_NEEDLES = (b"D:/Temp", b"D:\\Temp", b"dotm_cross", b"Soilwork",
                     b"projects/transformers", b"projects\\transformers")
EXECUTABLE_FILES = {"Install.sh", "port/" + LINUX_EXE}
EXECUTABLE_EXTENSIONS = (".so",)
TEXT_SUFFIXES = (".md", ".py", ".sh", ".toml", ".txt", ".json")

INSTALL_SH = """#!/bin/sh
# DOTM Linux installer wrapper. Usage: ./Install.sh <game.iso> <install-folder> [ru|original]
set -eu

DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

if [ "$#" -lt 2 ] || [ "$#" -gt 3 ]; then
  echo "Usage: ./Install.sh <game.iso> <install-folder> [ru|original]" >&2
  echo "  ru       - Russian localization (default)" >&2
  echo "  original - stock language files" >&2
  exit 2
fi

ISO=$1
OUT=$2
MODE=${3:-ru}

case "$MODE" in
  ru|original) ;;
  *)
    echo "Mode must be ru or original, got: $MODE" >&2
    exit 2
    ;;
esac

PY=python3
if ! command -v "$PY" >/dev/null 2>&1; then
  echo "python3 not found. Install Python 3.11 or newer." >&2
  exit 1
fi
if ! "$PY" -c "import tomllib" >/dev/null 2>&1; then
  echo "Python 3.11 or newer is required (tomllib is missing)." >&2
  exit 1
fi

exec "$PY" "$DIR/tools/builder/build_game.py" install \\
  --iso "$ISO" \\
  --out "$OUT" \\
  --port-dir "$DIR/port" \\
  --portplan "$DIR/portplan" \\
  --ruplan "$DIR/ruplan" \\
  --mode "$MODE"
"""


def sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def copy_file(source: str, target: str) -> None:
    if not os.path.isfile(source):
        raise SystemExit("error: missing %s" % source)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    shutil.copy2(source, target)


def write_text(target: str, text: str) -> None:
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with open(target, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def stage_payload(payload: str, port_dir: str, portplan: str, ruplan: str) -> None:
    os.makedirs(os.path.join(payload, "port"))
    copied = copy_port(port_dir, os.path.join(payload, "port"), PROJECT)
    print("port: %d file(s)" % copied)

    toml_template = os.path.join(PROJECT, "examples", TOML_NAME)
    if not os.path.isfile(toml_template):
        raise SystemExit("error: examples/%s not found" % TOML_NAME)
    write_text(os.path.join(payload, "port", TOML_NAME),
               prepare_toml(toml_template, 12, driver="vulkan"))
    write_text(os.path.join(payload, "examples", TOML_NAME),
               prepare_toml(toml_template, 12, driver="vulkan"))

    for name in BUILDER_MODULES:
        copy_file(os.path.join(HERE, "builder", name),
                  os.path.join(payload, "tools", "builder", name))
    for name in TOOL_FILES:
        copy_file(os.path.join(HERE, name), os.path.join(payload, "tools", name))
    for name in RU_MODULES:
        copy_file(os.path.join(HERE, "ru", name),
                  os.path.join(payload, "tools", "ru", name))

    for name in NOTICES:
        copy_file(os.path.join(PROJECT, name), os.path.join(payload, name))
    for name in DOCS:
        copy_file(os.path.join(PROJECT, name), os.path.join(payload, name))
    licenses = os.path.join(PROJECT, "LICENSES")
    if not os.path.isdir(licenses):
        raise SystemExit("error: %s not found" % licenses)
    shutil.copytree(licenses, os.path.join(payload, "LICENSES"))

    port_files = sum(len(names) for _, _, names in os.walk(portplan))
    shutil.copytree(portplan, os.path.join(payload, "portplan"),
                    ignore=shutil.ignore_patterns("__pycache__"))
    print("portplan: %d file(s)" % port_files)
    plan_files = sum(len(names) for _, _, names in os.walk(ruplan))
    shutil.copytree(ruplan, os.path.join(payload, "ruplan"),
                    ignore=shutil.ignore_patterns("__pycache__"))
    print("ruplan: %d file(s)" % plan_files)

    write_text(os.path.join(payload, "Install.sh"), INSTALL_SH)


def audit_staging(payload: str) -> None:
    problems = []
    for root, _, names in os.walk(payload):
        for name in names:
            path = os.path.join(root, name)
            rel = os.path.relpath(path, payload).replace("\\", "/")
            if name.lower().endswith(FORBIDDEN_EXTENSIONS):
                problems.append("game data file: %s" % rel)
            with open(path, "rb") as handle:
                data = handle.read()
            for needle in FORBIDDEN_NEEDLES:
                if needle in data:
                    problems.append("local path trace %r in %s"
                                    % (needle.decode("ascii", "replace"), rel))
            if name.lower().endswith(".sh") or rel.endswith(".toml"):
                if b"\r\n" in data:
                    problems.append("CRLF line endings in %s" % rel)
    if problems:
        raise SystemExit("error: release audit failed:\n  " + "\n  ".join(problems))


def tar_mode(rel: str, path: str) -> int:
    if rel in EXECUTABLE_FILES or rel.endswith(EXECUTABLE_EXTENSIONS):
        return 0o755
    return 0o644


def build_tarball(payload: str, root_name: str, archive: str) -> None:
    mtime = int(time.time())
    with tarfile.open(archive, "w:gz", compresslevel=6) as tar:
        def add(path: str, arcname: str) -> None:
            rel = os.path.relpath(path, payload).replace("\\", "/")
            info = tarfile.TarInfo(arcname)
            info.uid = 0
            info.gid = 0
            info.uname = ""
            info.gname = ""
            info.mtime = mtime
            if os.path.isdir(path):
                info.type = tarfile.DIRTYPE
                info.mode = 0o755
                tar.addfile(info)
                for name in sorted(os.listdir(path)):
                    add(os.path.join(path, name), arcname + "/" + name)
            else:
                info.type = tarfile.REGTYPE
                info.mode = tar_mode(rel, path)
                info.size = os.path.getsize(path)
                with open(path, "rb") as handle:
                    tar.addfile(info, handle)

        add(payload, root_name)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port-dir", required=True,
                        help="folder with the built Linux transformers_dotm and .so files")
    parser.add_argument("--portplan", default=os.path.join(PROJECT,
                                                           "payload_builder",
                                                           "portplan"),
                        help="port patches plan (default: payload_builder/portplan)")
    parser.add_argument("--ruplan", default=os.path.join(PROJECT, "payload_builder",
                                                         "ruplan"),
                        help="localization plan (default: payload_builder/ruplan)")
    parser.add_argument("--out-dir", default=os.path.join(PROJECT, "dist_linux"),
                        help="output folder (default: dist_linux)")
    parser.add_argument("--name", default=DEFAULT_NAME,
                        help="archive root folder and file stem (default: %s)"
                             % DEFAULT_NAME)
    parser.add_argument("--keep-staging", action="store_true",
                        help="keep the staged payload folder")
    args = parser.parse_args(argv)

    port_dir = os.path.abspath(args.port_dir)
    if not os.path.isfile(os.path.join(port_dir, LINUX_EXE)):
        raise SystemExit("error: %s not found in %s" % (LINUX_EXE, port_dir))
    portplan = os.path.abspath(args.portplan)
    if not os.path.isfile(os.path.join(portplan, "manifest.json")):
        raise SystemExit("error: portplan not found: %s" % portplan)
    ruplan = os.path.abspath(args.ruplan)
    if not os.path.isfile(os.path.join(ruplan, "manifest.json")):
        raise SystemExit("error: ruplan not found: %s" % ruplan)
    if not re.fullmatch(r"[A-Za-z0-9._-]+", args.name):
        raise SystemExit("error: invalid archive name: %s" % args.name)

    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)
    archive = os.path.join(out_dir, args.name + ".tar.gz")

    staging = tempfile.mkdtemp(prefix="dotm_linux_release_")
    try:
        payload = os.path.join(staging, "payload")
        os.makedirs(payload)
        stage_payload(payload, port_dir, portplan, ruplan)
        audit_staging(payload)
        build_tarball(payload, args.name, archive)

        sums = os.path.join(out_dir, "SHA256SUMS.txt")
        archive_hash = sha256(archive)
        with open(sums, "w", encoding="ascii", newline="\n") as handle:
            handle.write("# DOTM %s\n" % VERSION_LABEL)
            handle.write("# size: %d bytes  %s\n"
                         % (os.path.getsize(archive), os.path.basename(archive)))
            handle.write("%s  %s\n" % (archive_hash, os.path.basename(archive)))
        print("archive: %s (%d bytes)" % (archive, os.path.getsize(archive)))
        print("sha256:  %s" % archive_hash)
        print("sums:    %s" % sums)
        return 0
    finally:
        if args.keep_staging:
            print("staging kept: %s" % staging)
        else:
            shutil.rmtree(staging, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
