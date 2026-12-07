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

    # Hand-translate Enhanced-only map dialogue labels that have no upstream equivalent.
    manual_map_texts = {
        "SSAnne_1F_Room3_Text_OfferHealing": '    .string "¡Tú y tus POKéMON parecéis necesitar un descanso!\\p"\n    .string "¿Quieres que cure a tu equipo?$"',
        "SSAnne_1F_Room3_Text_HealingPokemon": '    .string "Deja que cuide de tus POKéMON.$"',
        "SSAnne_1F_Room3_Text_HealingComplete": '    .string "¡Listo! Tus POKéMON están totalmente\\n"\n    .string "recuperados y preparados para nuevas aventuras.$"',
        "PalletTown_Text_Mom_Rest": '    .string "MAMÁ: Deberías descansar un poco.\\n"\n    .string "¡Ya estás como nuevo!$"',
        "PalletTown_Text_Mom_GiveShoes": '    .string "MAMÁ: ¡Espera! ¡Te he preparado las ZAPATILLAS DEPORTIVAS!\\n"\n    .string "Ahora podrás moverte mucho más rápido.$"',
        "PalletTown_Text_Mom_Repeat": '    .string "MAMÁ: Ya sabes que siempre puedes descansar aquí.$"',
        "PalletTown_Text_MomBeforeShoes": '    .string "¡Pero mira qué mayor estás! ¡Listo para tu\\n"\n    .string "primera aventura!\\p"\n    .string "¡Espera un momento! Tengo algo para ti.\\p"\n    .string "¡Toma estas ZAPATILLAS DEPORTIVAS!\\n"\n    .string "Las tenía preparadas para cuando llegara este día.$"',
        "PalletTown_Text_MomAfterShoes": '    .string "Mantén pulsado el BOTÓN B\\n"\n    .string "mientras caminas y echarás a correr.\\p"\n    .string "Así ahorrarás mucho tiempo. ¡Cuídate y buena suerte!$"',
        "PalletTown_Text_MomRepeat": '    .string "No olvides que puedes correr manteniendo pulsado B.\\n"\n    .string "¡Verás qué cómodo resulta!$"',
        "PalletTown_Text_MomGotRunningShoes": '    .string "Las ZAPATILLAS DEPORTIVAS te serán\\n"\n    .string "muy útiles durante tu viaje.\\p"\n    .string "La verdad es que todos los ENTRENADORES\\n"\n    .string "deberían tener unas.$"',
        "PewterCity_Text_ReceivedAmuletCoinFromAide": '    .string "¡Has recibido la MONEDA AMULETO del AYUDANTE!$"',
        "PewterCity_Text_ExplainAmuletCoin": '    .string "La MONEDA AMULETO duplica el dinero\\n"\n    .string "que ganas al ganar un combate si el POKéMON\\n"\n    .string "que la lleva participa en él. ¡Dásela a un\\n"\n    .string "POKéMON para ganar más dinero!$"',
        "PewterCity_Text_ReceivedExpShareFromAide": '    .string "¡Has recibido el REPARTIR EXP. del AYUDANTE!$"',
        "PewterCity_Text_ExplainExpShare": '    .string "El REPARTIR EXP. permite que todos tus POKéMON\\n"\n    .string "ganen experiencia en los combates, aunque\\n"\n    .string "no participen en ellos. ¡Dáselo a un POKéMON\\n"\n    .string "para que todo tu equipo se fortalezca!$"',
        "PewterCity_Text_ExpShareLetterFromMom": '    .string "Aquí tienes un objeto que te será útil\\n"\n    .string "durante tu viaje. ¡Estoy muy orgullosa de ti!\\p"\n    .string "- MAMÁ$"',
        "PalletTown_ProfessorOaksLab_Text_OakMewHint": '    .string "OAK: ¡{PLAYER}, espera un momento!\\p"\n    .string "Ahora que has capturado tantos\\n"\n    .string "POKéMON, hay algo que debería\\l"\n    .string "contarte.\\p"\n    .string "Hace años, durante una expedición\\n"\n    .string "en GUYANA, en Sudamérica…\\p"\n    .string "Oí hablar de un POKéMON legendario,\\n"\n    .string "del que se decía que era el antepasado\\l"\n    .string "de todas las demás especies.\\p"\n    .string "Lo llamaban MEW.\\p"\n    .string "Pasé años siguiendo aquel rumor,\\n"\n    .string "pero nunca encontré pruebas…\\p"\n    .string "Aun así, siempre he sospechado que,\\n"\n    .string "si MEW existe en algún lugar…\\l"\n    .string "debe de estar en un sitio lleno de energía natural.\\p"\n    .string "¡Un lugar como la CUEVA CELESTE!\\p"\n    .string "La energía psíquica de esa cueva\\n"\n    .string "no se parece a ninguna otra de\\l"\n    .string "KANTO.\\p"\n    .string "Si eres lo bastante valiente para\\n"\n    .string "llegar hasta su cámara más profunda…\\p"\n    .string "¡Puede que te encuentres cara a cara\\n"\n    .string "con el mismísimo MEW!$"',
        "ViridianCity_Mart_Text_ImFishingGuruDoYouLikeToFish": '    .string "¡Soy el MAESTRO PESCADOR!\\p"\n    .string "¡Me encanta pescar!\\n"\n    .string "No podría vivir sin la pesca.\\p"\n    .string "Dime, ¿te gusta pescar?$"',
        "ViridianCity_Mart_Text_TakeThisAndFish": '    .string "¡Estupendo! Tienes buen estilo.\\n"\n    .string "Creo que nos llevaremos bien.\\p"\n    .string "¡Toma esto y sal a pescar, joven amigo!$"',
        "ViridianCity_Mart_Text_ReceivedOldRodFromFishingGuru": '    .string "¡{PLAYER} ha recibido una CAÑA VIEJA\\n"\n    .string "del MAESTRO PESCADOR!$"',
        "ViridianCity_Mart_Text_FishingIsAWayOfLife": '    .string "¡La pesca es una forma de vida!\\n"\n    .string "Es como la más bella de las poesías.\\p"\n    .string "Desde el mar hasta los ríos, sal ahí fuera\\n"\n    .string "y pesca uno bien grande, amigo mío.$"',
        "ViridianCity_Mart_Text_OhThatsSoDisappointing": '    .string "Oh…\\n"\n    .string "Qué decepción…$"',
        "ViridianCity_Mart_Text_HowAreTheFishBiting": '    .string "¡Hola, {PLAYER}!\\p"\n    .string "¿Qué tal se te da la pesca?$"',
        "ViridianCity_Mart_Text_NoRoomForNiceGift": '    .string "¡Vaya!\\p"\n    .string "Tenía un regalo para ti, pero\\n"\n    .string "no tienes sitio para llevarlo.$"',
        "ViridianCity_PokemonCenter_1F_Text_ImFishingGuruDoYouLikeToFish": '    .string "¡Soy el MAESTRO PESCADOR!\\p"\n    .string "Me he instalado aquí para que los\\n"\n    .string "nuevos ENTRENADORES descubran\\l"\n    .string "la alegría de pescar desde el principio.\\p"\n    .string "Un CENTRO POKéMON es un lugar tranquilo\\n"\n    .string "por el que pasan viajeros de todo tipo.\\p"\n    .string "¡Me encanta pescar!\\n"\n    .string "No podría vivir sin la pesca.\\p"\n    .string "Dime, ¿te gusta pescar?$"',
        "ViridianCity_PokemonCenter_1F_Text_TakeThisAndFish": '    .string "¡Estupendo! Tienes buen estilo.\\n"\n    .string "Creo que nos llevaremos bien.\\p"\n    .string "¡Toma esto y sal a pescar, joven amigo!$"',
        "ViridianCity_PokemonCenter_1F_Text_ReceivedOldRodFromFishingGuru": '    .string "¡{PLAYER} ha recibido una CAÑA VIEJA\\n"\n    .string "del MAESTRO PESCADOR!$"',
        "ViridianCity_PokemonCenter_1F_Text_FishingIsAWayOfLife": '    .string "¡La pesca es una forma de vida!\\n"\n    .string "Es como la más bella de las poesías.\\p"\n    .string "Desde el mar hasta los ríos, sal ahí fuera\\n"\n    .string "y pesca uno bien grande, amigo mío.$"',
        "ViridianCity_PokemonCenter_1F_Text_OhThatsSoDisappointing": '    .string "Oh…\\n"\n    .string "Qué decepción…$"',
        "ViridianCity_PokemonCenter_1F_Text_HowAreTheFishBiting": '    .string "¡Hola, {PLAYER}!\\p"\n    .string "Ha sido un placer compartir aquí\\n"\n    .string "algunos consejos de pesca.\\p"\n    .string "¿Qué tal se te da la pesca?$"',
        "ViridianCity_PokemonCenter_1F_Text_NoRoomForNiceGift": '    .string "¡Vaya!\\p"\n    .string "Tenía un regalo para ti, pero\\n"\n    .string "no tienes sitio para llevarlo.$"',
        "VermilionCity_House1_Text_DoYouLikeToFish": '    .string "¡Soy el hermano del MAESTRO PESCADOR!\\p"\n    .string "Me encanta pescar. ¡No podría vivir sin la pesca!\\p"\n    .string "Dime, ¿te gusta pescar? '    .string "¡Estupendo! Tienes buen estilo.\\n"\n    .string "Creo que nos llevaremos bien.\\p"\n    .string "¡Toma esto y sal a pescar, joven amigo!$"',
        "VermilionCity_House1_Text_ReceivedGoodRod": '    .string "¡{PLAYER} ha recibido una SUPERCAÑA\\n"\n    .string "del hermano del MAESTRO PESCADOR!$"',
        "VermilionCity_House1_Text_GoodRodCanCatchBetterMons": '    .string "¡La pesca es una forma de vida!\\n"\n    .string "Es como la más bella de las poesías.\\p"\n    .string "Con una CAÑA VIEJA solo puedes pescar\\n"\n    .string "MAGIKARP, ¿verdad?\\p"\n    .string "Pero con una SUPERCAÑA puedes\\n"\n    .string "pescar POKéMON mucho mejores.$"',
        "VermilionCity_House1_Text_OhThatsDisappointing": '    .string "Oh…\\n"\n    .string "Qué decepción…$"',
        "VermilionCity_House1_Text_HowAreTheFishBiting": '    .string "¡Hola, {PLAYER}!\\p"\n    .string "¿Qué tal se te da la pesca?$"',
        "VermilionCity_House1_Text_YouHaveNoRoomForGift": '    .string "¡Vaya!\\p"\n    .string "Tenía un regalo para ti, pero\\n"\n    .string "no tienes sitio para llevarlo.$"',
        "VermilionCity_House1_Text_RumorAboutBrothers": '    .string "He oído que el propio MAESTRO\\n"\n    .string "se ha instalado en el CENTRO POKéMON\\l"\n    .string "de CIUDAD VERDE.\\p"\n    .string "Mi hermano pequeño mide MAGIKARP\\n"\n    .string "en algún lugar de la RUTA 12.$"',
        "FuchsiaCity_House2_Text_BrotherRelocated": '    .string "Mi hermano mayor, el pescador,\\n"\n    .string "se marchó hace un rato.\\p"\n    .string "Dicen que ha vuelto a abrir su puesto\\n"\n    .string "en CIUDAD CARMIN, donde comparte\\l"\n    .string "una caña mejor.\\p"\n    .string "El auténtico MAESTRO recibe a los\\n"\n    .string "nuevos ENTRENADORES en el CENTRO\\l"\n    .string "POKéMON de CIUDAD VERDE.\\p"\n    .string "¿Y el más pequeño? ¡Sigue obsesionado\\n"\n    .string "con medir MAGIKARP en la RUTA 12!$"',
        "Route15_WestEntrance_2F_Text_ExplainAmuletCoin": '    .string "La MONEDA AMULETO es un objeto que\\n"\n    .string "puede llevar un POKéMON. Si participa\\n"\n    .string "en el combate, ¡ganarás el doble\\n"\n    .string "de dinero al vencer!$"',
        "Route15_WestEntrance_2F_Text_ExplainExpShare": '    .string "El REPARTIR EXP. es un objeto que\\n"\n    .string "puede llevar un POKéMON.\\p"\n    .string "El POKéMON recibirá parte de los\\n"\n    .string "Puntos de EXP. sin tener que\\l"\n    .string "participar en el combate.$"',
    }
    for relative in spanish_includes:
        target_file = ROOT / relative
        if not target_file.exists():
            continue
        translated = target_file.read_text(encoding="utf-8")
        for label, body in manual_map_texts.items():
            if label + "::" in translated:
                translated = re.sub(
                    rf"(?ms)^{re.escape(label)}::\n.*?(?=^[A-Za-z_][A-Za-z0-9_]*::\s*$|\Z)",
                    lambda _: label + "::\n" + body + "\n\n",
                    translated,
                )
        target_file.write_text(translated, encoding="utf-8")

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
 ,\n        "VermilionCity_House1_Text_LikeYourStyleTakeThis": '    .string "¡Estupendo! Tienes buen estilo.\\n"\n    .string "Creo que nos llevaremos bien.\\p"\n    .string "¡Toma esto y sal a pescar, joven amigo!$"',
        "VermilionCity_House1_Text_ReceivedGoodRod": '    .string "¡{PLAYER} ha recibido una SUPERCAÑA\\n"\n    .string "del hermano del MAESTRO PESCADOR!$"',
        "VermilionCity_House1_Text_GoodRodCanCatchBetterMons": '    .string "¡La pesca es una forma de vida!\\n"\n    .string "Es como la más bella de las poesías.\\p"\n    .string "Con una CAÑA VIEJA solo puedes pescar\\n"\n    .string "MAGIKARP, ¿verdad?\\p"\n    .string "Pero con una SUPERCAÑA puedes\\n"\n    .string "pescar POKéMON mucho mejores.$"',
        "VermilionCity_House1_Text_OhThatsDisappointing": '    .string "Oh…\\n"\n    .string "Qué decepción…$"',
        "VermilionCity_House1_Text_HowAreTheFishBiting": '    .string "¡Hola, {PLAYER}!\\p"\n    .string "¿Qué tal se te da la pesca?$"',
        "VermilionCity_House1_Text_YouHaveNoRoomForGift": '    .string "¡Vaya!\\p"\n    .string "Tenía un regalo para ti, pero\\n"\n    .string "no tienes sitio para llevarlo.$"',
        "VermilionCity_House1_Text_RumorAboutBrothers": '    .string "He oído que el propio MAESTRO\\n"\n    .string "se ha instalado en el CENTRO POKéMON\\l"\n    .string "de CIUDAD VERDE.\\p"\n    .string "Mi hermano pequeño mide MAGIKARP\\n"\n    .string "en algún lugar de la RUTA 12.$"',
        "FuchsiaCity_House2_Text_BrotherRelocated": '    .string "Mi hermano mayor, el pescador,\\n"\n    .string "se marchó hace un rato.\\p"\n    .string "Dicen que ha vuelto a abrir su puesto\\n"\n    .string "en CIUDAD CARMIN, donde comparte\\l"\n    .string "una caña mejor.\\p"\n    .string "El auténtico MAESTRO recibe a los\\n"\n    .string "nuevos ENTRENADORES en el CENTRO\\l"\n    .string "POKéMON de CIUDAD VERDE.\\p"\n    .string "¿Y el más pequeño? ¡Sigue obsesionado\\n"\n    .string "con medir MAGIKARP en la RUTA 12!$"',
        "Route15_WestEntrance_2F_Text_ExplainAmuletCoin": '    .string "La MONEDA AMULETO es un objeto que\\n"\n    .string "puede llevar un POKéMON. Si participa\\n"\n    .string "en el combate, ¡ganarás el doble\\n"\n    .string "de dinero al vencer!$"',
        "Route15_WestEntrance_2F_Text_ExplainExpShare": '    .string "El REPARTIR EXP. es un objeto que\\n"\n    .string "puede llevar un POKéMON.\\p"\n    .string "El POKéMON recibirá parte de los\\n"\n    .string "Puntos de EXP. sin tener que\\l"\n    .string "participar en el combate.$"',
    }
    for relative in spanish_includes:
        target_file = ROOT / relative
        if not target_file.exists():
            continue
        translated = target_file.read_text(encoding="utf-8")
        for label, body in manual_map_texts.items():
            if label + "::" in translated:
                translated = re.sub(
                    rf"(?ms)^{re.escape(label)}::\n.*?(?=^[A-Za-z_][A-Za-z0-9_]*::\s*$|\Z)",
                    lambda _: label + "::\n" + body + "\n\n",
                    translated,
                )
        target_file.write_text(translated, encoding="utf-8")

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
