#!/usr/bin/env python3
"""Add the PC graphics page strings to every stock language file.

The language-neutral PC UI package uses label markup (DisplayModeButton,
FrameLimitButton, FullscreenLabel, OnLabel, ...) that only Coalesced.RUS
defines. Without these keys the other languages show raw
<IntUIText.Settings.*> tokens.
"""

from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(PROJECT, "tools", "ru"))

from coalx import decrypt_bytes, encrypt_bytes  # noqa: E402

SETTINGS = "Settings"
PROMPTS = "MessagePrompts"

STRINGS = {
    "int": {
        SETTINGS: {
            "DisplayModeButton": "Display Mode",
            "DisplayModeRollover": "Fullscreen or window.",
            "FrameLimitButton": "FPS Limit",
            "FrameLimitRollover": "Maximum frames per second.",
            "TextureFilteringButton": "Texture Filtering",
            "TextureFilteringRollover": "Anisotropic filtering.",
            "ResolutionHint": "Screen resolution.",
            "FullscreenLabel": "Fullscreen",
            "WindowedLabel": "Windowed",
            "OnLabel": "On",
            "OffLabel": "Off",
            "UnlimitedLabel": "Unlimited",
            "DefaultLabel": "Default",
        },
        PROMPTS: {
            "RestartToApplyTextureSettingsTitle": "Restart Required",
            "RestartToApplyTextureSettingsMessage":
                "The game must be restarted to apply the new texture quality settings.",
        },
    },
    "DEU": {
        SETTINGS: {
            "DisplayModeButton": "Anzeigemodus",
            "DisplayModeRollover": "Vollbild oder Fenster.",
            "FrameLimitButton": "FPS-Limit",
            "FrameLimitRollover": "Maximale Bilder pro Sekunde.",
            "TextureFilteringButton": "Texturfilterung",
            "TextureFilteringRollover": "Anisotrope Filterung.",
            "ResolutionHint": "Bildschirmaufl\u00f6sung.",
            "FullscreenLabel": "Vollbild",
            "WindowedLabel": "Fenster",
            "OnLabel": "Ein",
            "OffLabel": "Aus",
            "UnlimitedLabel": "Unbegrenzt",
            "DefaultLabel": "Standard",
        },
        PROMPTS: {
            "RestartToApplyTextureSettingsTitle": "Neustart erforderlich",
            "RestartToApplyTextureSettingsMessage":
                "Das Spiel muss neu gestartet werden, damit die neuen "
                "Texturqualit\u00e4tseinstellungen wirksam werden.",
        },
    },
    "ESN": {
        SETTINGS: {
            "DisplayModeButton": "Modo de pantalla",
            "DisplayModeRollover": "Pantalla completa o ventana.",
            "FrameLimitButton": "L\u00edmite de FPS",
            "FrameLimitRollover": "M\u00e1ximo de fotogramas por segundo.",
            "TextureFilteringButton": "Filtrado de texturas",
            "TextureFilteringRollover": "Filtrado anisotr\u00f3pico.",
            "ResolutionHint": "Resoluci\u00f3n de pantalla.",
            "FullscreenLabel": "Pantalla completa",
            "WindowedLabel": "Ventana",
            "OnLabel": "S\u00ed",
            "OffLabel": "No",
            "UnlimitedLabel": "Ilimitado",
            "DefaultLabel": "Predeterminado",
        },
        PROMPTS: {
            "RestartToApplyTextureSettingsTitle": "Reinicio necesario",
            "RestartToApplyTextureSettingsMessage":
                "Hay que reiniciar el juego para aplicar los nuevos ajustes "
                "de calidad de texturas.",
        },
    },
    "FRA": {
        SETTINGS: {
            "DisplayModeButton": "Mode d'affichage",
            "DisplayModeRollover": "Plein écran ou fenêtre.",
            "FrameLimitButton": "Limite FPS",
            "FrameLimitRollover": "Nombre maximal d'images par seconde.",
            "TextureFilteringButton": "Filtrage des textures",
            "TextureFilteringRollover": "Filtrage anisotropique.",
            "ResolutionHint": "Résolution de l'écran.",
            "FullscreenLabel": "Plein écran",
            "WindowedLabel": "Fenêtre",
            "OnLabel": "Activé",
            "OffLabel": "Désactivé",
            "UnlimitedLabel": "Illimité",
            "DefaultLabel": "Par défaut",
        },
        PROMPTS: {
            "RestartToApplyTextureSettingsTitle": "Redémarrage requis",
            "RestartToApplyTextureSettingsMessage":
                "Le jeu doit être redémarré pour appliquer les "
                "nouveaux réglages de qualité des textures.",
        },
    },
    "ITA": {
        SETTINGS: {
            "DisplayModeButton": "Modalit\u00e0 schermo",
            "DisplayModeRollover": "Schermo intero o finestra.",
            "FrameLimitButton": "Limite FPS",
            "FrameLimitRollover": "Numero massimo di fotogrammi al secondo.",
            "TextureFilteringButton": "Filtro texture",
            "TextureFilteringRollover": "Filtro anisotropico.",
            "ResolutionHint": "Risoluzione dello schermo.",
            "FullscreenLabel": "Schermo intero",
            "WindowedLabel": "Finestra",
            "OnLabel": "S\u00ec",
            "OffLabel": "No",
            "UnlimitedLabel": "Illimitato",
            "DefaultLabel": "Predefinito",
        },
        PROMPTS: {
            "RestartToApplyTextureSettingsTitle": "Riavvio necessario",
            "RestartToApplyTextureSettingsMessage":
                "Il gioco deve essere riavviato per applicare le nuove "
                "impostazioni di qualit\u00e0 delle texture.",
        },
    },
}


def _insert_keys(text: bytes, section: str,
                 entries: dict[str, str]) -> tuple[bytes, int]:
    header = ("[" + section + "]").encode("latin-1")
    lines = text.split(b"\n")
    start = next((i for i, line in enumerate(lines)
                  if line.strip() == header), None)
    if start is None:
        raise ValueError("section %s not found" % section)
    end = len(lines)
    for index in range(start + 1, len(lines)):
        stripped = lines[index].strip()
        if stripped.startswith(b"[") and stripped.endswith(b"]"):
            end = index
            break
    existing = {lines[i].split(b"=", 1)[0].strip()
                for i in range(start + 1, end) if b"=" in lines[i]}
    added = []
    for key, value in entries.items():
        key_bytes = key.encode("latin-1")
        if key_bytes in existing:
            continue
        line = key_bytes + b"=" + value.encode("latin-1")
        if lines[end - 1].endswith(b"\r"):
            line += b"\r"
        added.append(line)
    if not added:
        return text, 0
    lines[end:end] = added
    return b"\n".join(lines), len(added)


def inject_file(path: str, strings: dict[str, dict[str, str]]) -> int:
    raw = open(path, "rb").read()
    text = decrypt_bytes(raw)
    added = 0
    for section, entries in strings.items():
        text, count = _insert_keys(text, section, entries)
        added += count
    if not added:
        return 0
    with open(path, "wb") as handle:
        handle.write(encrypt_bytes(text))
    return added


def ensure_ui_strings(game_root: str, log) -> None:
    folder = os.path.join(game_root, "TransGame", "Localization", "Cooked",
                          "Xenon")
    for lang, strings in STRINGS.items():
        path = os.path.join(folder, "Coalesced." + lang)
        if not os.path.isfile(path):
            log("UI strings: Coalesced.%s not found, skipped" % lang)
            continue
        try:
            added = inject_file(path, strings)
            if added:
                log("UI strings: Coalesced.%s +%d key(s)" % (lang, added))
        except (OSError, ValueError) as exc:
            log("warning: UI strings for %s skipped (%s)" % (lang, exc))
