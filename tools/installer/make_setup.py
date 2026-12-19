#!/usr/bin/env python3
"""Assemble a self-extracting DOTM setup from a payload and the launcher.

The archive contains DotmSetup.exe at its root and the payload folder next to
it. The payload carries the prebuilt port, the port patches plan (portplan), the
localization plan (ruplan) or the legacy delta pack, the installer scripts
and a small Python runtime, but no game image, default.xex or extracted game
data. The 7-Zip SFX prefix is
prepended so the result is a single .exe that unpacks to a temporary folder
and runs DotmSetup.exe.

Example:
    py -3 tools/installer/make_setup.py --payload payload --out DOTM_Installer.exe

Requires 7-Zip (7z.exe). Pass --sevenzip if it is not on PATH.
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
DEFAULT_LAUNCHER = os.path.join(HERE, "DotmSetup.exe")
DEFAULT_PREFIX = os.path.join(HERE, "sfx_prefix.bin")
ARCHIVE_NAME = "payload.7z"
FORBIDDEN_SUFFIXES = (".xex", ".xxx", ".iso", ".bik", ".xbe")
FORBIDDEN_NAMES = ("default.xex", "dotm_setup.exe", "dotm_setup.zip")
TRACE_MARKERS = (b"soilwork", b"dotm_buildertest",
                 b"d:\\projects\\transformers",
                 b"c:\\users\\soilwork")


def find_7z(explicit: str | None) -> str:
    candidates = [explicit, os.environ.get("SEVENZIP"), shutil.which("7z"),
                  shutil.which("7za"),
                  r"C:\Program Files\7-Zip\7z.exe",
                  r"C:\Program Files (x86)\7-Zip\7z.exe"]
    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            return candidate
    raise SystemExit("error: 7z.exe not found; install 7-Zip or pass --sevenzip")


def run(cmd: list[str], cwd: str | None = None) -> subprocess.CompletedProcess:
    result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if result.returncode != 0:
        sys.stderr.write(result.stdout)
        sys.stderr.write(result.stderr)
        raise SystemExit("error: command failed (%d): %s"
                         % (result.returncode, " ".join(cmd)))
    return result


def file_hash(path: str, name: str) -> str:
    digest = hashlib.new(name)
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def audit_payload(payload: str) -> None:
    for root, dirs, names in os.walk(payload):
        dirs[:] = [name for name in dirs if name not in ("__pycache__", ".git")]
        for name in names:
            path = os.path.join(root, name)
            lower = name.lower()
            if (lower in FORBIDDEN_NAMES
                    or lower.endswith(FORBIDDEN_SUFFIXES)
                    or lower.startswith("coalesced.")):
                raise SystemExit("error: payload contains game data: %s" % path)
            try:
                with open(path, "rb") as handle:
                    probe = handle.read().lower()
            except OSError as exc:
                raise SystemExit("error: cannot read %s: %s" % (path, exc))
            for marker in TRACE_MARKERS:
                if marker in probe:
                    raise SystemExit("error: payload contains a local path trace "
                                     "(%s): %s" % (marker.decode("ascii"), path))
    toml = os.path.join(payload, "port", "transformers_dotm.toml")
    with open(toml, encoding="utf-8") as handle:
        text = handle.read()
    if "{{GAME_ROOT}}" not in text:
        raise SystemExit("error: payload TOML has an absolute game root; stage "
                         "the example template instead")
    for marker in ("C:\\Users", "D:\\", "Soilwork"):
        if marker.lower() in text.lower():
            raise SystemExit("error: payload TOML contains a local path: %s" % marker)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--payload", required=True,
                        help="payload folder made by tools/make_payload.py")
    parser.add_argument("--launcher", default=DEFAULT_LAUNCHER,
                        help="DotmSetup.exe (default: next to this script)")
    parser.add_argument("--prefix", default=DEFAULT_PREFIX,
                        help="7-Zip SFX prefix (default: next to this script)")
    parser.add_argument("--out", default="DOTM_Setup.exe", help="output setup")
    parser.add_argument("--zip-out",
                        help="companion zip with the setup (default: <out>.zip)")
    parser.add_argument("--no-zip", action="store_true",
                        help="do not create the companion zip")
    parser.add_argument("--sevenzip", help="path to 7z.exe")
    parser.add_argument("--force", action="store_true",
                        help="overwrite the output file if it exists")
    parser.add_argument("--keep-staging", action="store_true",
                        help="keep the temporary staging folder")
    args = parser.parse_args(argv)

    payload = os.path.abspath(args.payload)
    launcher = os.path.abspath(args.launcher)
    prefix_path = os.path.abspath(args.prefix)
    out = os.path.abspath(args.out)

    if not os.path.isdir(payload):
        raise SystemExit("error: payload not found: %s" % payload)
    for required in (os.path.join("port", "transformers_dotm.exe"),
                     os.path.join("port", "transformers_dotm.toml"),
                     os.path.join("tools", "builder", "build_game.py"),
                     os.path.join("python", "python.exe")):
        if not os.path.isfile(os.path.join(payload, required)):
            raise SystemExit("error: payload is missing %s" % required)
    has_ruplan = os.path.isfile(os.path.join(payload, "ruplan", "manifest.json"))
    has_portplan = os.path.isfile(os.path.join(payload, "portplan",
                                               "manifest.json"))
    has_pack = os.path.isfile(os.path.join(payload, "pack", "manifest.json"))
    if not has_ruplan and not has_pack:
        raise SystemExit("error: payload has neither ruplan/manifest.json "
                         "nor pack/manifest.json")
    if has_ruplan and not has_portplan:
        raise SystemExit("error: payload is missing portplan/manifest.json")
    if has_ruplan:
        for required in ("ruplan.py", "subsrewrite.py", "upkprops.py"):
            folder = "builder" if required == "ruplan.py" else "ru"
            if not os.path.isfile(os.path.join(payload, "tools", folder,
                                               required)):
                raise SystemExit("error: payload is missing tools/%s/%s"
                                 % (folder, required))
    audit_payload(payload)
    if not os.path.isfile(launcher):
        raise SystemExit("error: launcher not found: %s" % launcher)
    if not os.path.isfile(prefix_path):
        raise SystemExit("error: SFX prefix not found: %s" % prefix_path)
    if os.path.exists(out) and not args.force:
        raise SystemExit("error: %s already exists (use --force)" % out)

    zip_out = None
    if not args.no_zip:
        zip_out = (os.path.abspath(args.zip_out) if args.zip_out
                   else os.path.splitext(out)[0] + ".zip")
        if os.path.normcase(zip_out) == os.path.normcase(out):
            raise SystemExit("error: --zip-out must differ from --out")
        if os.path.exists(zip_out) and not args.force:
            raise SystemExit("error: %s already exists (use --force)" % zip_out)
        if not os.path.isdir(os.path.dirname(zip_out)):
            raise SystemExit("error: output folder not found: %s"
                             % os.path.dirname(zip_out))

    prefix = open(prefix_path, "rb").read()
    if b";!@Install@!UTF-8!" not in prefix or b'RunProgram="DotmSetup.exe"' not in prefix:
        raise SystemExit("error: %s does not look like the DotmSetup SFX prefix"
                         % prefix_path)

    sevenzip = find_7z(args.sevenzip)
    staging = tempfile.mkdtemp(prefix="dotm_setup_")
    try:
        shutil.copy2(launcher, os.path.join(staging, "DotmSetup.exe"))
        shutil.copytree(payload, os.path.join(staging, "payload"))
        archive = os.path.join(staging, ARCHIVE_NAME)

        run([sevenzip, "a", "-t7z", "-mx=9", "-ms=on", archive,
             "DotmSetup.exe", "payload"], cwd=staging)
        result = run([sevenzip, "l", "-ba", archive])
        listing = result.stdout.replace("\\", "/")
        required_archive = [
            "DotmSetup.exe", "payload/port/transformers_dotm.exe",
            "payload/python/python.exe",
            "payload/tools/builder/build_game.py",
            "payload/tools/switch_language.ps1",
            "payload/tools/ru/coalx.py",
            "payload/THIRD_PARTY_NOTICES.md",
            "payload/LICENSES/ReXGlue-LICENSE.txt",
        ]
        if has_ruplan:
            required_archive.extend([
                "payload/portplan/manifest.json",
                "payload/ruplan/manifest.json",
                "payload/tools/builder/ruplan.py",
                "payload/tools/ru/subsrewrite.py",
                "payload/tools/ru/upkprops.py",
            ])
        else:
            required_archive.append("payload/pack/manifest.json")
        for name in required_archive:
            if name not in listing:
                raise SystemExit("error: archive is missing %s" % name)

        with open(out, "wb") as handle:
            handle.write(prefix)
            with open(archive, "rb") as source:
                shutil.copyfileobj(source, handle, 1 << 20)

        run([sevenzip, "t", out])

        size = os.path.getsize(out)
        print("setup: %s" % out)
        print("size:  %d bytes (%.1f MB)" % (size, size / 1048576.0))
        print("md5:   %s" % file_hash(out, "md5"))
        print("sha256:%s" % file_hash(out, "sha256"))

        if zip_out:
            if os.path.exists(zip_out):
                os.remove(zip_out)
            out_dir = os.path.dirname(out) or os.getcwd()
            run([sevenzip, "a", "-tzip", "-mx=0", zip_out,
                 os.path.basename(out)], cwd=out_dir)
            result = run([sevenzip, "l", "-ba", zip_out])
            if os.path.basename(out) not in result.stdout.replace("\\", "/"):
                raise SystemExit("error: zip is missing %s" % os.path.basename(out))
            zip_size = os.path.getsize(zip_out)
            print("zip:   %s" % zip_out)
            print("zip size:  %d bytes (%.1f MB)"
                  % (zip_size, zip_size / 1048576.0))
            print("zip sha256:%s" % file_hash(zip_out, "sha256"))
        return 0
    finally:
        if args.keep_staging:
            print("staging kept: %s" % staging)
        else:
            shutil.rmtree(staging, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
