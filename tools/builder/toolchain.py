#!/usr/bin/env python3
"""Locate external tools used by the DOTM builder.

The builder does not redistribute Visual Studio or the ReXGlue SDK.
It only uses copies that the user installed or placed in tools/builder/tools.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

BUILDER = Path(__file__).resolve().parent
PROJECT = BUILDER.parent.parent


def _first_file(*candidates: str | Path | None) -> str | None:
    for item in candidates:
        if not item:
            continue
        path = Path(item)
        if path.is_file():
            return str(path)
    return None


def _which(name: str) -> str | None:
    return shutil.which(name)


def find_sevenzip(explicit: str | None = None) -> str | None:
    return _first_file(
        explicit,
        os.environ.get("SEVENZIP"),
        BUILDER / "tools" / "7z.exe",
        PROJECT / "tools" / "7z.exe",
        r"C:\Program Files\7-Zip\7z.exe",
        r"C:\Program Files (x86)\7-Zip\7z.exe",
        _which("7z"),
    )


def find_rexsdk(explicit: str | None = None) -> str | None:
    candidates = [
        explicit,
        os.environ.get("REXSDK_DIR"),
        BUILDER / "vendor" / "rexglue-sdk-0.15.0" / "win-amd64",
        PROJECT.parent / "rexglue-sdk-0.15.0" / "win-amd64",
    ]
    for item in candidates:
        if item and Path(item).is_dir():
            return str(Path(item))
    return None


def find_vs(explicit: str | None = None) -> str | None:
    if explicit and Path(explicit).is_dir():
        return str(Path(explicit))
    env = os.environ.get("VS_PATH") or os.environ.get("VSINSTALLDIR")
    if env and (Path(env) / "VC" / "Auxiliary" / "Build" / "vcvars64.bat").is_file():
        return str(Path(env))
    vswhere = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / \
        "Microsoft Visual Studio" / "Installer" / "vswhere.exe"
    if vswhere.is_file():
        try:
            result = subprocess.run(
                [str(vswhere), "-latest", "-products", "*",
                 "-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                 "-property", "installationPath"],
                capture_output=True, text=True, timeout=20, check=False)
            path = result.stdout.strip().splitlines()
            if path and (Path(path[0]) / "VC" / "Auxiliary" / "Build" /
                         "vcvars64.bat").is_file():
                return path[0]
        except OSError:
            pass
    for item in (
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) /
        "Microsoft Visual Studio" / "2022" / "Community",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) /
        "Microsoft Visual Studio" / "2022" / "Professional",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) /
        "Microsoft Visual Studio" / "2022" / "Enterprise",
    ):
        if (item / "VC" / "Auxiliary" / "Build" / "vcvars64.bat").is_file():
            return str(item)
    return None


def find_cmake(vs: str | None = None) -> str | None:
    candidates = [_which("cmake")]
    if vs:
        root = Path(vs)
        candidates.append(root / "Common7" / "IDE" / "CommonExtensions" /
                          "Microsoft" / "CMake" / "CMake" / "bin" / "cmake.exe")
    return _first_file(*candidates)


def find_clang(vs: str | None = None) -> str | None:
    candidates = [_which("clang")]
    if vs:
        root = Path(vs)
        candidates.append(root / "VC" / "Tools" / "Llvm" / "x64" / "bin" /
                          "clang.exe")
    return _first_file(*candidates)


def find_python() -> str:
    return (os.environ.get("PYTHON", "") or sys.executable or
            shutil.which("py") or shutil.which("python") or "")


def find_windows_sdk() -> tuple[str | None, str | None]:
    sdk = os.environ.get("WINSDK")
    arch = os.environ.get("WINSDKARCH")
    if sdk and arch and Path(sdk).is_dir() and Path(arch).is_dir():
        return sdk, arch
    for base in (PROJECT.parent,):
        sdk_path = Path(base) / "winsdk" / "sdk"
        arch_path = Path(base) / "winsdk" / "sdkx64"
        if sdk_path.is_dir() and arch_path.is_dir():
            return str(sdk_path), str(arch_path)
    return None, None


def check(need_build: bool = False) -> tuple[dict, list[str], list[str]]:
    visual_studio = find_vs()
    info = {
        "python": find_python(),
        "sevenzip": find_sevenzip(),
        "rexsdk": find_rexsdk(),
        "visual_studio": visual_studio,
        "cmake": find_cmake(visual_studio),
        "clang": find_clang(visual_studio),
        "winsdk": find_windows_sdk(),
    }
    errors = []
    warnings = []
    if not info["python"]:
        errors.append("Python not found; use the portable runtime or install Python 3.11+")
    if need_build:
        if not info["rexsdk"]:
            errors.append("ReXGlue SDK 0.15.0 not found; set REXSDK_DIR")
        if not info["visual_studio"]:
            errors.append("Visual Studio C++ tools not found; set VS_PATH")
        if not info["cmake"]:
            errors.append("CMake not found")
        if not info["clang"]:
            errors.append("clang not found")
    if not info["sevenzip"]:
        warnings.append("7-Zip not found; only needed to build an SFX setup")
    return info, errors, warnings
