#!/usr/bin/env python3
"""Set up the DOTM port for RecompLauncher from the player's own disc image.

Run by the release wrapper (DOTM.exe / dotm.sh) as the setup step:

    recomp_prepare.py --prepare --iso=<game.iso> --data=<data folder> [--mode=ru|original]

It extracts the player's ISO into <data>/game, applies the release's port and
localization plans, installs the prebuilt port into <data>/game/Binaries and
writes a build marker. On later releases the setup step runs again; when the
build is still current it prints `progress 1 Already built` and exits with 0,
and when only the port/template changed it refreshes those files without the
disc image.
"""

from __future__ import annotations

import errno
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import tomllib

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
PROJECT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
sys.path.insert(0, HERE)

from build_game import (  # noqa: E402
    BuildError, XEX_NAME, XEX_SIZE, check_xex, duplicate_movies,
    install_notices, sha1_file, write_runtime_hashes,
)
from check_ru import LANGUAGES  # noqa: E402
from port_files import (  # noqa: E402
    LINUX_EXE, PORT_EXE, TOML_NAME, copy_port, is_linux_port, prepare_toml,
)
from ruplan import PlanError, apply_plan, load_plan  # noqa: E402
from ui_strings import ensure_ui_strings  # noqa: E402
from xdvdfs import Xdvdfs  # noqa: E402

MARKER_NAME = ".dotm_recomp_build.json"
BASE_NAME = ".dotm_recomp_base.json"
SYSTEM_UPDATE = "$SystemUpdate"
FREE_DISK_MARGIN = 512 * 1024 * 1024
MIN_PYTHON = (3, 11)


class WrongInput(Exception):
    pass


class Reporter:
    def __init__(self) -> None:
        self.last_pct = -1.0

    def say(self, text: str = "") -> None:
        print(text, flush=True)

    def progress(self, fraction: float, text: str) -> None:
        fraction = max(0.0, min(1.0, float(fraction)))
        if fraction < 1.0 and self.last_pct >= 0.0:
            fraction = max(fraction, self.last_pct)
            if fraction - self.last_pct < 0.004:
                return
        if fraction >= 1.0:
            line = "progress 1 %s" % text
            fraction = 1.0
        else:
            line = "progress %.3f %s" % (fraction, text)
        print(line, flush=True)
        self.last_pct = fraction


def _one_line(text: str) -> str:
    return " ".join(str(text).split())


def _sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _hash_piece(path: str, start: int, length: int) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        handle.seek(start)
        remaining = length
        while remaining > 0:
            chunk = handle.read(min(1 << 20, remaining))
            if not chunk:
                break
            digest.update(chunk)
            remaining -= len(chunk)
    return digest.hexdigest()


def _image_file_sha256(image: Xdvdfs, rel: str) -> str:
    node = image._lookup(rel)
    if node["is_dir"]:
        raise ValueError("%s is a folder on the disc" % rel)
    digest = hashlib.sha256()
    image._handle.seek(image.partition + node["sector"] * 2048)
    remaining = node["size"]
    while remaining > 0:
        chunk = image._handle.read(min(1 << 20, remaining))
        if not chunk:
            raise EOFError(rel)
        digest.update(chunk)
        remaining -= len(chunk)
    return digest.hexdigest()


def _tree_files(root: str, suffix: str = "") -> list[str]:
    result = []
    for base, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for name in sorted(files):
            if suffix and not name.endswith(suffix):
                continue
            if name.endswith((".pyc", ".pyo")):
                continue
            result.append(os.path.join(base, name))
    return result


def _hash_tree(digest, root: str, label: str) -> None:
    for path in _tree_files(root):
        rel = os.path.relpath(path, root).replace("\\", "/")
        digest.update(label.encode("utf-8"))
        digest.update(b"\0")
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        with open(path, "rb") as handle:
            for chunk in iter(lambda: handle.read(1 << 20), b""):
                digest.update(chunk)
        digest.update(b"\0")


def plan_fingerprint(portplan: str, ruplan: str | None, mode: str) -> str:
    digest = hashlib.sha256()
    _hash_tree(digest, portplan, "portplan")
    names = ["ui_strings.py"]
    if mode == "ru":
        _hash_tree(digest, ruplan, "ruplan")
        names.append("ruplan.py")
    for name in names:
        path = os.path.join(HERE, name)
        digest.update(name.encode("utf-8"))
        with open(path, "rb") as handle:
            digest.update(handle.read())
        digest.update(b"\0")
    if mode == "ru":
        ru_dir = os.path.join(TOOLS, "ru")
        for path in _tree_files(ru_dir, ".py"):
            rel = os.path.relpath(path, ru_dir).replace("\\", "/")
            digest.update(("ru/" + rel).encode("utf-8"))
            digest.update(b"\0")
            with open(path, "rb") as handle:
                digest.update(handle.read())
            digest.update(b"\0")
    return digest.hexdigest()


def _port_fingerprint(port_dir: str) -> str:
    digest = hashlib.sha256()
    for name in sorted(os.listdir(port_dir)):
        path = os.path.join(port_dir, name)
        if not os.path.isfile(path):
            continue
        lower = name.lower()
        if not (name in (PORT_EXE, LINUX_EXE, TOML_NAME, "texture_quality.cfg",
                         "dotm.ico")
                or lower.endswith(".dll") or ".so" in lower):
            continue
        stat = os.stat(path)
        digest.update(("%s\0%d\0%d\0" % (name, stat.st_size,
                                         stat.st_mtime_ns)).encode("utf-8"))
    return digest.hexdigest()


def _release_info(port_dir: str, template_sha: str, plan_fp: str) -> dict:
    path = os.path.join(PROJECT, "recomp_release.json")
    data = None
    if os.path.isfile(path):
        try:
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError) as exc:
            raise BuildError("This release is incomplete: bad release metadata (%s)."
                             % _one_line(exc))
        if not isinstance(data, dict) or data.get("format") != 1:
            raise BuildError("This release is incomplete: bad release metadata.")
    platform = "windows" if os.name == "nt" else "linux"
    if data and data.get("platform") and data.get("platform") != platform:
        raise BuildError("This release is for %s, but setup is running on %s."
                         % (data.get("platform"), platform))
    if not data:
        fallback = _sha256_bytes(("%s|%s|%s|%s" % (
            plan_fp, template_sha, _port_fingerprint(port_dir),
            platform)).encode("utf-8"))[:16]
        data = {"format": 1, "name": "DOTM", "version": "dev",
                "platform": platform, "build_id": "dev-" + fallback}
    if not isinstance(data.get("build_id"), str) or not data["build_id"]:
        raise BuildError("This release is incomplete: missing build id.")
    data["platform"] = platform
    return data


def _load_json(path: str) -> dict | None:
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError, UnicodeDecodeError):
        return None


def _write_json(path: str, data: dict) -> None:
    temp = path + ".tmp"
    try:
        with open(temp, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(data, handle, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.remove(temp)


def _remove_if_exists(path: str) -> None:
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


def _same_identity(data: dict | None, plan_fp: str, mode: str, language: int,
                   platform: str) -> bool:
    return (isinstance(data, dict)
            and data.get("format") == 1
            and data.get("plan_fp") == plan_fp
            and data.get("mode") == mode
            and data.get("language") == language
            and data.get("platform") == platform)


def _is_current(marker: dict | None, release: dict, plan_fp: str, mode: str,
                language: int, platform: str) -> bool:
    return (_same_identity(marker, plan_fp, mode, language, platform)
            and marker is not None
            and marker.get("build_id") == release["build_id"])


def _core_files(game_dir: str, mode: str) -> list[str]:
    token, startup, coalesced, _name = LANGUAGES[12 if mode == "ru" else 1]
    paths = [
        os.path.join(game_dir, XEX_NAME),
        os.path.join(game_dir, "dotm_runtime.ini"),
        os.path.join(game_dir, "TransGame", "Config", "Xenon", "Cooked",
                     "Coalesced.ini"),
        os.path.join(game_dir, "TransGame", "Localization", "Cooked", "Xenon",
                     "Coalesced.int"),
        os.path.join(game_dir, "TransGame", "CookedXenon",
                     "Startup_%s.xxx" % startup),
    ]
    if coalesced != "int":
        paths.append(os.path.join(game_dir, "TransGame", "Localization",
                                  "Cooked", "Xenon",
                                  "Coalesced.%s" % coalesced))
    return paths


def _core_ready(game_dir: str, mode: str) -> bool:
    if not all(os.path.isfile(path) for path in _core_files(game_dir, mode)):
        return False
    xex = os.path.join(game_dir, XEX_NAME)
    try:
        if os.path.getsize(xex) != XEX_SIZE:
            return False
        with open(xex, "rb") as handle:
            if handle.read(4) != b"XEX2":
                return False
        runtime = os.path.join(game_dir, "dotm_runtime.ini")
        hashes = {}
        with open(runtime, encoding="ascii") as handle:
            for line in handle:
                key, _, value = line.strip().partition("=")
                if key:
                    hashes[key] = value.strip()
        ini = os.path.join(game_dir, "TransGame", "Config", "Xenon", "Cooked",
                           "Coalesced.ini")
        int_file = os.path.join(game_dir, "TransGame", "Localization", "Cooked",
                                "Xenon", "Coalesced.int")
        if hashes.get("ini_sha1") != sha1_file(ini):
            return False
        if hashes.get("int_sha1") != sha1_file(int_file):
            return False
    except OSError:
        return False
    return True


def _port_files(game_dir: str) -> list[str]:
    binaries = os.path.join(game_dir, "Binaries")
    exe = os.path.join(binaries, PORT_EXE if os.name == "nt" else LINUX_EXE)
    return [exe, os.path.join(binaries, TOML_NAME)]


def _port_ready(game_dir: str) -> bool:
    return all(os.path.isfile(path) and os.path.getsize(path) > 0
               for path in _port_files(game_dir))


def _iso_signature(path: str, image: Xdvdfs) -> dict:
    size = os.path.getsize(path)
    piece = min(1 << 20, size)
    tail_start = max(0, size - piece)
    return {
        "size": size,
        "head_sha256": _hash_piece(path, 0, piece),
        "tail_sha256": _hash_piece(path, tail_start, piece),
        "partition": image.partition,
        "root_sector": image.root_sector,
        "root_size": image.root_size,
        "root_sha256": _sha256_bytes(image._read(image.root_sector,
                                                 image.root_size)),
    }


def probe_iso(iso: str, plans: list[dict], reporter: Reporter) -> tuple[dict, int]:
    """Check the image before anything is deleted; return signature and size."""
    if not os.path.isfile(iso):
        raise WrongInput("The selected disc image is not there anymore. "
                         "Pick your Xbox 360 .iso again.")
    try:
        image = Xdvdfs(iso)
    except (OSError, ValueError) as exc:
        raise WrongInput("That file is not a raw Xbox 360 disc image (%s). "
                         "Pick the base game's .iso (TU0); Games on Demand "
                         "containers are not supported." % _one_line(exc))
    try:
        if image.root_size > (16 << 20):
            raise WrongInput("This disc image's filesystem is damaged. "
                             "Pick a complete raw Xbox 360 .iso.")
        tree = image.scan_tree()
        node = None
        try:
            node = image._lookup(XEX_NAME)
        except FileNotFoundError:
            pass
        if node is None or node["is_dir"]:
            raise WrongInput("This disc image has no default.xex. Pick the "
                             "disc image of Transformers: Dark of the Moon "
                             "(Xbox 360).")
        if node["size"] != XEX_SIZE:
            raise WrongInput("This disc image is not the supported base game "
                             "(TU0): default.xex is %d bytes instead of %d. "
                             "Title updates and other versions are not "
                             "supported." % (node["size"], XEX_SIZE))
        if image._read(node["sector"], 4) != b"XEX2":
            raise WrongInput("This disc image is not an Xbox 360 game image "
                             "(default.xex is not XEX2).")
        checked = set()
        for plan in plans:
            for entry in plan.get("files", []):
                if entry.get("mode") == "derived":
                    continue
                rel = entry.get("source") or entry["target"]
                iso_rel = "TransGame/" + rel.replace("\\", "/").lstrip("/")
                if iso_rel in checked:
                    continue
                checked.add(iso_rel)
                try:
                    actual = _image_file_sha256(image, iso_rel)
                except (FileNotFoundError, ValueError, EOFError, OSError):
                    raise WrongInput("This disc image is missing %s. Pick the "
                                     "complete base game ISO (TU0)." % rel)
                expected = str(entry.get("stock_sha256", "")).lower()
                if expected and actual != expected:
                    raise WrongInput("This disc image does not match the "
                                     "supported base game (TU0): %s differs. "
                                     "Only the original base disc image works."
                                     % rel)
        total_bytes = sum(entry["size"] for _, entry in tree
                          if not entry["is_dir"])
        signature = _iso_signature(iso, image)
        reporter.say("ISO: %d file(s), %.2f GB" % (
            sum(1 for _, entry in tree if not entry["is_dir"]),
            total_bytes / (1024.0 ** 3)))
        return signature, total_bytes
    except WrongInput:
        raise
    except (OSError, ValueError, EOFError) as exc:
        raise WrongInput("The disc image could not be read (%s). Pick a "
                         "complete raw Xbox 360 .iso." % _one_line(exc))
    finally:
        image.close()


def _dir_size(path: str) -> int:
    total = 0
    for base, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(base, name))
            except OSError:
                pass
    return total


def _enough_space(data_dir: str, game_dir: str, needed: int) -> None:
    try:
        free = shutil.disk_usage(data_dir).free
    except OSError:
        return
    if os.path.isdir(game_dir):
        free += _dir_size(game_dir)
    if free < needed + FREE_DISK_MARGIN:
        raise BuildError(
            "Not enough free disk space to unpack the disc image: need about "
            "%.1f GB free, %.1f GB available. Free some space and run setup "
            "again." % ((needed + FREE_DISK_MARGIN) / 1024.0 ** 3,
                        free / 1024.0 ** 3))


def _toml_string(path: str) -> str:
    if ("'" not in path
            and not any(ord(ch) < 0x20 for ch in path)
            and "\x7f" not in path):
        return "'" + path + "'"
    return json.dumps(path, ensure_ascii=False)


_HEADER_RE = re.compile(r"^\s*\[([^\[\]]+)\]\s*(?:#.*)?$")


def _section_range(lines: list[str], section: str) -> tuple[int, int] | None:
    start = None
    for index, line in enumerate(lines):
        match = _HEADER_RE.match(line)
        if match and match.group(1).strip() == section:
            start = index + 1
            break
    if start is None:
        return None
    end = len(lines)
    for index in range(start, len(lines)):
        if lines[index].lstrip().startswith("["):
            end = index
            break
    return start, end


def _set_toml_key(lines: list[str], section: str, key: str, value: str) -> None:
    span = _section_range(lines, section)
    if span is None:
        if lines and lines[-1].strip():
            lines.append("")
        lines.append("[%s]" % section)
        lines.append("%s = %s" % (key, value))
        return
    start, end = span
    pattern = re.compile(r"^\s*" + re.escape(key) + r"\s*=")
    for index in range(start, end):
        if pattern.match(lines[index]):
            lines[index] = "%s = %s" % (key, value)
            return
    at = end
    while at > start and not lines[at - 1].strip():
        at -= 1
    lines.insert(at, "%s = %s" % (key, value))


def _remove_toml_section(lines: list[str], section: str) -> None:
    start = None
    for index, line in enumerate(lines):
        match = _HEADER_RE.match(line)
        if match and match.group(1).strip() == section:
            start = index
            break
    if start is None:
        return
    end = len(lines)
    for index in range(start + 1, len(lines)):
        if lines[index].lstrip().startswith("["):
            end = index
            break
    del lines[start:end]


def _available_languages(game_dir: str) -> set[int]:
    cooked = os.path.join(game_dir, "TransGame", "CookedXenon")
    loc = os.path.join(game_dir, "TransGame", "Localization", "Cooked",
                       "Xenon")
    result = set()
    for code, (_token, startup, coalesced, _name) in LANGUAGES.items():
        if (os.path.isfile(os.path.join(cooked, "Startup_%s.xxx" % startup))
                and os.path.isfile(os.path.join(loc, "Coalesced.%s" % coalesced))):
            result.add(code)
    return result


def _render_config(template_text: str, saved_text: str | None,
                   game_dir: str, data_dir: str, language_default: int,
                   allow_saved_language: bool, linux_port: bool) -> str:
    parsed = None
    text = None
    if saved_text:
        try:
            normal = saved_text.replace("\r\n", "\n").replace("\r", "\n")
            parsed = tomllib.loads(normal)
            text = normal
        except (tomllib.TOMLDecodeError, UnicodeError):
            parsed = None
            text = None
    if text is None:
        text = template_text.replace("\r\n", "\n").replace("\r", "\n")

    language = language_default
    if allow_saved_language and parsed is not None:
        kernel = parsed.get("kernel")
        current = kernel.get("user_language") if isinstance(kernel, dict) else None
        if isinstance(current, int) and current in _available_languages(game_dir):
            language = current

    lines = text.strip("\n").split("\n") if text.strip() else []
    binaries = os.path.join(game_dir, "Binaries")
    _set_toml_key(lines, "app", "root", _toml_string(binaries))
    _set_toml_key(lines, "app", "log_root",
                  _toml_string(os.path.join(data_dir, "logs")))
    _set_toml_key(lines, "app", "user_root",
                  _toml_string(os.path.join(data_dir, "user")))
    _set_toml_key(lines, "app", "cache_root",
                  _toml_string(os.path.join(data_dir, "cache")))
    _set_toml_key(lines, "title", "game_root", _toml_string(game_dir))
    _set_toml_key(lines, "kernel", "user_language", str(language))
    if linux_port:
        _remove_toml_section(lines, "gpu.d3d12")
        _set_toml_key(lines, "gpu", "driver", "'vulkan'")
    result = "\n".join(lines).rstrip("\n") + "\n"
    try:
        tomllib.loads(result)
    except tomllib.TOMLDecodeError as exc:
        raise BuildError("Could not write the port settings file (%s)."
                         % _one_line(exc))
    return result


def _write_text_atomic(path: str, text: str) -> None:
    temp = path + ".tmp"
    try:
        with open(temp, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.remove(temp)


def install_port_files(game_dir: str, data_dir: str, port_dir: str,
                       template_text: str, language_default: int,
                       allow_saved_language: bool, saved_toml: str | None,
                       saved_cfg: str | None, linux_port: bool,
                       reporter: Reporter) -> None:
    binaries = os.path.join(game_dir, "Binaries")
    os.makedirs(binaries, exist_ok=True)
    for name in os.listdir(binaries):
        path = os.path.join(binaries, name)
        if not os.path.isfile(path):
            continue
        lower = name.lower()
        if (name in (PORT_EXE, LINUX_EXE) or lower.endswith(".dll")
                or ".so" in lower):
            os.remove(path)
    copied = copy_port(port_dir, binaries, game_dir)
    cfg = os.path.join(binaries, "texture_quality.cfg")
    if saved_cfg is not None and saved_cfg.strip() in ("0", "1", "2"):
        _write_text_atomic(cfg, saved_cfg.strip() + "\n")
    elif not os.path.isfile(cfg):
        _write_text_atomic(cfg, "2\n")
    config_text = _render_config(template_text, saved_toml, game_dir, data_dir,
                                 language_default, allow_saved_language,
                                 linux_port)
    _write_text_atomic(os.path.join(binaries, TOML_NAME), config_text)
    reporter.say("port: %d file(s) -> %s" % (copied, binaries))


def verify_install(game_dir: str, reporter: Reporter) -> None:
    script = os.path.join(TOOLS, "check_ru.py")
    result = subprocess.run(
        [sys.executable, script, "--game-root", game_dir],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        check=False)
    for line in (result.stdout or "").splitlines():
        reporter.say(line)
    if result.stderr and result.stderr.strip():
        reporter.say(result.stderr.strip())
    if result.returncode != 0:
        raise BuildError("Installation check failed. Run setup again; if it "
                         "keeps failing, report the setup log.")


def _read_text(path: str) -> str | None:
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError):
        return None


def _base_payload(release: dict, plan_fp: str, mode: str, language: int,
                  platform: str, iso_sig: dict | None) -> dict:
    return {
        "format": 1,
        "name": release["name"],
        "version": release["version"],
        "build_id": release["build_id"],
        "plan_fp": plan_fp,
        "mode": mode,
        "language": language,
        "platform": platform,
        "iso": iso_sig,
        "installed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def refresh_port(game_dir: str, data_dir: str, port_dir: str, template_text: str,
                 release: dict, plan_fp: str, mode: str, language: int,
                 platform: str, iso_sig: dict | None, linux_port: bool,
                 reporter: Reporter) -> None:
    marker = os.path.join(game_dir, MARKER_NAME)
    _remove_if_exists(marker)
    binaries = os.path.join(game_dir, "Binaries")
    saved_toml = _read_text(os.path.join(binaries, TOML_NAME))
    saved_cfg = _read_text(os.path.join(binaries, "texture_quality.cfg"))
    reporter.say("Updating the port files...")
    install_port_files(game_dir, data_dir, port_dir, template_text, language,
                       True, saved_toml, saved_cfg, linux_port, reporter)
    install_notices(game_dir, reporter.say)
    duplicate_movies(game_dir, reporter.say)
    write_runtime_hashes(game_dir, reporter.say)
    reporter.say("Checking the installation...")
    verify_install(game_dir, reporter)
    base = _base_payload(release, plan_fp, mode, language, platform, iso_sig)
    _write_json(os.path.join(game_dir, BASE_NAME), base)
    marker_path = os.path.join(game_dir, MARKER_NAME)
    _remove_if_exists(marker_path)
    _write_json(marker_path, base)


def full_build(iso: str, iso_sig: dict, total_bytes: int, game_dir: str,
               data_dir: str, port_dir: str, template_text: str,
               portplan: str, ruplan: str | None, release: dict, plan_fp: str,
               mode: str, language: int, platform: str, linux_port: bool,
               prev_mode: str | None, reporter: Reporter) -> None:
    binaries = os.path.join(game_dir, "Binaries")
    saved_toml = _read_text(os.path.join(binaries, TOML_NAME))
    saved_cfg = _read_text(os.path.join(binaries, "texture_quality.cfg"))

    _enough_space(data_dir, game_dir, total_bytes)
    marker_path = os.path.join(game_dir, MARKER_NAME)
    _remove_if_exists(marker_path)
    if os.path.isdir(game_dir):
        shutil.rmtree(game_dir)
    os.makedirs(game_dir, exist_ok=True)

    reporter.progress(0.02, "Unpacking the disc image")
    image = Xdvdfs(iso)
    last_reported = [0]

    def on_extract(done: int, total: int, files_done: int, files_total: int):
        fraction = (done / total) if total else 1.0
        pct = int(fraction * 100)
        if pct != last_reported[0] or done == total:
            last_reported[0] = pct
            reporter.progress(0.03 + 0.60 * fraction,
                              "Unpacking the disc image (%d%%)" % pct)

    try:
        count = image.extract_all(game_dir, progress=on_extract)
    except EOFError as exc:
        raise WrongInput("The disc image ends unexpectedly at %s; it may be "
                         "incomplete or damaged. Pick a complete raw ISO."
                         % _one_line(exc))
    finally:
        image.close()
    system_update = os.path.join(game_dir, SYSTEM_UPDATE)
    if os.path.isdir(system_update):
        shutil.rmtree(system_update, ignore_errors=True)
    reporter.say("extracted: %d file(s)" % count)
    reporter.progress(0.64, "Checking the extracted files")
    try:
        check_xex(game_dir, reporter.say)
    except BuildError as exc:
        raise WrongInput("This disc image did not pass the base game check "
                         "(%s). Pick the original base TU0 ISO."
                         % _one_line(exc))

    reporter.progress(0.66, "Applying port patches")
    try:
        apply_plan(game_dir, portplan, reporter.say, "portplan")
        if mode == "ru":
            apply_plan(game_dir, ruplan, reporter.say, "ruplan")
    except PlanError as exc:
        raise WrongInput("This disc image could not be patched (%s). Pick the "
                         "original base TU0 disc image." % _one_line(exc))
    reporter.progress(0.74, "Writing localization files")
    ensure_ui_strings(game_dir, reporter.say)
    write_runtime_hashes(game_dir, reporter.say)

    reporter.progress(0.82, "Installing the port")
    allow_saved_language = (prev_mode == mode)
    install_port_files(game_dir, data_dir, port_dir, template_text, language,
                       allow_saved_language, saved_toml, saved_cfg,
                       linux_port, reporter)
    install_notices(game_dir, reporter.say)
    duplicate_movies(game_dir, reporter.say)

    reporter.progress(0.94, "Checking the installation")
    verify_install(game_dir, reporter)
    base = _base_payload(release, plan_fp, mode, language, platform, iso_sig)
    _write_json(os.path.join(game_dir, BASE_NAME), base)
    marker_path = os.path.join(game_dir, MARKER_NAME)
    _remove_if_exists(marker_path)
    _write_json(marker_path, base)
    reporter.progress(1.0, "Installed")


def _platform(mode: str) -> tuple[str, bool]:
    platform = "windows" if os.name == "nt" else "linux"
    return platform, platform == "linux"


def _validate_release_files(port_dir: str, template: str, linux_port: bool,
                            portplan: str, ruplan: str | None,
                            mode: str, language: int):
    expected_exe = LINUX_EXE if linux_port else PORT_EXE
    if not os.path.isfile(os.path.join(port_dir, expected_exe)):
        raise BuildError("This release is incomplete: %s was not found in "
                         "the port folder." % expected_exe)
    if is_linux_port(port_dir) != linux_port:
        raise BuildError("This release has the port for the wrong system.")
    if not os.path.isfile(os.path.join(portplan, "manifest.json")):
        raise BuildError("This release is incomplete: the port plan was not "
                         "found.")
    if mode == "ru":
        if not ruplan or not os.path.isfile(os.path.join(ruplan, "manifest.json")):
            raise BuildError("This release is incomplete: the localization "
                             "plan was not found.")
    try:
        load_plan(portplan)
        if mode == "ru":
            load_plan(ruplan)
    except PlanError as exc:
        raise BuildError("This release is incomplete: %s" % _one_line(exc))
    if not os.path.isfile(template):
        raise BuildError("This release is incomplete: the port settings "
                         "template was not found.")
    try:
        return prepare_toml(template, language,
                            driver="vulkan" if linux_port else None)
    except SystemExit as exc:
        raise BuildError("This release is incomplete: %s" % _one_line(exc))


def _parse_args(argv: list[str]) -> dict:
    options = {"prepare": False, "iso": None, "data": None, "mode": "ru",
               "port_dir": None, "portplan": None, "ruplan": None,
               "template": None}
    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg in ("--prepare",):
            options["prepare"] = True
            index += 1
        elif arg in ("--help", "-h"):
            print("Usage: recomp_prepare.py --prepare [--iso=FILE] "
                  "[--data=DIR] [--mode=ru|original]")
            raise SystemExit(0)
        elif arg.startswith("--") and "=" in arg:
            name, value = arg.split("=", 1)
            key = name[2:].replace("-", "_")
            if key == "iso":
                options["iso"] = value
            elif key == "data":
                options["data"] = value
            elif key == "mode":
                options["mode"] = value
            elif key in ("port_dir", "portplan", "ruplan", "template"):
                options[key] = value
            else:
                raise BuildError("Unknown setup option: %s" % name)
            index += 1
        elif arg.startswith("--"):
            key = arg[2:].replace("-", "_")
            if key in ("iso", "data", "mode", "port_dir", "portplan",
                       "ruplan", "template"):
                if index + 1 >= len(argv):
                    raise BuildError("Setup option %s needs a value." % arg)
                options[key] = argv[index + 1]
                index += 2
            else:
                raise BuildError("Unknown setup option: %s" % arg)
        else:
            raise BuildError("Unexpected setup argument: %s" % arg)
    if options["mode"] not in ("ru", "original"):
        raise BuildError("Unknown setup mode: %s" % options["mode"])
    return options


def _default_plan(name: str) -> str:
    staged = os.path.join(PROJECT, name)
    if os.path.isfile(os.path.join(staged, "manifest.json")):
        return staged
    return os.path.join(PROJECT, "payload_builder", name)


def run(argv: list[str], reporter: Reporter) -> int:
    options = _parse_args(argv)
    mode = options["mode"]
    language = 12 if mode == "ru" else 1
    platform, linux_port = _platform(mode)

    data_arg = options["data"] or os.environ.get("RECOMPLAUNCHER_DATA")
    data_dir = os.path.abspath(data_arg) if data_arg else os.path.join(
        PROJECT, "recompdata")
    game_dir = os.path.join(data_dir, "game")
    for sub in ("", "logs", "user", "cache"):
        os.makedirs(os.path.join(data_dir, sub) if sub else data_dir,
                    exist_ok=True)

    port_dir = os.path.abspath(options["port_dir"]
                               or os.path.join(PROJECT, "port"))
    portplan = os.path.abspath(options["portplan"] or _default_plan("portplan"))
    ruplan = os.path.abspath(options["ruplan"] or _default_plan("ruplan"))
    template = options["template"] or os.path.join(port_dir, TOML_NAME)
    if not os.path.isfile(template):
        template = os.path.join(PROJECT, "examples", TOML_NAME)
    template = os.path.abspath(template)
    template_text = _validate_release_files(
        port_dir, template, linux_port, portplan, ruplan, mode, language)
    template_sha = _sha256_bytes(template_text.encode("utf-8"))
    plan_fp = plan_fingerprint(portplan, ruplan if mode == "ru" else None, mode)
    release = _release_info(port_dir, template_sha, plan_fp)

    marker_path = os.path.join(game_dir, MARKER_NAME)
    base_path = os.path.join(game_dir, BASE_NAME)
    marker = _load_json(marker_path)
    base = _load_json(base_path)
    carrier = base if _same_identity(base, plan_fp, mode, language, platform) else (
        marker if _same_identity(marker, plan_fp, mode, language, platform)
        else None)

    iso = os.path.abspath(options["iso"]) if options["iso"] else None
    if iso is None:
        if (_is_current(marker, release, plan_fp, mode, language, platform)
                and _core_ready(game_dir, mode) and _port_ready(game_dir)):
            reporter.progress(1.0, "Already built")
            return 0
        if carrier is not None and _core_ready(game_dir, mode):
            refresh_port(game_dir, data_dir, port_dir, template_text, release,
                         plan_fp, mode, language, platform, carrier.get("iso"),
                         linux_port, reporter)
            reporter.progress(1.0, "Port files updated")
            return 0
        raise BuildError(
            "The game needs to be built again from your Xbox 360 disc image. "
            "Pick the base game's .iso in RecompLauncher and run Set Up again.")

    if (_is_current(marker, release, plan_fp, mode, language, platform)
            and _core_ready(game_dir, mode) and _port_ready(game_dir)):
        reporter.progress(1.0, "Already built")
        return 0

    port_plan = load_plan(portplan)
    plans = [port_plan]
    if mode == "ru":
        plans.append(load_plan(ruplan))
    iso_sig, total_bytes = probe_iso(iso, plans, reporter)
    if carrier is not None and _core_ready(game_dir, mode):
        refresh_port(game_dir, data_dir, port_dir, template_text, release,
                     plan_fp, mode, language, platform, iso_sig, linux_port,
                     reporter)
        reporter.progress(1.0, "Port files updated")
        return 0

    prev_mode = None
    if isinstance(marker, dict):
        prev_mode = marker.get("mode")
    elif isinstance(base, dict):
        prev_mode = base.get("mode")
    full_build(iso, iso_sig, total_bytes, game_dir, data_dir, port_dir,
               template_text, portplan, ruplan if mode == "ru" else None,
               release, plan_fp, mode, language, platform, linux_port,
               prev_mode, reporter)
    return 0


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace",
                               line_buffering=True)
        sys.stderr.reconfigure(encoding="utf-8", errors="replace",
                               line_buffering=True)
    except (AttributeError, ValueError):
        pass
    reporter = Reporter()
    if sys.version_info < MIN_PYTHON:
        reporter.say("Python 3.11 or newer is required for setup "
                     "(found %d.%d)." % sys.version_info[:2])
        return 1
    try:
        return run(list(sys.argv[1:] if argv is None else argv), reporter)
    except WrongInput as exc:
        reporter.say("wrong-input game %s" % _one_line(exc))
        return 1
    except BuildError as exc:
        reporter.say(_one_line(exc))
        return 1
    except OSError as exc:
        if exc.errno == errno.ENOSPC or getattr(exc, "winerror", None) == 112:
            reporter.say("Not enough free disk space to finish setup. Free "
                         "some space and run setup again.")
        else:
            reporter.say("Setup could not write a file (%s). Check that the "
                         "data folder is writable and run setup again."
                         % _one_line(exc))
        return 1
    except KeyboardInterrupt:
        reporter.say("Setup was stopped.")
        return 130
    except Exception as exc:  # noqa: BLE001 - last line must be readable
        reporter.say("Setup failed unexpectedly (%s: %s). Run setup again; if "
                     "it keeps failing, report the setup log."
                     % (type(exc).__name__, _one_line(exc)))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
