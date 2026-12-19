#!/usr/bin/env python3
"""Stage the installer payload and build DOTM_Installer.exe + .zip.

The payload carries the prebuilt port, the port patches plan (portplan), the
localization plan (ruplan), the installer scripts, a portable Python runtime,
licenses and notices. It never carries the ISO, default.xex or extracted game
data: the setup extracts those from the player's own copy at install time.

Example:
    py -3 tools/make_installer.py --port-dir "D:\\port\\Binaries" --out dist_installer

The launcher is rebuilt from tools/installer/DotmSetup.cs first; pass
--skip-launcher to reuse the existing tools/installer/DotmSetup.exe.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "builder"))

from make_payload import copy_python  # noqa: E402
from port_files import (  # noqa: E402
    PORT_EXE, TOML_NAME, copy_port, copy_runtime, find_runtime_dir, prepare_toml,
)

BUILDER_MODULES = ("build_game.py", "port_files.py", "delta.py", "toolchain.py",
                   "ui_strings.py", "ruplan.py")
TOOL_FILES = ("check_ru.py", "xdvdfs.py", "switch_language.ps1")
RU_MODULES = ("coalx.py", "pkg.py", "lzo1x.py", "subsrewrite.py", "upkprops.py")
NOTICES = ("THIRD_PARTY_NOTICES.md", "THIRD_PARTY_NOTICES.ru.md")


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


def run(cmd: list[str]) -> None:
    result = subprocess.run(cmd, cwd=PROJECT, capture_output=True, text=True)
    if result.stdout.strip():
        print(result.stdout.rstrip())
    if result.returncode != 0:
        if result.stderr.strip():
            sys.stderr.write(result.stderr.rstrip() + "\n")
        raise SystemExit("error: command failed (%d): %s"
                         % (result.returncode, " ".join(cmd)))


def stage_payload(payload: str, port_dir: str, ruplan: str, python_root: str,
                  no_python: bool, runtime_dir: str | None = None,
                  no_runtime: bool = False,
                  portplan: str | None = None) -> None:
    os.makedirs(os.path.join(payload, "port"))
    copied = copy_port(port_dir, os.path.join(payload, "port"), PROJECT)
    print("port: %d file(s)" % copied)
    if not no_runtime:
        runtime = find_runtime_dir(runtime_dir)
        if runtime:
            added = copy_runtime(runtime, os.path.join(payload, "port"))
            print("MSVC runtime: %d DLL(s)" % added)
        else:
            print("warning: MSVC runtime not found")

    toml_template = os.path.join(PROJECT, "examples", TOML_NAME)
    if not os.path.isfile(toml_template):
        raise SystemExit("error: examples/%s not found" % TOML_NAME)
    with open(os.path.join(payload, "port", TOML_NAME), "w", encoding="utf-8",
              newline="") as handle:
        handle.write(prepare_toml(toml_template, 12))
    os.makedirs(os.path.join(payload, "examples"))
    shutil.copy2(toml_template, os.path.join(payload, "examples", TOML_NAME))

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
    licenses = os.path.join(PROJECT, "LICENSES")
    if not os.path.isdir(licenses):
        raise SystemExit("error: %s not found" % licenses)
    shutil.copytree(licenses, os.path.join(payload, "LICENSES"))

    if portplan:
        port_files = sum(len(names) for _, _, names in os.walk(portplan))
        shutil.copytree(portplan, os.path.join(payload, "portplan"),
                        ignore=shutil.ignore_patterns("__pycache__"))
        print("portplan: %d file(s)" % port_files)
    plan_files = sum(len(names) for _, _, names in os.walk(ruplan))
    shutil.copytree(ruplan, os.path.join(payload, "ruplan"),
                    ignore=shutil.ignore_patterns("__pycache__"))
    print("ruplan: %d file(s)" % plan_files)

    if no_python:
        print("python: skipped")
    else:
        count = copy_python(python_root, os.path.join(payload, "python"))
        print("python: %d files" % count)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port-dir", required=True,
                        help="folder with the built transformers_dotm.exe and DLLs")
    parser.add_argument("--portplan", default=os.path.join(PROJECT,
                                                           "payload_builder",
                                                           "portplan"),
                        help="port patches plan (default: payload_builder/portplan)")
    parser.add_argument("--ruplan", default=os.path.join(PROJECT, "payload_builder",
                                                         "ruplan"),
                        help="localization plan (default: payload_builder/ruplan)")
    parser.add_argument("--python", default=sys.base_prefix,
                        help="Python installation to bundle")
    parser.add_argument("--runtime-dir",
                        help="folder with the MSVC runtime DLLs "
                             "(default: auto-detect Visual Studio redist)")
    parser.add_argument("--no-runtime", action="store_true",
                        help="do not add the MSVC runtime DLLs")
    parser.add_argument("--no-python", action="store_true",
                        help="do not copy Python (local test with system Python)")
    parser.add_argument("--out-dir", default=os.path.join(PROJECT, "dist_installer"),
                        help="output folder (default: dist_installer)")
    parser.add_argument("--skip-launcher", action="store_true",
                        help="reuse tools/installer/DotmSetup.exe")
    parser.add_argument("--sevenzip", help="path to 7z.exe")
    parser.add_argument("--keep-staging", action="store_true",
                        help="keep the staged payload folder")
    args = parser.parse_args(argv)

    port_dir = os.path.abspath(args.port_dir)
    if not os.path.isfile(os.path.join(port_dir, PORT_EXE)):
        raise SystemExit("error: %s not found in %s" % (PORT_EXE, port_dir))
    portplan = os.path.abspath(args.portplan)
    if not os.path.isfile(os.path.join(portplan, "manifest.json")):
        raise SystemExit("error: portplan not found: %s" % portplan)
    ruplan = os.path.abspath(args.ruplan)
    if not os.path.isfile(os.path.join(ruplan, "manifest.json")):
        raise SystemExit("error: ruplan not found: %s" % ruplan)
    python_root = os.path.abspath(args.python)
    if not args.no_python and not os.path.isfile(os.path.join(python_root,
                                                              "python.exe")):
        raise SystemExit("error: %s does not look like a Python installation"
                         % python_root)

    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)
    out_exe = os.path.join(out_dir, "DOTM_Installer.exe")
    out_zip = os.path.join(out_dir, "DOTM_Installer.zip")

    staging = tempfile.mkdtemp(prefix="dotm_installer_")
    try:
        payload = os.path.join(staging, "payload")
        os.makedirs(payload)
        stage_payload(payload, port_dir, ruplan, python_root, args.no_python,
                      args.runtime_dir, args.no_runtime, portplan)

        if not args.skip_launcher:
            run([sys.executable, os.path.join(HERE, "installer", "build_launcher.py")])

        setup_cmd = [
            sys.executable, os.path.join(HERE, "installer", "make_setup.py"),
            "--payload", payload,
            "--out", out_exe,
            "--zip-out", out_zip,
            "--force",
        ]
        if args.sevenzip:
            setup_cmd.extend(["--sevenzip", os.path.abspath(args.sevenzip)])
        run(setup_cmd)

        sums = os.path.join(out_dir, "SHA256SUMS.txt")
        exe_hash = sha256(out_exe)
        zip_hash = sha256(out_zip)
        with open(sums, "w", encoding="ascii", newline="\n") as handle:
            handle.write("# DOTM installer 1.1.6\n")
            handle.write("# size: %d bytes  %s\n"
                         % (os.path.getsize(out_exe), os.path.basename(out_exe)))
            handle.write("# size: %d bytes  %s\n"
                         % (os.path.getsize(out_zip), os.path.basename(out_zip)))
            handle.write("%s  %s\n" % (exe_hash, os.path.basename(out_exe)))
            handle.write("%s  %s\n" % (zip_hash, os.path.basename(out_zip)))
        print("sums:  %s" % sums)
        return 0
    finally:
        if args.keep_staging:
            print("staging kept: %s" % staging)
        else:
            shutil.rmtree(staging, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
