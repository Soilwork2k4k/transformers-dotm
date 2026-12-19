"""Copy the ReXGlue port and its runtime files into an installation."""

from __future__ import annotations

import glob
import os
import re
import shutil
import subprocess

PROJECT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PORT_EXE = "transformers_dotm.exe"
LINUX_EXE = "transformers_dotm"
TOML_NAME = "transformers_dotm.toml"
SKIP_DIRS = {"logs", "__pycache__", ".git"}
SKIP_SUFFIXES = (".bak", ".tmp", ".log", ".pdb")
CRT_DLLS = (
    "concrt140.dll",
    "msvcp140.dll",
    "msvcp140_1.dll",
    "msvcp140_2.dll",
    "msvcp140_atomic_wait.dll",
    "msvcp140_codecvt_ids.dll",
    "vcruntime140.dll",
    "vcruntime140_1.dll",
)


def is_skipped(name: str) -> bool:
    lower = name.lower()
    return lower.endswith(SKIP_SUFFIXES) or ".bak_" in lower or ".tmp." in lower


def copy_file(src: str, dst: str) -> None:
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)


def is_linux_port(port_dir: str) -> bool:
    return os.path.isfile(os.path.join(port_dir, LINUX_EXE))


def port_exe_name(port_dir: str) -> str:
    return LINUX_EXE if is_linux_port(port_dir) else PORT_EXE


def find_runtime_dir(explicit: str | None) -> str | None:
    if explicit:
        return explicit if os.path.isdir(explicit) else None

    roots = []
    redist = os.environ.get("VCToolsRedistDir")
    if redist:
        roots.append(os.path.join(redist, "x64"))
        roots.append(redist)

    visual_studios = [os.environ.get("VS_PATH"), os.environ.get("VSINSTALLDIR")]
    vswhere = os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                           "Microsoft Visual Studio", "Installer", "vswhere.exe")
    if os.path.isfile(vswhere):
        try:
            result = subprocess.run(
                [vswhere, "-latest", "-products", "*", "-property", "installationPath"],
                capture_output=True, text=True, timeout=20, check=False)
            visual_studios.extend(result.stdout.splitlines())
        except OSError:
            pass
    for base in (os.environ.get("ProgramFiles", r"C:\Program Files"),
                 os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")):
        visual_studios.extend(glob.glob(os.path.join(
            base, "Microsoft Visual Studio", "*", "*")))
    for vs in visual_studios:
        vs = (vs or "").strip()
        if not vs:
            continue
        roots.append(os.path.join(vs, "VC", "Redist", "MSVC"))
        roots.extend(glob.glob(os.path.join(vs, "VC", "Redist", "MSVC", "*", "x64")))
        roots.extend(glob.glob(os.path.join(vs, "*", "VC", "Redist", "MSVC", "*", "x64")))

    def version_key(path: str) -> tuple[int, ...]:
        parts = re.findall(r"\d+", path)
        return tuple(int(p) for p in parts) if parts else (0,)

    seen = set()
    best = None
    for root in roots:
        if not root or root in seen or not os.path.isdir(root):
            continue
        seen.add(root)
        candidates = glob.glob(os.path.join(root, "Microsoft.VC*.CRT"))
        candidates += glob.glob(os.path.join(root, "*", "x64", "Microsoft.VC*.CRT"))
        for candidate in candidates:
            if not any(os.path.isfile(os.path.join(candidate, dll)) for dll in CRT_DLLS):
                continue
            score = sum(os.path.isfile(os.path.join(candidate, dll)) for dll in CRT_DLLS)
            key = (version_key(candidate), score)
            if best is None or key > best[0]:
                best = (key, candidate)
    return best[1] if best else None


def copy_runtime(runtime_dir: str, dst: str) -> int:
    copied = 0
    for name in CRT_DLLS:
        source = os.path.join(runtime_dir, name)
        if os.path.isfile(source):
            copy_file(source, os.path.join(dst, name))
            copied += 1
    return copied


def prepare_toml(source: str, language: int, driver: str | None = None) -> str:
    with open(source, encoding="utf-8") as handle:
        text = handle.read()

    text, root_count = re.subn(
        r"(?m)^(\s*root\s*=\s*)(['\"])[^'\"]*\2",
        lambda m: "%s%s{{GAME_ROOT}}/Binaries%s" % (m.group(1), m.group(2), m.group(2)),
        text, count=1)
    text, game_count = re.subn(
        r"(?m)^(\s*game_root\s*=\s*)(['\"])[^'\"]*\2",
        lambda m: "%s%s{{GAME_ROOT}}%s" % (m.group(1), m.group(2), m.group(2)),
        text, count=1)
    if root_count != 1 or game_count != 1:
        raise SystemExit(
            "error: %s must contain one [app] root and one [title] game_root line"
            % source)

    text, lang_count = re.subn(
        r"(?m)^(\s*user_language\s*=\s*)\d+[ \t]*$",
        lambda m: "%s%d" % (m.group(1), language), text, count=1)
    if lang_count != 1:
        print("warning: user_language not found in %s; leaving it unchanged" % source)

    if driver:
        text, driver_count = re.subn(
            r"(?m)^(\s*driver\s*=\s*)(['\"])[^'\"]*\2",
            lambda m: "%s%s%s%s" % (m.group(1), m.group(2), driver, m.group(2)),
            text, count=1)
        if driver_count != 1:
            raise SystemExit("error: %s must contain one [gpu] driver line" % source)
        if driver == "vulkan":
            text = re.sub(
                r"(?m)^[ \t]*\[gpu\.d3d12\][ \t]*(?:#[^\r\n]*)?\r?\n"
                r"(?:[ \t]*(?!\[)[^\r\n]*(?:\r?\n|$))*",
                "", text)

    if not re.search(r"(?m)^\s*root\s*=\s*['\"]\{\{GAME_ROOT\}\}/Binaries['\"]", text) or \
            not re.search(r"(?m)^\s*game_root\s*=\s*['\"]\{\{GAME_ROOT\}\}['\"]", text):
        raise SystemExit("error: placeholder substitution failed for %s" % source)
    return text


def copy_port(port_dir: str, dst: str, game_root: str) -> int:
    linux_port = is_linux_port(port_dir)
    exe_name = LINUX_EXE if linux_port else PORT_EXE
    exe = os.path.join(port_dir, exe_name)
    if not os.path.isfile(exe):
        raise SystemExit("error: %s not found in %s" % (exe_name, port_dir))

    copied = 0
    for name in sorted(os.listdir(port_dir)):
        source = os.path.join(port_dir, name)
        if not os.path.isfile(source) or is_skipped(name):
            continue
        if name == TOML_NAME:
            continue
        runtime_file = (name.lower().endswith(".dll") if not linux_port
                        else ".so" in name)
        if runtime_file or name in (exe_name, "texture_quality.cfg", "dotm.ico"):
            copy_file(source, os.path.join(dst, name))
            copied += 1
    if linux_port:
        os.chmod(os.path.join(dst, exe_name), 0o755)
    if not os.path.isfile(os.path.join(dst, "texture_quality.cfg")):
        saved = os.path.join(game_root, "Binaries", "texture_quality.cfg")
        if os.path.isfile(saved):
            copy_file(saved, os.path.join(dst, "texture_quality.cfg"))
            copied += 1
        elif os.path.isfile(os.path.join(game_root, "default.xex")):
            # Fresh installation: default to the full-resolution textures.
            with open(os.path.join(dst, "texture_quality.cfg"), "w",
                      encoding="ascii", newline="\n") as handle:
                handle.write("2\n")
            copied += 1
    if not os.path.isfile(os.path.join(dst, "dotm.ico")):
        for candidate in (os.path.join(PROJECT, "assets", "dotm.ico"),
                          os.path.join(game_root, "Binaries", "dotm.ico")):
            if os.path.isfile(candidate):
                copy_file(candidate, os.path.join(dst, "dotm.ico"))
                copied += 1
                break
    return copied
