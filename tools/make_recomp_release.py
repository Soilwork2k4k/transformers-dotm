#!/usr/bin/env python3
"""Build the RecompLauncher release archives (Windows zip and Linux tarball).

Each archive has one top folder with the wrapper (DOTM.exe or dotm.sh), the
prebuilt port, the setup script, the patch plans, recomplauncher.json and the
release metadata. It never carries the ISO, default.xex or extracted game
data: setup extracts those from the player's own disc at install time.

Example:
    py -3 tools/make_recomp_release.py \
        --win-port-dir out/build/win-amd64/Release \
        --linux-port-dir D:\\build-linux\\port-release \
        --out-dir dist_recomp --version 1.2.0
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "builder"))

from port_files import (  # noqa: E402
    CRT_DLLS, LINUX_EXE, PORT_EXE, TOML_NAME, copy_port, copy_runtime,
    find_runtime_dir, is_linux_port, prepare_toml,
)

BUILDER_MODULES = ("build_game.py", "port_files.py", "delta.py", "toolchain.py",
                   "ui_strings.py", "ruplan.py", "recomp_prepare.py")
TOOL_FILES = ("check_ru.py", "xdvdfs.py")
RU_MODULES = ("coalx.py", "pkg.py", "lzo1x.py", "subsrewrite.py", "upkprops.py")
NOTICES = ("THIRD_PARTY_NOTICES.md", "THIRD_PARTY_NOTICES.ru.md")
DOCS = ("README_RECOMPLAUNCHER.md", "README_RECOMPLAUNCHER.en.md")
FORBIDDEN_EXTENSIONS = (".xex", ".iso", ".xxx", ".int", ".bik", ".xbe")
FORBIDDEN_NEEDLES = (
    b"D:/Temp", b"D:\\Temp", b"dotm_cross", b"projects/transformers",
    b"projects\\transformers", b"C:/Users/Soilwork", b"C:\\Users\\Soilwork",
)
FORBIDDEN_PATTERN = re.compile(rb"Soilwork(?!2k4k)")
FORBIDDEN_PATH_PARTS = ("recompdata/", "recompdata\\")
TEXT_LINE_ENDINGS = (".sh", ".toml")
TOP_LEVEL_TEXT = ("recomplauncher.json", "recomp_release.json")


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


def compile_wrapper(source: str, target: str) -> None:
    csc = os.path.join(os.environ.get("WINDIR", r"C:\Windows"),
                       "Microsoft.NET", "Framework64", "v4.0.30319", "csc.exe")
    if not os.path.isfile(csc):
        csc = os.path.join(os.environ.get("WINDIR", r"C:\Windows"),
                           "Microsoft.NET", "Framework", "v4.0.30319", "csc.exe")
    if not os.path.isfile(csc):
        raise SystemExit("error: csc.exe not found; .NET Framework 4 compiler is needed")
    result = subprocess.run(
        [csc, "/nologo", "/target:winexe", "/optimize+", "/platform:x64",
         "/out:" + target, source],
        capture_output=True, text=True, check=False)
    if result.returncode != 0 or not os.path.isfile(target):
        raise SystemExit("error: wrapper compile failed:\n%s%s"
                         % (result.stdout, result.stderr))


def copy_python(source: str, target: str) -> None:
    if not os.path.isfile(os.path.join(source, "python.exe")):
        raise SystemExit("error: python.exe not found in %s" % source)
    if not os.path.isfile(os.path.join(source, "Lib", "tomllib", "__init__.py")):
        raise SystemExit("error: Lib/tomllib not found in %s" % source)
    shutil.copytree(
        source, target,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"))


def stage_payload(payload: str, platform: str, args) -> None:
    windows = platform == "windows"
    if windows:
        port_source = os.path.abspath(args.win_port_dir)
        if is_linux_port(port_source):
            raise SystemExit("error: %s is a Linux port folder" % port_source)
        if not os.path.isfile(os.path.join(port_source, PORT_EXE)):
            raise SystemExit("error: %s not found in %s" % (PORT_EXE, port_source))
    else:
        if not args.linux_port_dir:
            raise SystemExit("error: --linux-port-dir is required for the Linux build")
        port_source = os.path.abspath(args.linux_port_dir)
        if not is_linux_port(port_source):
            raise SystemExit("error: %s is not a Linux port folder" % port_source)

    port_target = os.path.join(payload, "port")
    os.makedirs(port_target, exist_ok=True)
    empty_game = os.path.join(os.path.dirname(payload), "no_game")
    copied = copy_port(port_source, port_target, empty_game)
    if windows:
        runtime = find_runtime_dir(args.runtime_dir)
        if not runtime:
            raise SystemExit("error: Visual C++ runtime folder not found; pass --runtime-dir")
        added = copy_runtime(runtime, port_target)
        for required in ("vcruntime140.dll", "msvcp140.dll"):
            if not os.path.isfile(os.path.join(port_target, required)):
                raise SystemExit("error: runtime folder %s is missing %s"
                                 % (runtime, required))
        print("windows port: %d file(s), %d runtime DLL(s)" % (copied, added))
    else:
        for name in sorted(os.listdir(port_target)):
            if ".so" in name:
                os.chmod(os.path.join(port_target, name), 0o755)
        os.chmod(os.path.join(port_target, LINUX_EXE), 0o755)
        print("linux port: %d file(s)" % copied)

    template_source = os.path.join(PROJECT, "examples", TOML_NAME)
    if not os.path.isfile(template_source):
        raise SystemExit("error: examples/%s not found" % TOML_NAME)
    driver = None if windows else "vulkan"
    prepared = prepare_toml(template_source, 12, driver=driver)
    write_text(os.path.join(payload, "port", TOML_NAME), prepared)
    write_text(os.path.join(payload, "examples", TOML_NAME), prepared)

    for name in BUILDER_MODULES:
        copy_file(os.path.join(HERE, "builder", name),
                  os.path.join(payload, "tools", "builder", name))
    for name in TOOL_FILES:
        copy_file(os.path.join(HERE, name), os.path.join(payload, "tools", name))
    for name in RU_MODULES:
        copy_file(os.path.join(HERE, "ru", name),
                  os.path.join(payload, "tools", "ru", name))

    shutil.copytree(args.portplan, os.path.join(payload, "portplan"),
                    ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(args.ruplan, os.path.join(payload, "ruplan"),
                    ignore=shutil.ignore_patterns("__pycache__"))

    for name in NOTICES:
        copy_file(os.path.join(PROJECT, name), os.path.join(payload, name))
    licenses = os.path.join(PROJECT, "LICENSES")
    if not os.path.isdir(licenses):
        raise SystemExit("error: %s not found" % licenses)
    shutil.copytree(licenses, os.path.join(payload, "LICENSES"))
    copy_file(os.path.join(PROJECT, "LICENSE"), os.path.join(payload, "LICENSE"))
    for name in DOCS:
        copy_file(os.path.join(PROJECT, name), os.path.join(payload, name))

    copy_file(os.path.join(PROJECT, "recomplauncher.json"),
              os.path.join(payload, "recomplauncher.json"))
    if windows:
        copy_python(os.path.abspath(args.python_dir), os.path.join(payload, "python"))
        compile_wrapper(os.path.join(HERE, "launcher", "DotmLauncher.cs"),
                        os.path.join(payload, "DOTM.exe"))
    else:
        copy_file(os.path.join(HERE, "launcher", "dotm.sh"),
                  os.path.join(payload, "dotm.sh"))
        os.chmod(os.path.join(payload, "dotm.sh"), 0o755)


def compute_build_id(payload: str, platform: str) -> str:
    skip_top = {"recomp_release.json", "python", "dotm.sh", "DOTM.exe"}
    entries = []
    for base, dirs, files in os.walk(payload):
        rel_base = os.path.relpath(base, payload).replace("\\", "/")
        if rel_base == ".":
            dirs[:] = sorted(d for d in dirs if d not in skip_top)
        else:
            dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for name in sorted(files):
            rel = os.path.relpath(os.path.join(base, name), payload).replace("\\", "/")
            if "/" not in rel and rel in skip_top:
                continue
            entries.append(rel)
    entries.sort()
    digest = hashlib.sha256()
    digest.update(("dotm-recomp-v1\0" + platform + "\0").encode("utf-8"))
    for rel in entries:
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        path = os.path.join(payload, *rel.split("/"))
        with open(path, "rb") as handle:
            for chunk in iter(lambda: handle.read(1 << 20), b""):
                digest.update(chunk)
        digest.update(b"\0")
    return digest.hexdigest()[:16]


def audit_staging(payload: str, platform: str) -> None:
    problems = []
    if os.path.exists(os.path.join(payload, "recompdata")):
        problems.append("recompdata folder shipped in the release")
    required = ["recomplauncher.json", "recomp_release.json",
                "port/" + TOML_NAME, "tools/builder/recomp_prepare.py",
                "tools/check_ru.py", "tools/xdvdfs.py",
                "tools/ru/coalx.py", "portplan/manifest.json",
                "ruplan/manifest.json", NOTICES[0], NOTICES[1],
                "README_RECOMPLAUNCHER.md"]
    if platform == "windows":
        required += ["DOTM.exe", "port/" + PORT_EXE, "python/python.exe",
                     "python/Lib/tomllib/__init__.py"]
    else:
        required += ["dotm.sh", "port/" + LINUX_EXE]
    for rel in required:
        if not os.path.isfile(os.path.join(payload, *rel.split("/"))):
            problems.append("missing required file: %s" % rel)

    for root, dirs, names in os.walk(payload):
        for d in dirs:
            if d == "__pycache__":
                rel = os.path.relpath(os.path.join(root, d), payload).replace("\\", "/")
                problems.append("python cache folder: %s" % rel)
        for name in names:
            path = os.path.join(root, name)
            rel = os.path.relpath(path, payload).replace("\\", "/")
            lower = name.lower()
            if lower.endswith(FORBIDDEN_EXTENSIONS):
                problems.append("game data file: %s" % rel)
            if lower.endswith((".pyc", ".pyo")):
                problems.append("compiled python file: %s" % rel)
            for part in FORBIDDEN_PATH_PARTS:
                if rel.lower().startswith(part):
                    problems.append("data folder in release: %s" % rel)
            with open(path, "rb") as handle:
                data = handle.read()
            for needle in FORBIDDEN_NEEDLES:
                if needle in data:
                    problems.append("local path trace %r in %s"
                                    % (needle.decode("ascii", "replace"), rel))
            for match in FORBIDDEN_PATTERN.finditer(data):
                problems.append("local user trace %r in %s"
                                % (match.group(0).decode("ascii", "replace"), rel))
                break
            if (lower.endswith(TEXT_LINE_ENDINGS) or rel in TOP_LEVEL_TEXT) \
                    and b"\r\n" in data:
                problems.append("CRLF line endings in %s" % rel)
    if problems:
        raise SystemExit("error: release audit failed:\n  " + "\n  ".join(problems))


def executable_rel(rel: str) -> bool:
    name = rel.rsplit("/", 1)[-1]
    if rel in ("dotm.sh", "port/" + LINUX_EXE) or ".so" in name:
        return True
    if name.lower().endswith(".dll") or name == "DOTM.exe" or name == "python.exe":
        return True
    return False


def build_zip(payload: str, root_name: str, archive: str) -> None:
    stamp = time.localtime()[:6]
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED,
                         compresslevel=6) as zf:
        def add_dir(arcname: str) -> None:
            info = zipfile.ZipInfo(arcname + "/", date_time=stamp)
            info.create_system = 3
            info.external_attr = (0o040000 | 0o755) << 16
            info.compress_type = zipfile.ZIP_STORED
            zf.writestr(info, b"")

        def add(path: str, arcname: str, rel: str) -> None:
            if os.path.isdir(path):
                add_dir(arcname)
                for name in sorted(os.listdir(path)):
                    child = os.path.join(path, name)
                    child_rel = rel + "/" + name if rel else name
                    add(child, arcname + "/" + name, child_rel)
                return
            mode = 0o755 if executable_rel(rel) else 0o644
            info = zipfile.ZipInfo(arcname, date_time=stamp)
            info.create_system = 3
            info.external_attr = (0o100000 | mode) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            with open(path, "rb") as handle, zf.open(info, "w") as target:
                shutil.copyfileobj(handle, target, 1 << 20)

        add(payload, root_name, "")


def build_tar(payload: str, root_name: str, archive: str) -> None:
    mtime = int(time.time())
    with tarfile.open(archive, "w:gz", compresslevel=6) as tar:
        def add(path: str, arcname: str, rel: str) -> None:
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
                    child = os.path.join(path, name)
                    child_rel = rel + "/" + name if rel else name
                    add(child, arcname + "/" + name, child_rel)
                return
            info.type = tarfile.REGTYPE
            info.mode = 0o755 if executable_rel(rel) else 0o644
            info.size = os.path.getsize(path)
            with open(path, "rb") as handle:
                tar.addfile(info, handle)

        add(payload, root_name, "")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--win-port-dir",
                        default=os.path.join(PROJECT, "out", "build", "win-amd64", "Release"),
                        help="folder with the built Windows port")
    parser.add_argument("--linux-port-dir", default=None,
                        help="folder with the built Linux port and .so files")
    parser.add_argument("--portplan",
                        default=os.path.join(PROJECT, "payload_builder", "portplan"))
    parser.add_argument("--ruplan",
                        default=os.path.join(PROJECT, "payload_builder", "ruplan"))
    parser.add_argument("--python-dir", default=os.path.join(PROJECT, "payload", "python"),
                        help="portable Python 3.11+ runtime for the Windows archive")
    parser.add_argument("--runtime-dir", default=None,
                        help="Visual C++ runtime folder (default: auto-detect)")
    parser.add_argument("--out-dir", default=os.path.join(PROJECT, "dist_recomp"))
    parser.add_argument("--version", default="1.2.0")
    parser.add_argument("--name", default="DOTM")
    parser.add_argument("--platforms", default="windows,linux")
    parser.add_argument("--keep-staging", action="store_true")
    args = parser.parse_args(argv)

    if not re.fullmatch(r"\d+\.\d+\.\d+(?:[-+][A-Za-z0-9.]+)?", args.version):
        raise SystemExit("error: invalid version: %s" % args.version)
    if not re.fullmatch(r"[A-Za-z0-9._-]+", args.name):
        raise SystemExit("error: invalid name: %s" % args.name)
    platforms = [p.strip().lower() for p in args.platforms.split(",") if p.strip()]
    if not platforms or any(p not in ("windows", "linux") for p in platforms):
        raise SystemExit("error: --platforms must be windows, linux or windows,linux")

    args.portplan = os.path.abspath(args.portplan)
    args.ruplan = os.path.abspath(args.ruplan)
    if not os.path.isfile(os.path.join(args.portplan, "manifest.json")):
        raise SystemExit("error: portplan not found: %s" % args.portplan)
    if not os.path.isfile(os.path.join(args.ruplan, "manifest.json")):
        raise SystemExit("error: ruplan not found: %s" % args.ruplan)
    if not os.path.isfile(os.path.join(PROJECT, "recomplauncher.json")):
        raise SystemExit("error: recomplauncher.json not found in the project root")

    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)
    staging = tempfile.mkdtemp(prefix="dotm_recomp_release_")
    archives = []
    try:
        for platform in platforms:
            label = "Windows" if platform == "windows" else "Linux"
            root_name = "%s-v%s-%s-x64" % (args.name, args.version, label)
            payload = os.path.join(staging, platform, root_name)
            os.makedirs(payload)
            stage_payload(payload, platform, args)
            build_id = compute_build_id(payload, platform)
            metadata = {
                "format": 1,
                "name": "Transformers: Dark of the Moon",
                "version": args.version,
                "platform": platform,
                "build_id": build_id,
            }
            write_text(os.path.join(payload, "recomp_release.json"),
                       json.dumps(metadata, indent=2) + "\n")
            audit_staging(payload, platform)
            extension = ".zip" if platform == "windows" else ".tar.gz"
            archive = os.path.join(out_dir, root_name + extension)
            if platform == "windows":
                build_zip(payload, root_name, archive)
            else:
                build_tar(payload, root_name, archive)
            print("build_id (%s): %s" % (platform, build_id))
            print("archive: %s (%d bytes)" % (archive, os.path.getsize(archive)))
            archives.append(archive)
        sums = os.path.join(out_dir, "SHA256SUMS.txt")
        with open(sums, "w", encoding="ascii", newline="\n") as handle:
            handle.write("# DOTM RecompLauncher v%s\n" % args.version)
            for archive in archives:
                handle.write("%s  %s\n" % (sha256(archive), os.path.basename(archive)))
        print("sums: %s" % sums)
        for archive in archives:
            print("%s  %s" % (sha256(archive), os.path.basename(archive)))
        return 0
    finally:
        if args.keep_staging:
            print("staging kept: %s" % staging)
        else:
            shutil.rmtree(staging, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
