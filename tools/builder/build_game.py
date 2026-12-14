#!/usr/bin/env python3
"""Generate a working DOTM installation from a stock ISO.

This is the local builder used by the no-game-files setup. It extracts the
user's ISO, optionally applies the Russian delta pack, copies or builds the
ReXGlue port, writes the Coalesced digests the port applies at launch, and
creates the shortcut. The original encrypted default.xex is left untouched.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(PROJECT, "tools"))
sys.path.insert(0, HERE)

from delta import apply_delta  # noqa: E402
from port_files import (  # noqa: E402
    PORT_EXE, TOML_NAME, copy_port, copy_runtime, find_runtime_dir, prepare_toml,
)
from ruplan import PlanError, apply_ruplan, load_plan, plan_targets  # noqa: E402
from toolchain import check as check_tools  # noqa: E402
from ui_strings import ensure_ui_strings  # noqa: E402
from xdvdfs import Xdvdfs  # noqa: E402
import toolchain  # noqa: E402

XEX_SIZE = 26_591_232
XEX_NAME = "default.xex"
LANG_FONT = "UI_TransEngineFonts_p.xxx"
STARTUP_INT = "Startup_int.xxx"
STARTUP_RUS = "Startup_RUS.xxx"
LANG_STOCK_DIR = "_lang_stock"
LANG_RUS_DIR = "_lang_rus"
SWITCHER_PS1 = "switch_language.ps1"
SWITCHER_CMD = "SwitchLanguage.cmd"


class BuildError(RuntimeError):
    pass


def md5_file(path: str) -> str:
    digest = hashlib.md5()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha1_file(path: str) -> str:
    digest = hashlib.sha1()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


class Log:
    def __init__(self) -> None:
        self.path = os.path.join(tempfile.gettempdir(), "DOTM_Builder.log")
        open(self.path, "w", encoding="utf-8").close()

    def __call__(self, text: str = "") -> None:
        print(text)
        with open(self.path, "a", encoding="utf-8") as handle:
            handle.write(text + "\n")

    def result(self, ok: bool) -> None:
        self("RESULT: " + ("OK" if ok else "FAIL"))


def run(cmd: list[str], cwd: str | None = None, env: dict | None = None,
        log: Log | None = None) -> subprocess.CompletedProcess:
    if log:
        log("> " + " ".join(cmd))
    result = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True,
                            text=True, check=False)
    if result.returncode != 0:
        if log:
            if result.stdout.strip():
                log(result.stdout.rstrip())
            if result.stderr.strip():
                log(result.stderr.rstrip())
        raise BuildError("command failed (%d): %s" % (result.returncode, " ".join(cmd)))
    return result


def run_streamed(cmd: list[str], cwd: str | None = None,
                 env: dict | None = None, log: Log | None = None) -> None:
    """Run a command with inherited stdio.

    vcvars64.bat captures its own stdout; redirecting the build script output
    leaves INCLUDE/LIB empty and the link step cannot find kernel32.lib.
    """
    if log:
        log("> " + " ".join(cmd))
    result = subprocess.run(cmd, cwd=cwd, env=env, check=False)
    if result.returncode != 0:
        raise BuildError("command failed (%d): %s" % (result.returncode,
                                                      " ".join(cmd)))


def extract_iso(iso: str, out: str, log: Log) -> None:
    if os.path.exists(out) and os.listdir(out):
        raise BuildError("output folder is not empty: %s" % out)
    os.makedirs(out, exist_ok=True)
    log("ISO: %s" % iso)
    log("target: %s" % out)
    image = Xdvdfs(iso)
    try:
        count = image.extract_all(out)
    finally:
        image.close()
    system_update = os.path.join(out, "$SystemUpdate")
    if os.path.isdir(system_update):
        shutil.rmtree(system_update, ignore_errors=True)
    log("extracted: %d file(s)" % count)


def check_xex(out: str, log: Log) -> str:
    xex = os.path.join(out, XEX_NAME)
    if not os.path.isfile(xex):
        raise BuildError("default.xex not found after extraction")
    if os.path.getsize(xex) != XEX_SIZE:
        raise BuildError("default.xex has unexpected size %d; only base TU0 is supported"
                         % os.path.getsize(xex))
    with open(xex, "rb") as handle:
        if handle.read(4) != b"XEX2":
            raise BuildError("default.xex is not an XEX2 image")
    log("xex: %s (left unmodified)" % md5_file(xex))
    return xex


def load_pack(pack: str) -> dict:
    manifest_path = os.path.join(pack, "manifest.json")
    if not os.path.isfile(manifest_path):
        raise BuildError("pack manifest not found: %s" % manifest_path)
    with open(manifest_path, encoding="utf-8") as handle:
        manifest = json.load(handle)
    if manifest.get("format") != 1:
        raise BuildError("unsupported pack format")
    return manifest


def apply_pack(out: str, pack: str, log: Log) -> None:
    manifest = load_pack(pack)
    files = manifest.get("files", [])
    log("applying pack: %d file(s)" % len(files))
    transgame = os.path.join(out, "TransGame")
    for entry in files:
        target_rel = entry["target"]
        target_path = os.path.join(transgame, *target_rel.replace("\\", "/").split("/"))
        patch_path = os.path.join(pack, entry["patch"])
        source_rel = entry.get("source")
        if source_rel:
            source_path = os.path.join(transgame, *source_rel.replace("\\", "/").split("/"))
        else:
            source_path = None
        if source_path and not os.path.isfile(source_path):
            raise BuildError("pack source missing: %s" % source_rel)
        with open(patch_path, "rb") as handle:
            patch = handle.read()
        source = b""
        if source_path:
            with open(source_path, "rb") as handle:
                source = handle.read()
        target = apply_delta(source, patch)
        if len(target) != entry["target_size"]:
            raise BuildError("target size mismatch for %s" % target_rel)
        os.makedirs(os.path.dirname(target_path), exist_ok=True)
        # Replace atomically: language backups may be hardlinks to the old file.
        temp_path = target_path + ".dotmnew"
        try:
            with open(temp_path, "wb") as handle:
                handle.write(target)
            os.replace(temp_path, target_path)
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)
        log("  %s" % target_rel)


def patch_ui_logo(out: str, log: Log) -> None:
    """Apply the one-byte NA -> ZZ logo fallback to the stock UI package.

    The PC branch picks the region logo by name; the stock Xbox package has
    no NA variant under WIN, so the main menu loses the Transformers logo.
    Replacing the region token with ZZ selects the INT logo. Only the chunk
    containing the token is recompressed and the result is round-trip
    verified before it replaces the installed file.
    """
    ui_path = os.path.join(out, "TransGame", "CookedXenon", "UI_FrontEnd_m.xxx")
    if not os.path.isfile(ui_path):
        log("warning: UI_FrontEnd_m.xxx not found; logo fix skipped")
        return
    ru_tools = os.path.join(PROJECT, "tools", "ru")
    if ru_tools not in sys.path:
        sys.path.insert(0, ru_tools)
    try:
        from pkg import Pkg
    except ImportError as exc:
        log("warning: UI package tools unavailable (%s); logo fix skipped" % exc)
        return

    package = Pkg(ui_path)
    image = bytearray(package.decompress())
    marker = b"NA\x00FRA\x00CAN\x00"
    offset = image.find(marker)
    if offset < 0:
        if b"ZZ\x00FRA\x00CAN\x00" in image:
            log("UI logo: already patched")
        else:
            log("warning: UI logo marker not found; logo fix skipped")
        return
    if image.find(marker, offset + 1) >= 0:
        log("warning: UI logo marker is ambiguous; logo fix skipped")
        return

    image[offset:offset + 3] = b"ZZ\x00"
    data = package.rebuild(bytes(image), offset, offset + 3)
    temp_path = ui_path + ".dotmnew"
    try:
        with open(temp_path, "wb") as handle:
            handle.write(data)
        if Pkg(temp_path).decompress() != bytes(image):
            raise BuildError("UI logo patch failed round-trip verification")
        os.replace(temp_path, ui_path)
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)
    log("UI logo: patched (stock menu, NA -> ZZ)")


def is_language_sensitive(target_rel: str) -> bool:
    normalized = target_rel.replace("\\", "/")
    name = normalized.rsplit("/", 1)[-1]
    return (normalized.endswith("_LOC_int.xxx")
            or name in (LANG_FONT, STARTUP_INT))


def link_or_copy(source: str, target: str) -> bool:
    if os.path.exists(target):
        os.remove(target)
    try:
        os.link(source, target)
        return True
    except OSError:
        shutil.copy2(source, target)
        return False


def snapshot_language_files(out: str, targets: list[str], folder: str,
                            log: Log) -> None:
    transgame = os.path.join(out, "TransGame")
    destination = os.path.join(transgame, "CookedXenon", folder)
    os.makedirs(destination, exist_ok=True)
    links = 0
    copies = 0
    for target_rel in targets:
        if not is_language_sensitive(target_rel):
            continue
        source = os.path.join(transgame, *target_rel.replace("\\", "/").split("/"))
        if not os.path.isfile(source):
            raise BuildError("language file missing: %s" % target_rel)
        name = os.path.basename(target_rel.replace("\\", "/"))
        if link_or_copy(source, os.path.join(destination, name)):
            links += 1
        else:
            copies += 1
    log("language %s: %d file(s)%s" % (
        folder, links + copies,
        " (hardlinks)" if copies == 0 else " (%d copy/copies)" % copies))


def snapshot_startup_rus(out: str, log: Log) -> None:
    source = os.path.join(out, "TransGame", "CookedXenon", STARTUP_RUS)
    if not os.path.isfile(source):
        log("warning: %s not found; %s is incomplete"
            % (STARTUP_RUS, LANG_RUS_DIR))
        return
    destination = os.path.join(out, "TransGame", "CookedXenon", LANG_RUS_DIR)
    os.makedirs(destination, exist_ok=True)
    link_or_copy(source, os.path.join(destination, STARTUP_RUS))
    log("language %s: +%s" % (LANG_RUS_DIR, STARTUP_RUS))


def install_language_switcher(out: str, log: Log) -> None:
    source = os.path.join(PROJECT, "tools", SWITCHER_PS1)
    if not os.path.isfile(source):
        raise BuildError("language switcher not found: %s" % source)
    shutil.copy2(source, os.path.join(out, "SwitchLanguage.ps1"))
    command = "\r\n".join((
        "@echo off",
        "powershell -NoProfile -ExecutionPolicy Bypass -File \"%~dp0SwitchLanguage.ps1\" %*",
        "echo.",
        "pause",
        "",
    ))
    with open(os.path.join(out, SWITCHER_CMD), "w", encoding="ascii",
              newline="") as handle:
        handle.write(command)
    log("language switcher: %s" % SWITCHER_CMD)


def write_runtime_hashes(out: str, log: Log) -> None:
    ini = os.path.join(out, "TransGame", "Config", "Xenon", "Cooked",
                       "Coalesced.ini")
    int_file = os.path.join(out, "TransGame", "Localization", "Cooked", "Xenon",
                            "Coalesced.int")
    if not os.path.isfile(ini) or not os.path.isfile(int_file):
        raise BuildError("Coalesced.ini or Coalesced.int missing after pack")
    ini_hash = sha1_file(ini)
    int_hash = sha1_file(int_file)
    with open(os.path.join(out, "dotm_runtime.ini"), "w", encoding="ascii",
              newline="\n") as handle:
        handle.write("ini_sha1=%s\nint_sha1=%s\n" % (ini_hash, int_hash))
    log("Coalesced digests: ini=%s int=%s" % (ini_hash[:12], int_hash[:12]))


def copy_port_tree(out: str, port_dir: str, args, log: Log) -> None:
    binaries = os.path.join(out, "Binaries")
    os.makedirs(binaries, exist_ok=True)
    copied = copy_port(port_dir, binaries, out)
    if not args.no_runtime:
        runtime = find_runtime_dir(args.runtime_dir)
        if runtime:
            added = copy_runtime(runtime, binaries)
            log("MSVC runtime: %d DLL(s)" % added)
        else:
            log("warning: MSVC runtime not found")
    template = os.path.join(port_dir, TOML_NAME)
    if not os.path.isfile(template):
        template = os.path.join(PROJECT, "examples", TOML_NAME)
    if not os.path.isfile(template):
        raise BuildError("TOML template not found")
    text = prepare_toml(template, args.language)
    text = text.replace("{{GAME_ROOT}}", os.path.abspath(out))
    with open(os.path.join(binaries, TOML_NAME), "w", encoding="utf-8",
              newline="") as handle:
        handle.write(text)
    log("port: %d file(s) -> %s" % (copied, binaries))


def duplicate_movies(out: str, log: Log) -> None:
    movies = os.path.join(out, "TransGame", "Movies")
    if not os.path.isdir(movies):
        log("warning: TransGame/Movies not found")
        return
    count = 0
    for name in os.listdir(movies):
        lower = name.lower()
        if not lower.endswith(".bik"):
            continue
        if lower.endswith("_360.bik") or lower.endswith("_360_int.bik"):
            continue
        source = os.path.join(movies, name)
        stem = name[:-4]
        for suffix in ("_360.bik", "_360_INT.bik"):
            target = os.path.join(movies, stem + suffix)
            if not os.path.exists(target):
                shutil.copy2(source, target)
                count += 1
    log("movie copies: %d" % count)


def install_notices(out: str, log: Log) -> None:
    copied = 0
    for name in ("THIRD_PARTY_NOTICES.md", "THIRD_PARTY_NOTICES.ru.md"):
        source = os.path.join(PROJECT, name)
        if os.path.isfile(source):
            shutil.copy2(source, os.path.join(out, name))
            copied += 1
    licenses = os.path.join(PROJECT, "LICENSES")
    if os.path.isdir(licenses):
        shutil.copytree(licenses, os.path.join(out, "LICENSES"), dirs_exist_ok=True)
        copied += sum(len(names) for _, _, names in os.walk(licenses))
    if copied:
        log("third-party notices: %d file(s)" % copied)
    else:
        log("warning: third-party notices not found")


def make_shortcut(out: str, log: Log) -> None:
    exe = os.path.join(out, "Binaries", PORT_EXE)
    if not os.path.isfile(exe):
        log("warning: port exe missing; shortcut not created")
        return
    icon = os.path.join(out, "Binaries", "dotm.ico")
    icon_line = ""
    if os.path.isfile(icon):
        icon_line = "$s.IconLocation='%s';" % icon.replace("'", "''")
    script = (
        "$d=[Environment]::GetFolderPath('Desktop');"
        "$s=(New-Object -ComObject WScript.Shell).CreateShortcut("
        "$d+'\\Transformers Dark of the Moon.lnk');"
        "$s.TargetPath='%s';$s.WorkingDirectory='%s';%s$s.Save()"
        % (exe.replace("'", "''"), os.path.dirname(exe).replace("'", "''"), icon_line)
    )
    result = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy",
                             "Bypass", "-Command", script], capture_output=True,
                            text=True, check=False)
    if result.returncode != 0:
        log("warning: shortcut creation failed: %s" % result.stderr.strip())
    else:
        log("shortcut created")


def build_port(game_root: str, args, log: Log) -> str:
    info, errors, warnings = check_tools(need_build=True)
    for warning in warnings:
        log("warning: " + warning)
    if errors:
        raise BuildError("; ".join(errors))
    env = os.environ.copy()
    env["REXSDK_DIR"] = info["rexsdk"]
    if info["visual_studio"]:
        env["VS_PATH"] = info["visual_studio"]
    if info["winsdk"][0]:
        env["WINSDK"] = info["winsdk"][0]
        env["WINSDKARCH"] = info["winsdk"][1]
    configure = os.path.join(PROJECT, "tools", "configure_manifest.py")
    configure_args = [sys.executable, configure, "--game-root", game_root]
    codegen_dir = None
    if args.xex:
        xex = os.path.abspath(args.xex)
        try:
            inside = os.path.commonpath([xex, game_root]) == game_root
        except ValueError:
            inside = False
        if not inside:
            codegen_dir = os.path.join(game_root, ".dotm_codegen")
            os.makedirs(codegen_dir, exist_ok=True)
            xex = os.path.join(codegen_dir, "default.xex")
            shutil.copy2(os.path.abspath(args.xex), xex)
        configure_args.extend(["--xex", xex])
    try:
        run(configure_args, cwd=PROJECT, log=log)
        log("building port; this may take a long time")
        run_streamed(["cmd", "/c", "build.cmd"], cwd=PROJECT, env=env, log=log)
    finally:
        if codegen_dir:
            shutil.rmtree(codegen_dir, ignore_errors=True)
    port_dir = os.path.join(PROJECT, "out", "build", "win-amd64", "Release")
    if not os.path.isfile(os.path.join(port_dir, PORT_EXE)):
        raise BuildError("port build finished without %s" % PORT_EXE)
    return port_dir


def verify_install(out: str, log: Log) -> None:
    script = os.path.join(PROJECT, "tools", "check_ru.py")
    result = subprocess.run([sys.executable, script, "--game-root", out],
                            capture_output=True, text=True, check=False)
    if result.stdout.strip():
        log(result.stdout.rstrip())
    if result.returncode != 0:
        if result.stderr.strip():
            log(result.stderr.rstrip())
        raise BuildError("check_ru.py failed")


def command_check(args) -> int:
    info, errors, warnings = check_tools(need_build=args.build)
    for key, value in info.items():
        print("%-16s %s" % (key, value or "not found"))
    for warning in warnings:
        print("warning:", warning)
    for error in errors:
        print("error:", error)
    try:
        if args.ruplan:
            plan = load_plan(args.ruplan)
            print("ruplan          %s (%d files)" % (args.ruplan,
                                                    len(plan.get("files", []))))
        else:
            if not args.pack:
                args.pack = os.path.join(HERE, "pack")
            manifest = load_pack(args.pack)
            print("pack            %s (%d files)" % (args.pack,
                                                     len(manifest.get("files", []))))
    except (OSError, BuildError, PlanError) as exc:
        errors.append(str(exc))
        print("error:", exc)
    return 1 if errors else 0


def command_install(args) -> int:
    log = Log()
    ok = False
    try:
        if not args.out:
            raise BuildError("--out is required")
        mode = args.mode
        if mode == "original":
            if args.language not in (None, 1):
                raise BuildError("original mode installs English; switch the "
                                 "language with SwitchLanguage.cmd after install")
            args.language = 1
        else:
            mode = "ru"
            if args.language is None:
                args.language = 12
        out = os.path.abspath(args.out)
        if args.game_root:
            game_root = os.path.abspath(args.game_root)
            if out != game_root:
                raise BuildError("--out and --game-root must be the same in install mode")
        else:
            if not args.iso:
                raise BuildError("--iso or --game-root is required")
            game_root = out
            extract_iso(os.path.abspath(args.iso), out, log)
        log("mode: %s" % ("original (stock language files)"
                          if mode == "original" else "ru (Russian localization)"))

        _, errors, warnings = check_tools(need_build=args.build_port)
        for warning in warnings:
            log("warning: " + warning)
        if errors:
            raise BuildError("; ".join(errors))
        check_xex(game_root, log)

        port_dir = args.port_dir
        if args.build_port and port_dir:
            raise BuildError("use either --build-port or --port-dir")
        if args.build_port:
            port_dir = build_port(game_root, args, log)
        if not port_dir:
            raise BuildError("--port-dir is required unless --build-port is used")
        if not os.path.isfile(os.path.join(os.path.abspath(port_dir), PORT_EXE)):
            raise BuildError("%s not found in --port-dir" % PORT_EXE)

        if mode == "ru":
            if args.ruplan and args.pack:
                raise BuildError("use either --ruplan or --pack")
            if not args.ruplan and not args.pack:
                raise BuildError("--ruplan or --pack is required in ru mode")
            if args.ruplan:
                plan = load_plan(args.ruplan)
                targets = plan_targets(plan)
                snapshot_language_files(game_root, targets, LANG_STOCK_DIR, log)
                apply_ruplan(game_root, os.path.abspath(args.ruplan), log)
                snapshot_language_files(game_root, targets, LANG_RUS_DIR, log)
            else:
                pack = os.path.abspath(args.pack)
                manifest = load_pack(pack)
                targets = [entry["target"] for entry in manifest.get("files", [])]
                snapshot_language_files(game_root, targets, LANG_STOCK_DIR, log)
                apply_pack(game_root, pack, log)
                snapshot_language_files(game_root, targets, LANG_RUS_DIR, log)
            snapshot_startup_rus(game_root, log)
            ensure_ui_strings(game_root, log)
        else:
            patch_ui_logo(game_root, log)
        write_runtime_hashes(game_root, log)
        copy_port_tree(game_root, os.path.abspath(port_dir), args, log)
        install_language_switcher(game_root, log)
        install_notices(game_root, log)
        duplicate_movies(game_root, log)
        if not args.no_shortcut:
            make_shortcut(game_root, log)
        if not args.no_verify:
            verify_install(game_root, log)
        ok = True
        log("installed: %s" % game_root)
        return 0
    except (BuildError, PlanError, OSError, ValueError) as exc:
        log("error: %s" % exc)
        return 1
    finally:
        log.result(ok)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="check tools and pack")
    check.add_argument("--pack", default=None)
    check.add_argument("--ruplan", default=None)
    check.add_argument("--build", action="store_true",
                       help="also require the port build toolchain")

    install = sub.add_parser("install", help="extract, generate, patch and install")
    install.add_argument("--iso", help="stock Xbox 360 ISO (TU0)")
    install.add_argument("--game-root", help="already extracted game folder")
    install.add_argument("--out", help="installation folder")
    install.add_argument("--pack", default=None)
    install.add_argument("--ruplan", default=None,
                         help="Russian localization plan directory")
    install.add_argument("--mode", choices=("ru", "original"), default="ru",
                         help="ru: apply Russian localization; original: keep "
                              "stock language files")
    install.add_argument("--port-dir", help="prebuilt port folder")
    install.add_argument("--build-port", action="store_true",
                         help="compile the port with build.cmd")
    install.add_argument("--xex", help="patched codegen xex for --build-port")
    install.add_argument("--runtime-dir")
    install.add_argument("--no-runtime", action="store_true")
    install.add_argument("--language", type=int, default=None,
                         help="initial user_language (12 for ru mode, 1 for original)")
    install.add_argument("--no-shortcut", action="store_true")
    install.add_argument("--no-verify", action="store_true")

    args = parser.parse_args(argv)
    if args.command == "check":
        return command_check(args)
    return command_install(args)


if __name__ == "__main__":
    raise SystemExit(main())
