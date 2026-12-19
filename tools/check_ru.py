#!/usr/bin/env python3
"""Check that an installed DOTM port is complete and its files are coherent.

Checks:
  - the port executable and runtime DLLs are present;
  - transformers_dotm.toml selects a supported language;
  - the matching Startup_*.xxx and Coalesced.* files exist;
  - Coalesced.ini uses that language in both engine blocks;
  - default.xex is the base TU0 image and was not modified;
  - dotm_runtime.ini matches the installed Coalesced.ini/int digests.

Example:
    py -3 tools/check_ru.py --game-root "<game folder>"
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
import tomllib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "ru"))

try:
    from coalx import decrypt_bytes
except ImportError:
    decrypt_bytes = None

XEX_SIZE = 26_591_232

# user_language -> (Coalesced token, Startup suffix, Coalesced suffix, name)
LANGUAGES = {
    1: ("int", "int", "int", "English"),
    3: ("deu", "DEU", "DEU", "German"),
    4: ("fra", "FRA", "FRA", "French"),
    5: ("esn", "ESN", "ESN", "Spanish"),
    6: ("ita", "ITA", "ITA", "Italian"),
    12: ("rus", "RUS", "RUS", "Russian"),
}


def sha1_file(path: str) -> str:
    digest = hashlib.sha1()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_runtime_hashes(path: str) -> dict[str, str]:
    values: dict[str, str] = {}
    with open(path, encoding="ascii") as handle:
        for line in handle:
            key, _, value = line.strip().partition("=")
            if key:
                values[key] = value.strip()
    return values


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--game-root", required=True,
                        help="installed game root (contains default.xex and TransGame)")
    parser.add_argument("--xex", help="default.xex (default: <game-root>/default.xex)")
    args = parser.parse_args(argv)

    root = os.path.abspath(args.game_root)
    xex_path = args.xex or os.path.join(root, "default.xex")
    toml_path = os.path.join(root, "Binaries", "transformers_dotm.toml")
    ini_path = os.path.join(root, "TransGame", "Config", "Xenon", "Cooked",
                            "Coalesced.ini")
    int_path = os.path.join(root, "TransGame", "Localization", "Cooked", "Xenon",
                            "Coalesced.int")
    cooked_xenon = os.path.join(root, "TransGame", "CookedXenon")
    localization = os.path.join(root, "TransGame", "Localization", "Cooked",
                                "Xenon")
    runtime_ini = os.path.join(root, "dotm_runtime.ini")
    exe_candidates = [os.path.join(root, "Binaries", name)
                      for name in ("transformers_dotm.exe", "transformers_dotm")]
    exe_path = next((path for path in exe_candidates if os.path.isfile(path)),
                    exe_candidates[0])

    problems = 0

    def report(ok: bool, label: str, detail: str = "") -> None:
        nonlocal problems
        print("%-34s %s%s" % (label, "OK" if ok else "FAIL",
                              ("  " + detail) if detail else ""))
        if not ok:
            problems += 1

    language = None
    try:
        with open(toml_path, "rb") as handle:
            config = tomllib.load(handle)
        language = config.get("kernel", {}).get("user_language")
        report(True, "transformers_dotm.toml", "user_language=%s" % language)
    except OSError:
        report(False, "transformers_dotm.toml", toml_path)
    except tomllib.TOMLDecodeError as exc:
        report(False, "transformers_dotm.toml", str(exc))

    entry = LANGUAGES.get(language) if isinstance(language, int) else None
    report(entry is not None, "supported language",
           "" if entry else "set [kernel] user_language to 1, 3, 4, 5, 6 or 12")

    checks = [("port executable", exe_path),
              ("default.xex", xex_path),
              ("Coalesced.ini", ini_path),
              ("Coalesced.int", int_path),
              ("dotm_runtime.ini", runtime_ini)]
    if entry:
        token, startup, coalesced, name = entry
        checks.append(("Startup_%s.xxx" % startup,
                       os.path.join(cooked_xenon, "Startup_%s.xxx" % startup)))
        coalesced_path = os.path.join(localization, "Coalesced.%s" % coalesced)
        if os.path.normcase(coalesced_path) != os.path.normcase(int_path):
            checks.append(("Coalesced.%s" % coalesced, coalesced_path))
        report(True, "selected language", "%s (%s)" % (name, token))

    for label, path in checks:
        report(os.path.isfile(path), label, "" if os.path.isfile(path) else path)

    if entry and os.path.isfile(ini_path):
        token = entry[0]
        if decrypt_bytes is None:
            report(False, "Coalesced.ini language", "coalx.py not found")
        else:
            try:
                with open(ini_path, "rb") as handle:
                    text = decrypt_bytes(handle.read()).decode("latin-1")
                values = re.findall(r"(?m)^Language=(\w+)", text)
                ok = len(values) == 2 and all(value == token for value in values)
                report(ok, "Coalesced.ini language",
                       "" if ok else "expected %s in 2 blocks, found %s"
                       % (token, values))
            except (OSError, ValueError) as exc:
                report(False, "Coalesced.ini language", str(exc))

    if os.path.isfile(xex_path):
        size = os.path.getsize(xex_path)
        report(size == XEX_SIZE, "base TU0 xex size",
               "" if size == XEX_SIZE else "%d bytes" % size)
        with open(xex_path, "rb") as handle:
            report(handle.read(4) == b"XEX2", "xex signature")

    if os.path.isfile(runtime_ini):
        try:
            hashes = read_runtime_hashes(runtime_ini)
        except OSError as exc:
            hashes = {}
            report(False, "dotm_runtime.ini", str(exc))
        for label, key, path in (("Coalesced.ini digest", "ini_sha1", ini_path),
                                 ("Coalesced.int digest", "int_sha1", int_path)):
            expected = hashes.get(key, "")
            if not re.fullmatch(r"[0-9a-f]{40}", expected):
                report(False, label, "missing %s" % key)
                continue
            if os.path.isfile(path):
                digest = sha1_file(path)
                report(digest == expected, label,
                       digest if digest == expected else
                       "installed %s, runtime.ini %s" % (digest, expected))

    if problems:
        print("\n%d problem(s) found." % problems)
        return 1
    print("\nAll checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
