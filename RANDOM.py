import re
import json
import random
import shutil
import argparse
from pathlib import Path
from datetime import datetime
from collections import Counter

# ============================================================
# Pokeemerald Expansion Wild Randomizer V6.2
# ============================================================

ROOT = Path(__file__).resolve().parent

SPECIES_HEADER = ROOT / "include/constants/species.h"
SPECIES_INFO = ROOT / "src/data/pokemon/species_info.h"
WILD_FILE = ROOT / "src/data/wild_encounters.json"

# 仅在命令行未传 --seed 时作为回退默认值
RANDOM_SEED = None

# ------------------------------------------------------------
# Configuration
# ------------------------------------------------------------

EXCLUDE_LEGENDARY = True
EXCLUDE_MYTHICAL = True
EXCLUDE_ULTRA_BEAST = True
EXCLUDE_PARADOX = True
EXCLUDE_SPECIAL_FORMS = True
EXCLUDE_SUB_FORMS = True
EXCLUDE_REGIONAL_FORMS = False
EXCLUDE_EVOLUTIONS = True

# 钓鱼槽位是否只允许含 TYPE_WATER 的宝可梦
FISHING_WATER_ONLY = True

# 同一张地图（整图）内，同一物种最多允许出现几次（0 表示不限制）
MAX_DUP_PER_MAP = 1

# 是否启用全局去重（优先选未在全表出现过的物种，耗尽后自动回退）
PREFER_GLOBAL_UNIQUE = True

# 低等级槽位（max_level <= LOW_LEVEL_THRESHOLD）的 BST 上限（0 表示不限制）
LOW_LEVEL_THRESHOLD = 6
LOW_LEVEL_MAX_BST = 430

# 当 species.h 解析结果偏少或采用新版宏定义时，是否允许回退保留 species_info 中的合法条目
ALLOW_CATALOG_FALLBACK = True

# Exclude FireRed / LeafGreen exclusive maps when recognizable.
EXCLUDE_FRLG = True

# Set to True to avoid changing existing data until reviewed.
DEFAULT_DRY_RUN = False

# ------------------------------------------------------------
# Explicit exclusion lists
# ------------------------------------------------------------

EXCLUDED_SPECIES = {
    "SPECIES_NONE",
    "SPECIES_EGG",
    "SPECIES_PIKACHU_PARTNER",
    "SPECIES_EEVEE_PARTNER",
}

LEGENDARY = {
    "SPECIES_ARTICUNO", "SPECIES_ZAPDOS", "SPECIES_MOLTRES",
    "SPECIES_MEWTWO", "SPECIES_MEW",
    "SPECIES_RAIKOU", "SPECIES_ENTEI", "SPECIES_SUICUNE",
    "SPECIES_LUGIA", "SPECIES_HO_OH", "SPECIES_CELEBI",
    "SPECIES_REGIROCK", "SPECIES_REGICE", "SPECIES_REGISTEEL",
    "SPECIES_LATIAS", "SPECIES_LATIOS",
    "SPECIES_KYOGRE", "SPECIES_GROUDON", "SPECIES_RAYQUAZA",
    "SPECIES_JIRACHI", "SPECIES_DEOXYS",
    "SPECIES_UXIE", "SPECIES_MESPRIT", "SPECIES_AZELF",
    "SPECIES_DIALGA", "SPECIES_PALKIA", "SPECIES_GIRATINA",
    "SPECIES_HEATRAN", "SPECIES_REGIGIGAS",
    "SPECIES_CRESSELIA", "SPECIES_PHIONE", "SPECIES_MANAPHY",
    "SPECIES_DARKRAI", "SPECIES_SHAYMIN", "SPECIES_ARCEUS",
    "SPECIES_VICTINI",
    "SPECIES_COBALION", "SPECIES_TERRAKION", "SPECIES_VIRIZION",
    "SPECIES_TORNADUS", "SPECIES_THUNDURUS", "SPECIES_LANDORUS",
    "SPECIES_RESHIRAM", "SPECIES_ZEKROM", "SPECIES_KYUREM",
    "SPECIES_KELDEO", "SPECIES_MELOETTA", "SPECIES_GENESECT",
    "SPECIES_XERNEAS", "SPECIES_YVELTAL", "SPECIES_ZYGARDE",
    "SPECIES_DIANCIE", "SPECIES_HOOPA", "SPECIES_VOLCANION",
    "SPECIES_TYPE_NULL", "SPECIES_SILVALLY",
    "SPECIES_TAPU_KOKO", "SPECIES_TAPU_LELE",
    "SPECIES_TAPU_BULU", "SPECIES_TAPU_FINI",
    "SPECIES_COSMOG", "SPECIES_COSMOEM",
    "SPECIES_SOLGALEO", "SPECIES_LUNALA", "SPECIES_NIHILEGO",
    "SPECIES_BUZZWOLE", "SPECIES_PHEROMOSA", "SPECIES_XURKITREE",
    "SPECIES_CELESTEELA", "SPECIES_KARTANA", "SPECIES_GUZZLORD",
    "SPECIES_POIPOLE", "SPECIES_NAGANADEL",
    "SPECIES_STAKATAKA", "SPECIES_BLACEPHALON",
    "SPECIES_MAGEARNA", "SPECIES_MARSHADOW",
    "SPECIES_ZERAORA", "SPECIES_MELTAN", "SPECIES_MELMETAL",
    "SPECIES_ZACIAN", "SPECIES_ZAMAZENTA", "SPECIES_ETERNATUS",
    "SPECIES_KUBFU", "SPECIES_URSHIFU",
    "SPECIES_REGIELEKI", "SPECIES_REGIDRAGO",
    "SPECIES_GLASTRIER", "SPECIES_SPECTRIER",
    "SPECIES_CALYREX", "SPECIES_ENAMORUS",
    "SPECIES_KORAIDON", "SPECIES_MIRAIDON",
    "SPECIES_WO_CHIEN", "SPECIES_CHIEN_PAO",
    "SPECIES_TING_LU", "SPECIES_CHI_YU",
    "SPECIES_OKIDOGI", "SPECIES_MUNKIDORI", "SPECIES_FEZANDIPITI",
    "SPECIES_OGERPON", "SPECIES_TERAPAGOS", "SPECIES_PECHARUNT",
}

MYTHICAL = {
    "SPECIES_MEW", "SPECIES_CELEBI", "SPECIES_JIRACHI",
    "SPECIES_DEOXYS", "SPECIES_PHIONE", "SPECIES_MANAPHY",
    "SPECIES_DARKRAI", "SPECIES_SHAYMIN", "SPECIES_ARCEUS",
    "SPECIES_VICTINI", "SPECIES_KELDEO", "SPECIES_MELOETTA",
    "SPECIES_GENESECT", "SPECIES_DIANCIE", "SPECIES_HOOPA",
    "SPECIES_VOLCANION", "SPECIES_MAGEARNA", "SPECIES_MARSHADOW",
    "SPECIES_ZERAORA", "SPECIES_MELTAN", "SPECIES_MELMETAL",
    "SPECIES_PECHARUNT",
}

ULTRA_BEASTS = {
    "SPECIES_NIHILEGO", "SPECIES_BUZZWOLE", "SPECIES_PHEROMOSA",
    "SPECIES_XURKITREE", "SPECIES_CELESTEELA", "SPECIES_KARTANA",
    "SPECIES_GUZZLORD", "SPECIES_POIPOLE", "SPECIES_NAGANADEL",
    "SPECIES_STAKATAKA", "SPECIES_BLACEPHALON",
}

PARADOX = {
    "SPECIES_GREAT_TUSK", "SPECIES_SCREAM_TAIL", "SPECIES_BRUTE_BONNET",
    "SPECIES_FLUTTER_MANE", "SPECIES_SLITHER_WING", "SPECIES_SANDY_SHOCKS",
    "SPECIES_ROARING_MOON", "SPECIES_WALKING_WAKE", "SPECIES_GOUGING_FIRE",
    "SPECIES_RAGING_BOLT", "SPECIES_IRON_TREADS", "SPECIES_IRON_BUNDLE",
    "SPECIES_IRON_HANDS", "SPECIES_IRON_JUGULIS", "SPECIES_IRON_MOTH",
    "SPECIES_IRON_THORNS", "SPECIES_IRON_VALIANT", "SPECIES_IRON_LEAVES",
    "SPECIES_IRON_BOULDER", "SPECIES_IRON_CROWN",
}

SPECIAL_WORDS = (
    "_MEGA",
    "_PRIMAL",
    "_GIGANTAMAX",
    "_GMAX",
    "_ETERNAMAX",
    "_TOTEM",
    "_ASH",
    "_BATTLE_BOND",
    "_ORIGIN",
    "_THERIAN",
    "_INCARNATE",
    "_SKY",
    "_ZEN",
    "_LOW_KEY",
    "_AMPED",
    "_COMPLETE",
    "_UNBOUND",
    "_ALTERED",
    "_RESOLUTE",
    "_ORDINARY",
    "_PARTNER",
    "_COSPLAY",
    "_CAP",
    "_STAR",
    "_BELLE",
    "_LIBRE",
    "_PHD",
    "_POP_STAR",
    "_PIROUETTE",
    "_ARIA",
    "_ZEN_MODE",
    "_TERASTAL",
    "_STELLAR",
)

SUB_FORM_WORDS = (
    "_GORGING",
    "_GULPING",
    "_SOLO",
    "_SCHOOL",
    "_SUNNY",
    "_RAINY",
    "_SNOWY",
    "_HEAT",
    "_WASH",
    "_FROST",
    "_FAN",
    "_MOW",
    "_SPRING",
    "_SUMMER",
    "_AUTUMN",
    "_WINTER",
    "_GREEN",
    "_BLUE",
    "_YELLOW",
    "_WHITE",
    "_CURLY",
    "_DROOPY",
    "_STRETCHY",
    "_EAST",
    "_WEST",
    "_NORMAL",
)

REGIONAL_WORDS = (
    "_ALOLA",
    "_ALOLAN",
    "_GALAR",
    "_GALARIAN",
    "_HISUI",
    "_HISUIAN",
    "_PALDEA",
    "_PALDEAN",
)

FORM_SUFFIXES_FOR_BASE = tuple(
    sorted(set(SPECIAL_WORDS + SUB_FORM_WORDS + REGIONAL_WORDS), key=len, reverse=True)
)

# ------------------------------------------------------------
# Environment type weights & slot mapping
# ------------------------------------------------------------

ENVIRONMENT_WEIGHTS = {
    "grass": {
        "TYPE_GRASS": 5,
        "TYPE_BUG": 4,
        "TYPE_NORMAL": 3,
        "TYPE_FLYING": 2,
        "TYPE_POISON": 2,
        "TYPE_FAIRY": 2,
    },
    "forest": {
        "TYPE_GRASS": 5,
        "TYPE_BUG": 5,
        "TYPE_POISON": 3,
        "TYPE_FLYING": 3,
        "TYPE_DARK": 2,
    },
    "cave": {
        "TYPE_ROCK": 5,
        "TYPE_GROUND": 5,
        "TYPE_DARK": 3,
        "TYPE_STEEL": 2,
        "TYPE_GHOST": 2,
    },
    "mountain": {
        "TYPE_ROCK": 4,
        "TYPE_GROUND": 3,
        "TYPE_FLYING": 3,
        "TYPE_FIGHTING": 2,
        "TYPE_FIRE": 1,
    },
    "water": {
        "TYPE_WATER": 6,
        "TYPE_ICE": 2,
        "TYPE_FLYING": 1,
    },
    "fishing": {
        "TYPE_WATER": 8,
        "TYPE_DRAGON": 1,
    },
    "desert": {
        "TYPE_GROUND": 6,
        "TYPE_ROCK": 4,
        "TYPE_FIRE": 3,
        "TYPE_BUG": 1,
    },
    "snow": {
        "TYPE_ICE": 7,
        "TYPE_WATER": 2,
        "TYPE_ROCK": 1,
    },
    "urban": {
        "TYPE_ELECTRIC": 4,
        "TYPE_NORMAL": 4,
        "TYPE_POISON": 2,
        "TYPE_STEEL": 2,
    },
    "default": {},
}

SLOT_ENV_MAP = {
    "water_mons": "water",
    "fishing_mons": "fishing",
    "rock_smash_mons": "cave",
}

# ------------------------------------------------------------
# Utility & Recursive #include expansion
# ------------------------------------------------------------

def log(message):
    print("[V6.2]", message, flush=True)


def read_text(path):
    if not path.exists():
        raise FileNotFoundError(f"找不到文件: {path}")
    return path.read_text(encoding="utf-8")


def resolve_include_path(base_dir, inc_rel):
    candidates = [
        base_dir / inc_rel,
        ROOT / inc_rel,
        ROOT / "src" / inc_rel,
        ROOT / "include" / inc_rel,
    ]
    for candidate in candidates:
        if candidate.exists() and candidate.is_file():
            return candidate
    return None


def read_text_with_includes(path, visited=None, include_stats=None):
    if visited is None:
        visited = set()
    if include_stats is None:
        include_stats = Counter()

    resolved = path.resolve()
    if resolved in visited:
        return ""
    visited.add(resolved)

    text = read_text(path)
    base_dir = path.parent

    def _replace_include(match):
        inc_rel = match.group(1)
        inc_path = resolve_include_path(base_dir, inc_rel)
        if inc_path is None:
            include_stats["missing"] += 1
            return match.group(0)
        include_stats["expanded"] += 1
        expanded = read_text_with_includes(inc_path, visited, include_stats)
        return f"\n/* BEGIN INCLUDE: {inc_rel} */\n{expanded}\n/* END INCLUDE: {inc_rel} */\n"

    return re.sub(
        r'^\s*#include\s+["<]([^">]+)[">]',
        _replace_include,
        text,
        flags=re.MULTILINE,
    )


# ------------------------------------------------------------
# Parse species constants & info blocks
# ------------------------------------------------------------

def parse_species_constants(text):
    patterns = [
        r"^\s*(SPECIES_[A-Z0-9_]+)\s*=\s*[^,\n]+,?",
        r"^\s*#define\s+(SPECIES_[A-Z0-9_]+)\s+\S+",
    ]
    result = set()
    for pattern in patterns:
        result.update(re.findall(pattern, text, re.MULTILINE))
    return result


def extract_species_blocks(text):
    starts = list(re.finditer(
        r"\[\s*(SPECIES_[A-Z0-9_]+)\s*\]\s*=\s*\{",
        text,
        re.MULTILINE
    ))
    blocks = {}

    for match in starts:
        name = match.group(1)
        content_start = match.end()
        depth = 1
        pos = content_start
        state = "normal"

        while pos < len(text) and depth > 0:
            char = text[pos]
            next_char = text[pos + 1] if pos + 1 < len(text) else ""

            if state == "normal":
                if char == "/" and next_char == "*":
                    state = "block_comment"
                    pos += 2
                    continue
                if char == "/" and next_char == "/":
                    state = "line_comment"
                    pos += 2
                    continue
                if char == '"':
                    state = "string"
                elif char == "'":
                    state = "char"
                elif char == "{":
                    depth += 1
                elif char == "}":
                    depth -= 1
                    if depth == 0:
                        blocks[name] = text[content_start:pos]
                        break
            elif state == "block_comment":
                if char == "*" and next_char == "/":
                    state = "normal"
                    pos += 2
                    continue
            elif state == "line_comment":
                if char == "\n":
                    state = "normal"
            elif state == "string":
                if char == "\\":
                    pos += 2
                    continue
                if char == '"':
                    state = "normal"
            elif state == "char":
                if char == "\\":
                    pos += 2
                    continue
                if char == "'":
                    state = "normal"
            pos += 1

    return blocks


def extract_all_macro_contents(text, macro_name):
    results = []
    pattern = re.compile(r"\b" + re.escape(macro_name) + r"\s*\(")

    for match in pattern.finditer(text):
        start = match.end()
        depth = 1
        pos = start
        while pos < len(text) and depth > 0:
            char = text[pos]
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
                if depth == 0:
                    results.append(text[start:pos])
                    break
            pos += 1

    return results


def parse_types(block):
    match = re.search(
        r"\.types\s*=\s*(?:MON_TYPES\s*\((.*?)\)|\{(.*?)\})",
        block,
        re.DOTALL
    )
    if not match:
        return set()
    content = match.group(1) if match.group(1) is not None else match.group(2)
    return set(re.findall(r"\bTYPE_[A-Z0-9_]+\b", content))


def parse_bst(block):
    fields = ("baseHP", "baseAttack", "baseDefense", "baseSpAttack", "baseSpDefense", "baseSpeed")
    total = 0
    found = 0
    for field in fields:
        m = re.search(rf"\.{field}\s*=\s*(\d+)", block)
        if m:
            total += int(m.group(1))
            found += 1
    return total if found == len(fields) else None


def parse_evolution_targets(block):
    targets = set()
    for content in extract_all_macro_contents(block, "EVOLUTION"):
        targets.update(re.findall(r"\bSPECIES_[A-Z0-9_]+\b", content))
    return targets


def build_species_catalog():
    species_text = read_text_with_includes(SPECIES_HEADER)
    include_stats = Counter()
    info_text = read_text_with_includes(SPECIES_INFO, include_stats=include_stats)

    log(
        f"Include expansion: expanded={include_stats['expanded']}, "
        f"missing={include_stats['missing']}"
    )

    constants = parse_species_constants(species_text)
    blocks = extract_species_blocks(info_text)

    log(f"Species constants: {len(constants)}")
    log(f"Species info blocks: {len(blocks)}")

    if len(blocks) < 100:
        raise RuntimeError("Species info 条目过少，请检查是否运行了正确的脚本和文件")

    catalog = {}
    evolution_targets = set()
    skipped_by_header = 0

    use_constant_filter = bool(constants)
    if use_constant_filter and ALLOW_CATALOG_FALLBACK:
        matched = sum(1 for name in blocks if name in constants)
        if matched < max(100, int(len(blocks) * 0.25)):
            log(
                f"WARNING: species.h 仅匹配到 {matched}/{len(blocks)} 个条目，"
                "启用回退保留 species_info.h 全部条目。"
            )
            use_constant_filter = False

    for name, block in blocks.items():
        if use_constant_filter and name not in constants:
            skipped_by_header += 1
            continue

        catalog[name] = {
            "types": parse_types(block),
            "bst": parse_bst(block),
            "block": block,
        }
        evolution_targets.update(parse_evolution_targets(block))

    if skipped_by_header:
        log(f"Skipped by species.h filter: {skipped_by_header}")
    log(f"Catalog entries: {len(catalog)}")
    log(f"Evolution targets: {len(evolution_targets)}")

    if not catalog:
        raise RuntimeError("没有解析到可用 Species 目录")

    return catalog, evolution_targets


# ------------------------------------------------------------
# Species filters & Weighted pool
# ------------------------------------------------------------

def base_species_name(name):
    current = name
    changed = True
    while changed:
        changed = False
        for suffix in FORM_SUFFIXES_FOR_BASE:
            if current.endswith(suffix):
                current = current[: -len(suffix)]
                changed = True
                break
    return current


def is_special_form(name):
    return any(word in name for word in SPECIAL_WORDS)


def is_sub_form(name):
    return any(word in name for word in SUB_FORM_WORDS)


def is_regional_form(name):
    return any(word in name for word in REGIONAL_WORDS)


def is_excluded_species(name):
    if name in EXCLUDED_SPECIES:
        return True

    base = base_species_name(name)
    if base in EXCLUDED_SPECIES:
        return True

    if EXCLUDE_LEGENDARY and (name in LEGENDARY or base in LEGENDARY):
        return True
    if EXCLUDE_MYTHICAL and (name in MYTHICAL or base in MYTHICAL):
        return True
    if EXCLUDE_ULTRA_BEAST and (name in ULTRA_BEASTS or base in ULTRA_BEASTS):
        return True
    if EXCLUDE_PARADOX and (name in PARADOX or base in PARADOX):
        return True
    if EXCLUDE_SPECIAL_FORMS and (is_special_form(name) or is_special_form(base)):
        return True
    if EXCLUDE_SUB_FORMS and (is_sub_form(name) or is_sub_form(base)):
        return True
    if EXCLUDE_REGIONAL_FORMS and (is_regional_form(name) or is_regional_form(base)):
        return True
    return False


def build_candidates(catalog, evolution_targets):
    candidates = {}
    for name, info in catalog.items():
        if is_excluded_species(name):
            continue
        if EXCLUDE_EVOLUTIONS and name in evolution_targets:
            continue
        if not info["types"]:
            continue
        candidates[name] = info

    log(f"Available candidates: {len(candidates)}")
    if not candidates:
        raise RuntimeError("过滤后没有可用精灵")
    return candidates


def detect_environment(text):
    value = text.lower()

    if any(x in value for x in ("fishing", "old_rod", "good_rod", "super_rod")):
        return "fishing"
    if any(x in value for x in ("underwater", "water", "surf", "sea", "ocean", "lake", "pond", "river")):
        return "water"
    if any(x in value for x in ("snow", "ice", "frost", "glacier", "tundra")):
        return "snow"
    if any(x in value for x in ("desert", "sand", "dune", "oasis")):
        return "desert"
    if any(x in value for x in ("forest", "woods", "grove", "jungle", "tree")):
        return "forest"
    if any(x in value for x in ("cave", "cavern", "tunnel", "grotto", "mine")):
        return "cave"
    if any(x in value for x in ("mountain", "peak", "mt_", "ridge", "cliff", "rock")):
        return "mountain"
    if any(x in value for x in ("city", "town", "building", "urban", "alley", "power_plant")):
        return "urban"
    if any(x in value for x in ("grass", "route", "field", "meadow", "plain")):
        return "grass"

    return "default"


def resolve_slot_environment(entry_text, slot_key):
    if slot_key in SLOT_ENV_MAP:
        return SLOT_ENV_MAP[slot_key]
    env = detect_environment(entry_text)
    if env in ("water", "fishing", "default"):
        return "grass"
    return env


def species_weight(types, environment):
    weights = ENVIRONMENT_WEIGHTS.get(environment, ENVIRONMENT_WEIGHTS["default"])
    if not weights:
        return 1.0
    score = 0.0
    for mon_type in types:
        score += weights.get(mon_type, 1.0)
    return max(score, 0.5)


class WeightedPool:
    def __init__(self, candidates):
        self.candidates = candidates
        self.names = list(candidates.keys())
        self.types_by_name = {
            name: tuple(sorted(info["types"]))
            for name, info in candidates.items()
        }
        self.bst_by_name = {
            name: info.get("bst")
            for name, info in candidates.items()
        }
        self._cache = {}

    def _select_candidates(self, environment, max_level, map_used, global_used, level_strict, map_strict, global_strict):
        pool_names = []
        for name in self.names:
            if environment == "fishing" and FISHING_WATER_ONLY:
                if "TYPE_WATER" not in self.types_by_name[name]:
                    continue
            if level_strict and LOW_LEVEL_MAX_BST > 0 and max_level is not None and max_level <= LOW_LEVEL_THRESHOLD:
                bst = self.bst_by_name.get(name)
                if bst is not None and bst > LOW_LEVEL_MAX_BST:
                    continue
            if map_strict and MAX_DUP_PER_MAP > 0 and map_used.get(name, 0) >= MAX_DUP_PER_MAP:
                continue
            if global_strict and PREFER_GLOBAL_UNIQUE and global_used.get(name, 0) > 0:
                continue
            pool_names.append(name)
        return pool_names

    def sample(self, environment, max_level=None, map_used=None, global_used=None, stats=None):
        map_counts = map_used if map_used is not None else Counter()
        global_counts = global_used if global_used is not None else Counter()

        fallback_tiers = [
            (True, True, True, "strict"),
            (True, True, False, "global_fallback"),
            (False, True, False, "bst_fallback"),
            (False, False, False, "pool_fallback"),
        ]

        pool_names = []
        chosen_tier = "pool_fallback"
        for level_strict, map_strict, global_strict, tier_name in fallback_tiers:
            pool_names = self._select_candidates(
                environment,
                max_level,
                map_counts,
                global_counts,
                level_strict,
                map_strict,
                global_strict,
            )
            if pool_names:
                chosen_tier = tier_name
                break

        if stats is not None:
            stats["fallback_tiers"][chosen_tier] += 1

        cache_key = (environment, tuple(pool_names))
        if cache_key not in self._cache:
            self._cache[cache_key] = [
                species_weight(self.types_by_name[n], environment)
                for n in pool_names
            ]
        return random.choices(pool_names, weights=self._cache[cache_key], k=1)[0]


# ------------------------------------------------------------
# FRLG & wild_encounters.json traversal
# ------------------------------------------------------------

FRLG_WORDS = (
    "FIRE_RED",
    "FIRERED",
    "LEAF_GREEN",
    "LEAFGREEN",
    "FRLG",
)

SLOT_KEYS = (
    "mons",
    "land_mons",
    "water_mons",
    "rock_smash_mons",
    "fishing_mons",
    "hidden_mons",
)


def is_frlg_map(text):
    upper = text.upper()
    return any(word in upper for word in FRLG_WORDS)


def iter_mons_list(slot_value):
    if isinstance(slot_value, list):
        return slot_value
    if isinstance(slot_value, dict) and isinstance(slot_value.get("mons"), list):
        return slot_value["mons"]
    return []


def randomize_encounter_entry(entry, group_context, pool, global_used, stats, path_hint=""):
    if not isinstance(entry, dict):
        return

    entry_text = " ".join(
        str(x) for x in (
            path_hint,
            entry.get("map", ""),
            entry.get("base_label", ""),
        ) if x
    )

    if EXCLUDE_FRLG and is_frlg_map(entry_text):
        stats["frlg_skipped"] += 1
        return

    map_used = Counter()

    for key in SLOT_KEYS:
        mons = iter_mons_list(entry.get(key))
        if not mons:
            continue

        environment = resolve_slot_environment(entry_text, key)

        for slot in mons:
            if not isinstance(slot, dict) or not isinstance(slot.get("species"), str):
                continue

            max_level = slot.get("max_level")
            max_level = max_level if isinstance(max_level, int) else None

            new_species = pool.sample(
                environment,
                max_level=max_level,
                map_used=map_used,
                global_used=global_used,
                stats=stats,
            )
            slot["species"] = new_species
            map_used[new_species] += 1
            global_used[new_species] += 1

            stats["changed"] += 1
            stats["env_counts"][environment] += 1
            stats["species"][new_species] += 1


def walk_and_randomize(data, pool, global_used, stats, path_hint="", active_group=None):
    if isinstance(data, dict):
        group_ctx = active_group
        if data.get("for_maps") is True and isinstance(data.get("encounters"), list):
            group_ctx = data
            group_label = data.get("label", "")
            next_hint = f"{path_hint}/{group_label}".strip("/") if group_label else path_hint

            for idx, entry in enumerate(data["encounters"]):
                entry_map = entry.get("map", idx) if isinstance(entry, dict) else idx
                randomize_encounter_entry(
                    entry,
                    group_ctx,
                    pool,
                    global_used,
                    stats,
                    path_hint=f"{next_hint}/{entry_map}".strip("/"),
                )
            return

        current_name = data.get("map") or data.get("label") or data.get("name") or ""
        next_hint = f"{path_hint}/{current_name}".strip("/") if current_name else path_hint
        for key, value in data.items():
            walk_and_randomize(
                value,
                pool,
                global_used,
                stats,
                path_hint=f"{next_hint}.{key}".strip("."),
                active_group=group_ctx,
            )

    elif isinstance(data, list):
        for idx, value in enumerate(data):
            walk_and_randomize(
                value,
                pool,
                global_used,
                stats,
                path_hint=f"{path_hint}[{idx}]",
                active_group=active_group,
            )


# ------------------------------------------------------------
# Backup, Seed & Main
# ------------------------------------------------------------

def resolve_seed(cli_seed):
    if cli_seed is not None:
        return cli_seed, "CLI --seed"
    if RANDOM_SEED is not None:
        return RANDOM_SEED, "RANDOM_SEED"
    return None, "system entropy"


def create_backup():
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = WILD_FILE.with_name(f"wild_encounters.backup_{timestamp}.json")
    shutil.copy2(WILD_FILE, backup)
    log(f"Backup created: {backup.name}")


def main():
    parser = argparse.ArgumentParser(
        description="Pokeemerald Expansion Wild Randomizer V6.2"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="模拟随机化，不写入文件"
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="固定随机种子，方便重复生成（优先于 RANDOM_SEED）"
    )
    args = parser.parse_args()

    effective_seed, seed_source = resolve_seed(args.seed)
    if effective_seed is not None:
        random.seed(effective_seed)
    log(f"Seed: {effective_seed} (source: {seed_source})")

    log("Starting V6.2 randomizer...")

    catalog, evolution_targets = build_species_catalog()
    candidates = build_candidates(catalog, evolution_targets)
    pool = WeightedPool(candidates)

    original_data = json.loads(read_text(WILD_FILE))
    randomized_data = json.loads(json.dumps(original_data))

    global_used = Counter()
    stats = {
        "changed": 0,
        "frlg_skipped": 0,
        "env_counts": Counter(),
        "species": Counter(),
        "fallback_tiers": Counter(),
    }

    walk_and_randomize(randomized_data, pool, global_used, stats)

    log(f"Changed slots: {stats['changed']}")
    log(f"FRLG skipped entries: {stats['frlg_skipped']}")

    print("\n========== ENVIRONMENT COUNTS ==========")
    for env, count in stats["env_counts"].most_common():
        print(f"{env}: {count}")

    print("\n========== FALLBACK TIERS ==========")
    for tier, count in stats["fallback_tiers"].most_common():
        print(f"{tier}: {count}")

    print("\n========== TOP 30 SPECIES ==========")
    for name, count in stats["species"].most_common(30):
        print(f"{name}: {count}")
    print("========================================")

    if args.dry_run or DEFAULT_DRY_RUN:
        log("DRY RUN: No files were changed.")
        return

    if stats["changed"] == 0:
        raise RuntimeError("没有修改任何遭遇槽位，停止写入以保护原文件")

    create_backup()

    WILD_FILE.write_text(
        json.dumps(randomized_data, ensure_ascii=False, indent=4) + "\n",
        encoding="utf-8"
    )
    log("Randomization completed successfully.")


if __name__ == "__main__":
    main()