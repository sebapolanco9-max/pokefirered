#!/usr/bin/env python3
"""Apply the Spanish (Spain) map dialogue and move names from Acimut's pret_europe branch."""
from pathlib import Path
import json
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

    # Overlay Spanish dialogue onto the Enhanced English files by label.
    # Keep the original file structure/order and retain English-only Enhanced labels.
    fallback_labels = 0
    fallback_label_names = []
    label_re = re.compile(r"(?m)^([A-Za-z_][A-Za-z0-9_]*::)\s*$")

    def split_label_blocks(text):
        matches = list(label_re.finditer(text))
        blocks = {}
        for index, match in enumerate(matches):
            block_end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
            blocks[match.group(1)] = text[match.start():block_end].strip()
        return matches, blocks

    for relative in spanish_includes:
        source_file = source / relative
        target_file = ROOT / relative
        target_file.parent.mkdir(parents=True, exist_ok=True)
        spanish_text = source_file.read_text(encoding="utf-8")
        english_relative = relative.replace("text_es.inc", "text.inc")
        english_file = ROOT / english_relative
        if english_file.exists():
            english_text = english_file.read_text(encoding="utf-8")
            _, spanish_blocks = split_label_blocks(spanish_text)
            english_matches, _ = split_label_blocks(english_text)
            output_blocks = []
            for match in english_matches:
                label = match.group(1)
                if label in spanish_blocks:
                    output_blocks.append(spanish_blocks[label])
                else:
                    block_end = next(
                        (m.start() for m in english_matches if m.start() > match.start()),
                        len(english_text),
                    )
                    output_blocks.append(english_text[match.start():block_end].strip())
                    fallback_labels += 1
                    fallback_label_names.append(f"{relative}:{label}")
            target_file.write_text("\n\n".join(output_blocks) + "\n", encoding="utf-8")
        else:
            target_file.write_text(spanish_text, encoding="utf-8")

    # This branch is built exclusively as the Spanish ROM. Do not rely on
    # assembler language constants here: the upstream build only defines
    # SPANISH for C/ASM flags, not GAME_LANGUAGE or LANGUAGE_SPANISH.
    # Including the Spanish map text directly guarantees it is compiled.
    replacement = spanish_lines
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

    # Import Spanish item names and descriptions while retaining any Enhanced-only items.
    source_items = json.loads((source / "src/data/items.json").read_text(encoding="utf-8"))
    target_items_path = ROOT / "src/data/items.json"
    target_items = json.loads(target_items_path.read_text(encoding="utf-8"))
    source_by_id = {item["itemId"]: item for item in source_items["items"]}
    unmatched = 0
    for item in target_items["items"]:
        translated = source_by_id.get(item["itemId"])
        if translated is None:
            unmatched += 1
            item["spanish"] = item["english"]
            item["description_spanish"] = item["description_english"]
        else:
            item["spanish"] = translated.get("spanish", item["english"])
            item["description_spanish"] = translated.get("description_spanish", item["description_english"])
    target_items_path.write_text(json.dumps(target_items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    shutil.copy2(source / "src/data/items_es.json.txt", ROOT / "src/data/items_es.json.txt")

    # Select the generated Spanish item table when compiling this language.
    item_source = ROOT / "src/item.c"
    item_code = item_source.read_text(encoding="utf-8")
    item_include = '#include "data/items.h"'
    if item_include not in item_code:
        raise RuntimeError("Could not find the standard item table include in src/item.c")
    item_code = item_code.replace(
        item_include,
        '#ifdef SPANISH\n#include "data/items_es.h"\n#else\n#include "data/items.h"\n#endif',
        1,
    )
    item_source.write_text(item_code, encoding="utf-8")

    # Register the generated localized table with Make.
    rules_path = ROOT / "json_data_rules.mk"
    rules = rules_path.read_text(encoding="utf-8")
    marker = "$(C_BUILDDIR)/item.o: c_dep += $(DATA_SRC_SUBDIR)/items.h"
    spanish_rules = marker + """
ifeq ($(GAME_LANGUAGE),SPANISH)
AUTO_GEN_TARGETS += $(DATA_SRC_SUBDIR)/items_es.h
$(DATA_SRC_SUBDIR)/items_es.h: $(DATA_SRC_SUBDIR)/items.json $(DATA_SRC_SUBDIR)/items_es.json.txt
\t$(JSONPROC) $^ $@
$(C_BUILDDIR)/item.o: c_dep += $(DATA_SRC_SUBDIR)/items_es.h
endif #SPANISH
"""
    if "items_es.json.txt" not in rules:
        if marker not in rules:
            raise RuntimeError("Could not find item generation rules in json_data_rules.mk")
        rules = rules.replace(marker, spanish_rules, 1)
        rules_path.write_text(rules, encoding="utf-8")

    print(f"Imported {len(spanish_includes)} Spanish map dialogue files; retained {fallback_labels} missing English-only labels as fallbacks.")
    for fallback_label in fallback_label_names:
        print(f"UNTRANSLATED_MAP_LABEL {fallback_label}")
    print(f"Prepared {len(spanish_entries)} Spanish move names; kept {len(enhanced_entries) - len(spanish_entries)} Enhanced-only names in English.")
    print(f"Prepared Spanish names/descriptions for {len(target_items['items']) - unmatched} items; {unmatched} Enhanced-only items fall back to English.")
