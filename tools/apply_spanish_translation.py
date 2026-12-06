#!/usr/bin/env python3
"""Apply the Spanish (Spain) map dialogue and move names from Acimut's pret_europe branch."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REPO_URL = "https://github.com/Acimut/pokefirered.git"
BRANCH = "pret_europe"


def section(lines, start_text, end_text):
    start = next(i for i, line in enumerate(lines) if start_text in line)
    end = next(i for i in range(start + 1, len(lines)) if end_text in lines[i])
    return start, end


def extract_entries(text):
    return {
        match.group(1): match.group(0).strip()
        for match in re.finditer(
            r"^\s*\[(MOVE_[A-Z0-9_]+)\]\s*=\s*.*?,?\s*$",
            text,
            re.MULTILINE,
        )
    }


with tempfile.TemporaryDirectory(prefix="firered-es-") as temp:
    source = Path(temp) / "Acimut"
    subprocess.run(
        ["git", "clone", "--depth", "1", "--branch", BRANCH, REPO_URL, str(source)],
        check=True,
    )

    # Import the Spanish dialogue files referenced by Acimut's language block.
    source_events = (source / "data/event_scripts.s").read_text(encoding="utf-8")
    source_lines = source_events.splitlines()
    spanish_start, italian_start = section(
        source_lines,
        ".if GAME_LANGUAGE == LANGUAGE_SPANISH",
        ".elseif GAME_LANGUAGE == LANGUAGE_ITALIAN",
    )
    spanish_lines = source_lines[spanish_start + 1:italian_start]
    spanish_includes = [
        re.search(r'"([^"]+text_es\.inc)"', line).group(1)
        for line in spanish_lines
        if "text_es.inc" in line
    ]

    target_events_path = ROOT / "data/event_scripts.s"
    target_events = target_events_path.read_text(encoding="utf-8")
    target_lines = target_events.splitlines()
    first_english = next(
        i for i, line in enumerate(target_lines)
        if 'data/maps/ViridianForest/text.inc' in line
    )
    last_english = next(
        i for i in range(first_english, len(target_lines))
        if 'data/maps/SevenIsland_SevaultCanyon_House/text.inc' in target_lines[i]
    )
    english_lines = target_lines[first_english:last_english + 1]

    for relative in spanish_includes:
        source_file = source / relative
        target_file = ROOT / relative
        target_file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_file, target_file)

    replacement = [
        ".if GAME_LANGUAGE == LANGUAGE_SPANISH",
        *spanish_lines,
        ".else @LANGUAGE_ENGLISH",
        *english_lines,
        ".endif",
    ]
    target_events_path.write_text(
        "\n".join(target_lines[:first_english] + replacement + target_lines[last_english + 1:]) + "\n",
        encoding="utf-8",
    )

    # Merge Spanish move labels with any extra Enhanced-only move labels.
    source_moves = (source / "src/data/text/move_names.h").read_text(encoding="utf-8")
    source_move_lines = source_moves.splitlines()
    spanish_move_start, italian_move_start = section(
        source_move_lines,
        "#if GAME_LANGUAGE == LANGUAGE_SPANISH",
        "#elif GAME_LANGUAGE == LANGUAGE_ITALIAN",
    )
    spanish_move_block = "\n".join(source_move_lines[spanish_move_start + 1:italian_move_start])
    target_moves_path = ROOT / "src/data/text/move_names.h"
    target_moves = target_moves_path.read_text(encoding="utf-8")
    spanish_entries = extract_entries(spanish_move_block)
    enhanced_entries = extract_entries(target_moves)
    merged_entries = dict(spanish_entries)
    for move, entry in enhanced_entries.items():
        merged_entries.setdefault(move, entry)

    declaration = next(
        line for line in source_move_lines[spanish_move_start + 1:italian_move_start]
        if "gMoveNames" in line and "=" in line
    )
    target_moves_path.write_text(
        declaration + "\n" + "\n".join(merged_entries.values()) + "\n};\n",
        encoding="utf-8",
    )

    print(f"Imported {len(spanish_includes)} Spanish map dialogue files.")
    print(f"Prepared {len(spanish_entries)} Spanish move names; kept {len(enhanced_entries) - len(spanish_entries)} Enhanced-only names in English.")
