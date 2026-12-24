import re
import os
import json
import random
import shutil
import tempfile
import argparse
from pathlib import Path
from datetime import datetime
from collections import Counter

# ============================================================
# Pokeemerald Expansion Wild Randomizer V7.1 (Global Unique Edition)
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
EXCLUDE_EVOLUTIONS = True  # first-stage-only mode

# 高 BST 神兽/形态兜底过滤
# BST is audit-only. Do not classify ordinary high-BST species as legendary.
EXCLUDE_HIGH_BST_LEGEND_FALLBACK = False
LEGEND_FALLBACK_MIN_BST = 580

# 高 BST 检测与写盘拦截阈值（严格大于该值算超标）
HIGH_BST_AUDIT_THRESHOLD = 580
ABORT_ON_HIGH_BST_LEAK = False

# 水系与钓鱼槽位硬过滤（只允许含 TYPE_WATER 的宝可梦）
WATER_MONS_WATER_ONLY = True
FISHING_WATER_ONLY = True
# 开启后，水系/钓鱼槽位在回退时绝不退回全池（防止非水系混入）
STRICT_WATER_ENV_LOCK = True
# 写盘前审计：若水系/钓鱼槽位仍含非水系，则中止写入保护原文件
ABORT_ON_WATER_LEAK = True

# 同一张地图（整图）内，同一物种最多允许出现几次（0 表示不限制）
MAX_DUP_PER_MAP = 1

# 是否启用全局去重（优先选未在全表出现过的物种，耗尽后自动回退）
PREFER_GLOBAL_UNIQUE = True

# 全局频次软降权系数（0 表示关闭；越大越抑制单物种霸榜）
GLOBAL_FREQ_PENALTY = 0.20
MIN_WEIGHT_FLOOR = 0.05

# 低等级槽位（max_level <= LOW_LEVEL_THRESHOLD）的 BST 上限（0 表示不限制）
LOW_LEVEL_THRESHOLD = 6
LOW_LEVEL_MAX_BST = 430

# 当 species.h 解析结果偏少或采用新版宏定义时，是否允许回退保留 species_info 中的合法条目
ALLOW_CATALOG_FALLBACK = True

# Exclude FireRed / LeafGreen / Sevii exclusive maps when recognizable.
EXCLUDE_FRLG = True

# Set to True to avoid changing existing data until reviewed.
DEFAULT_DRY_RUN = True  # safe by default; pass --write to modify wild_encounters.json

# ------------------------------------------------------------
# Explicit exclusion lists
# ------------------------------------------------------------

EXCLUDED_SPECIES = {
    "SPECIES_NONE",
    "SPECIES_EGG",
    "SPECIES_PIKACHU_PARTNER",
    "SPECIES_EEVEE_PARTNER",
    "SPECIES_PALAFIN_ZERO",
    "SPECIES_PALAFIN_HERO",
    "SPECIES_ZACIAN_HERO",
    "SPECIES_ZACIAN_CROWNED_SWORD",
    "SPECIES_ZAMAZENTA_HERO",
    "SPECIES_ZAMAZENTA_CROWNED_SHIELD",
    "SPECIES_ZYGARDE_10_AURA_BREAK",
    "SPECIES_ZYGARDE_10_POWER_CONSTRUCT",
    "SPECIES_ZYGARDE_50_AURA_BREAK",
    "SPECIES_ZYGARDE_50_POWER_CONSTRUCT",
    "SPECIES_ZYGARDE_COMPLETE",
    "SPECIES_NECROZMA_ULTRA",
    "SPECIES_NECROZMA_DUSK_MANE",
    "SPECIES_NECROZMA_DAWN_WINGS",
    "SPECIES_XERNEAS_ACTIVE",
    "SPECIES_XERNEAS_NEUTRAL",
    "SPECIES_TOXEL",
    "SPECIES_TOXTRICITY",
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
    "SPECIES_RESHIRAM", "SPECIES_ZEKROM", "SPECIES_KYUREM", "SPECIES_NECROZMA",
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
    "SPECIES_CALYREX", "SPECIES_CALYREX_ICE", "SPECIES_CALYREX_SHADOW",
    "SPECIES_KYUREM_BLACK", "SPECIES_KYUREM_WHITE", "SPECIES_ENAMORUS",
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

FORM_EXCLUDE_TOKENS = (
    "_HERO", "_ZERO", "_MEGA", "_MEGA_X", "_MEGA_Y", "_MEGA_Z",
    "_PRIMAL", "_GIGANTAMAX", "_GMAX",
    "_ETERNAMAX", "_ETERNAL", "_TOTEM", "_ASH", "_BATTLE_BOND",
    "_ORIGIN", "_THERIAN", "_INCARNATE", "_SKY", "_ZEN",
    "_LOW_KEY", "_AMPED", "_COMPLETE", "_UNBOUND", "_ALTERED",
    "_RESOLUTE", "_ORDINARY", "_PARTNER", "_COSPLAY", "_CAP",
    "_BLACK", "_WHITE", "_ICE", "_SHADOW",
    "_STAR", "_BELLE", "_LIBRE", "_PHD", "_POP_STAR", "_PIROUETTE",
    "_ARIA", "_ZEN_MODE", "_TERASTAL", "_STELLAR", "_CROWNED",
    "_CROWNED_SWORD", "_CROWNED_SHIELD", "_ULTRA", "_DUSK_MANE",
    "_DAWN_WINGS", "_AURA_BREAK", "_POWER_CONSTRUCT", "_ACTIVE",
    "_NEUTRAL", "_10", "_50",
)

SPECIAL_WORDS = FORM_EXCLUDE_TOKENS

SUB_FORM_WORDS = (
    "_GORGING", "_GULPING", "_SOLO", "_SCHOOL", "_SUNNY", "_RAINY",
    "_SNOWY", "_HEAT", "_WASH", "_FROST", "_FAN", "_MOW",
    "_SPRING", "_SUMMER", "_AUTUMN", "_WINTER", "_GREEN", "_BLUE",
    "_YELLOW", "_WHITE", "_CURLY", "_DROOPY", "_STRETCHY",
    "_EAST", "_WEST", "_NORMAL",
    "_AQUA", "_BLAZE", "_COMBAT",
    "_RED_STRIPED", "_BLUE_STRIPED", "_WHITE_STRIPED",
)

REGIONAL_WORDS = (
    "_ALOLA", "_ALOLAN", "_GALAR", "_GALARIAN",
    "_HISUI", "_HISUIAN", "_PALDEA", "_PALDEAN",
)

FORM_SUFFIXES_FOR_BASE = tuple(
    sorted(set(SPECIAL_WORDS + SUB_FORM_WORDS + REGIONAL_WORDS), key=len, reverse=True)
)

# ------------------------------------------------------------
# Environment type weights & slot mapping
# ------------------------------------------------------------

ENVIRONMENT_WEIGHTS = {
    "grass": {
        "TYPE_GRASS": 5, "TYPE_BUG": 4, "TYPE_NORMAL": 3,
        "TYPE_FLYING": 2, "TYPE_POISON": 2, "TYPE_FAIRY": 2,
    },
    "forest": {
        "TYPE_GRASS": 5, "TYPE_BUG": 5, "TYPE_POISON": 3,
        "TYPE_FLYING": 3, "TYPE_DARK": 2,
    },
    "cave": {
        "TYPE_ROCK": 5, "TYPE_GROUND": 5, "TYPE_DARK": 3,
        "TYPE_STEEL": 2, "TYPE_GHOST": 2,
    },
    "mountain": {
        "TYPE_ROCK": 4, "TYPE_GROUND": 3, "TYPE_FLYING": 3,
        "TYPE_FIGHTING": 2, "TYPE_FIRE": 1,
    },
    "water": {
        "TYPE_WATER": 6, "TYPE_ICE": 2, "TYPE_FLYING": 1,
    },
    "fishing": {
        "TYPE_WATER": 8, "TYPE_DRAGON": 1,
    },
    "desert": {
        "TYPE_GROUND": 6, "TYPE_ROCK": 4, "TYPE_FIRE": 3, "TYPE_BUG": 1,
    },
    "snow": {
        "TYPE_ICE": 7, "TYPE_WATER": 2, "TYPE_ROCK": 1,
    },
    "urban": {
        "TYPE_ELECTRIC": 4, "TYPE_NORMAL": 4, "TYPE_POISON": 2, "TYPE_STEEL": 2,
    },
    "volcano": {"TYPE_FIRE": 7, "TYPE_ROCK": 4, "TYPE_GROUND": 2, "TYPE_POISON": 1},
    "swamp": {"TYPE_POISON": 5, "TYPE_WATER": 4, "TYPE_BUG": 3, "TYPE_GRASS": 2, "TYPE_GROUND": 2},
    "beach": {"TYPE_WATER": 5, "TYPE_GROUND": 2, "TYPE_FLYING": 2, "TYPE_NORMAL": 1},
    "power_plant": {"TYPE_ELECTRIC": 8, "TYPE_STEEL": 2, "TYPE_POISON": 1},
    "ruins": {"TYPE_GHOST": 4, "TYPE_PSYCHIC": 3, "TYPE_ROCK": 2, "TYPE_DARK": 2},
    "sky": {"TYPE_FLYING": 7, "TYPE_DRAGON": 2, "TYPE_PSYCHIC": 1},
    "underwater": {"TYPE_WATER": 8, "TYPE_ROCK": 1, "TYPE_DRAGON": 1},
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
    print("[V7.1]", message, flush=True)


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


def parse_catch_rate(block):
    # Expansion data normally stores .catchRate as an integer; absent values stay unknown.
    m = re.search(r"\.catchRate\s*=\s*(\d+)", block)
    return int(m.group(1)) if m else None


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


def parse_legend_flags(block):
    return bool(re.search(
        r"\.(?:isLegendary|isMythical|isUltraBeast|isParadox|isRestricted)\s*=\s*TRUE",
        block
    ))


def is_form_like_species(name):
    return any(tok in name for tok in FORM_SUFFIXES_FOR_BASE)


def parse_evolution_targets(block):
    targets = set()
    for content in extract_all_macro_contents(block, "EVOLUTION"):
        for sp in re.findall(r"\bSPECIES_[A-Z0-9_]+\b", content):
            # Keep regional evolution targets (e.g. HISUIAN GOODRA) in the
            # first-stage exclusion set. Exclude only battle/temporary/sub-form
            # variants that are not separate evolutionary stages.
            if is_special_form(sp) or is_sub_form(sp):
                continue
            targets.add(sp)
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
    legend_flag_count = 0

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

        is_legend_flag = parse_legend_flags(block)
        if is_legend_flag:
            legend_flag_count += 1

        catalog[name] = {
            "types": parse_types(block),
            "bst": parse_bst(block),
            "catch_rate": parse_catch_rate(block),
            "is_legend_flag": is_legend_flag,
            "block": block,
        }
        evolution_targets.update(parse_evolution_targets(block))

    if skipped_by_header:
        log(f"Skipped by species.h filter: {skipped_by_header}")
    log(f"Catalog entries: {len(catalog)} (legend/special flags={legend_flag_count})")
    log(f"Evolution targets (base-chain): {len(evolution_targets)}")

    if not catalog:
        raise RuntimeError("没有解析到可用 Species 目录")

    return catalog, evolution_targets, constants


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
    return any(tok in name for tok in FORM_EXCLUDE_TOKENS)


def is_sub_form(name):
    return any(word in name for word in SUB_FORM_WORDS)


def is_regional_form(name):
    return any(word in name for word in REGIONAL_WORDS)


def is_excluded_species(name, info=None, filter_stats=None):
    if name in EXCLUDED_SPECIES:
        if filter_stats is not None:
            filter_stats["explicit"] += 1
        return True

    if EXCLUDE_SPECIAL_FORMS and is_special_form(name):
        if filter_stats is not None:
            filter_stats["form_token"] += 1
        return True

    base = base_species_name(name)
    if base in EXCLUDED_SPECIES:
        if filter_stats is not None:
            filter_stats["explicit_base"] += 1
        return True

    if EXCLUDE_LEGENDARY and (name in LEGENDARY or base in LEGENDARY):
        if filter_stats is not None:
            filter_stats["legendary"] += 1
        return True
    if EXCLUDE_MYTHICAL and (name in MYTHICAL or base in MYTHICAL):
        if filter_stats is not None:
            filter_stats["mythical"] += 1
        return True
    if EXCLUDE_ULTRA_BEAST and (name in ULTRA_BEASTS or base in ULTRA_BEASTS):
        if filter_stats is not None:
            filter_stats["ultra_beast"] += 1
        return True
    if EXCLUDE_PARADOX and (name in PARADOX or base in PARADOX):
        if filter_stats is not None:
            filter_stats["paradox"] += 1
        return True
    if EXCLUDE_SUB_FORMS and is_sub_form(name):
        if filter_stats is not None:
            filter_stats["sub_form"] += 1
        return True
    if EXCLUDE_REGIONAL_FORMS and is_regional_form(name):
        if filter_stats is not None:
            filter_stats["regional_form"] += 1
        return True

    if info is not None:
        if EXCLUDE_LEGENDARY and info.get("is_legend_flag"):
            if filter_stats is not None:
                filter_stats["flag_excluded"] += 1
            return True
        bst = info.get("bst")

    return False


def build_candidates(catalog, evolution_targets):
    candidates = {}
    filter_stats = Counter()
    water_candidates = 0

    for name, info in catalog.items():
        if is_excluded_species(name, info=info, filter_stats=filter_stats):
            continue
        if EXCLUDE_EVOLUTIONS and name in evolution_targets:
            filter_stats["evolution"] += 1
            continue
        if not info["types"]:
            filter_stats["no_types"] += 1
            continue
        candidates[name] = info
        if "TYPE_WATER" in info["types"]:
            water_candidates += 1

    log(f"Available candidates: {len(candidates)} (water={water_candidates})")
    if filter_stats:
        summary = ", ".join(f"{k}={v}" for k, v in filter_stats.most_common())
        log(f"Filter breakdown: {summary}")
    if not candidates:
        raise RuntimeError("过滤后没有可用精灵")
    return candidates


def detect_environment(text):
    value = text.lower()
    if any(x in value for x in ("fishing", "old_rod", "good_rod", "super_rod")):
        return "fishing"
    if any(x in value for x in ("underwater", "under_water", "seafloor")):
        return "underwater"
    if any(x in value for x in ("power_plant", "powerplant", "generator", "electrode_room")):
        return "power_plant"
    if any(x in value for x in ("volcano", "mt_chimney", "fiery_path", "magma")):
        return "volcano"
    if any(x in value for x in ("swamp", "marsh", "wetland", "mangrove")):
        return "swamp"
    if any(x in value for x in ("beach", "shore", "coast", "seashore")):
        return "beach"
    if any(x in value for x in ("ruin", "temple", "tomb", "ancient")):
        return "ruins"
    if any(x in value for x in ("sky", "cloud", "stratosphere", "soaring")):
        return "sky"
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
    if any(x in value for x in ("city", "town", "building", "urban", "alley")):
        return "urban"
    if any(x in value for x in ("grass", "route", "field", "meadow", "plain")):
        return "grass"
    return "default"


REGION_KEYWORDS = {
    "kanto": ("kanto", "pallet", "viridian", "pewter", "cerulean", "vermilion", "celadon", "saffron", "fuchsia", "cinnabar"),
    "johto": ("johto", "new_bark", "cherrygrove", "violet", "azalea", "goldenrod", "ecruteak", "olivine", "mahogany", "blackthorn"),
    "hoenn": ("hoenn", "littleroot", "oldale", "petalburg", "rustboro", "dewford", "mauville", "lavaridge", "fortree", "lilycove", "mossdeep", "sootopolis"),
    "sinnoh": ("sinnoh", "twinleaf", "sandgem", "jubilife", "oreburgh", "floaroma", "eterna", "hearthome", "solaceon", "veilstone", "pastoria", "canalave", "snowpoint"),
    "unova": ("unova", "nuvema", "accumula", "striaton", "nacrene", "castelia", "nimbasa", "driftveil", "mistralton", "icirrus", "opelucid"),
    "kalos": ("kalos", "vaniville", "aquacorde", "santalune", "lumiose", "camphrier", "cyllage", "shalour", "coumarine", "laverre", "anistar", "snowbelle"),
    "alola": ("alola", "melemele", "akala", "ulaula", "poni", "hauoli", "iki_town"),
    "galar": ("galar", "wedgehurst", "motostoke", "turffield", "hulbury", "hammerlocke", "circhester", "spikemuth", "wyndon"),
    "paldea": ("paldea", "cabo_poco", "los_platos", "mesagoza", "cortondo", "artazon", "levincia", "cascarrafa", "medali", "montenevera", "alfornada"),
}

REGIONAL_TYPE_WEIGHTS = {
    "kanto": {"TYPE_NORMAL": 1.04, "TYPE_POISON": 1.05},
    "johto": {"TYPE_BUG": 1.08, "TYPE_GRASS": 1.04},
    "hoenn": {"TYPE_WATER": 1.08, "TYPE_FIRE": 1.04},
    "sinnoh": {"TYPE_ICE": 1.08, "TYPE_STEEL": 1.05},
    "unova": {"TYPE_DARK": 1.06, "TYPE_ELECTRIC": 1.04},
    "kalos": {"TYPE_FAIRY": 1.08, "TYPE_FLYING": 1.04},
    "alola": {"TYPE_WATER": 1.06, "TYPE_FIRE": 1.05, "TYPE_GRASS": 1.04},
    "galar": {"TYPE_STEEL": 1.07, "TYPE_FIGHTING": 1.04},
    "paldea": {"TYPE_GROUND": 1.06, "TYPE_DRAGON": 1.04},
}


def detect_region(text):
    value = text.lower()
    matches = []
    for region, keywords in REGION_KEYWORDS.items():
        if any(word in value for word in keywords):
            matches.append(region)
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        return "unknown"

    # This script targets the native Pokeemerald Expansion encounter dataset.
    # After FRLG/Sevii maps are excluded, MAP_* entries without another region
    # marker belong to the Hoenn map set; do not leave them as unknown.
    if "map_" in value and not is_frlg_map(value):
        return "hoenn"
    return "unknown"


def resolve_slot_environment(entry_text, slot_key):
    if slot_key in SLOT_ENV_MAP:
        return SLOT_ENV_MAP[slot_key]
    env = detect_environment(entry_text)
    if env in ("water", "fishing", "default"):
        return "grass"
    return env


def species_weight(types, environment, catch_rate=None, region="unknown"):
    weights = ENVIRONMENT_WEIGHTS.get(environment, ENVIRONMENT_WEIGHTS["default"])
    if weights:
        score = sum(weights.get(mon_type, 1.0) for mon_type in types)
    else:
        score = 1.0
    # Natural rarity: lower catch rate => less frequent appearance.
    if catch_rate is not None:
        if catch_rate <= 45:
            score *= 0.38
        elif catch_rate <= 90:
            score *= 0.58
        elif catch_rate <= 120:
            score *= 0.78
        elif catch_rate >= 200:
            score *= 1.18
    for mon_type in types:
        score *= REGIONAL_TYPE_WEIGHTS.get(region, {}).get(mon_type, 1.0)
    return max(score, 0.05)


class WeightedPool:
    def __init__(self, candidates, rng=None):
        self.candidates = candidates
        self.rng = rng if rng is not None else random.Random()
        self.names = list(candidates.keys())
        self.types_by_name = {
            name: tuple(sorted(info["types"]))
            for name, info in candidates.items()
        }
        self.water_names = [
            name for name in self.names
            if "TYPE_WATER" in self.types_by_name[name]
        ]
        self.bst_by_name = {name: info.get("bst") for name, info in candidates.items()}
        self.catch_rate_by_name = {name: info.get("catch_rate") for name, info in candidates.items()}
        self._weight_cache = {}

    def _requires_water(self, environment):
        return (
            (environment == "fishing" and FISHING_WATER_ONLY)
            or (environment in ("water", "underwater") and WATER_MONS_WATER_ONLY)
        )

    def _get_weights(self, environment, pool_names, global_counts=None, region="unknown"):
        cache_key = f"{region}:{environment}"
        env_cache = self._weight_cache.setdefault(cache_key, {})
        missing = [n for n in pool_names if n not in env_cache]
        if missing:
            for n in missing:
                env_cache[n] = species_weight(self.types_by_name[n], environment, self.catch_rate_by_name.get(n), region)
        if not global_counts or GLOBAL_FREQ_PENALTY <= 0:
            return [env_cache[n] for n in pool_names]
        return [
            max(MIN_WEIGHT_FLOOR, env_cache[n] / (1.0 + GLOBAL_FREQ_PENALTY * global_counts.get(n, 0)))
            for n in pool_names
        ]

    def _select_candidates(
        self,
        environment,
        max_level,
        map_used,
        global_used,
        env_strict,
        level_strict,
        map_strict,
        global_strict,
    ):
        need_water = self._requires_water(environment)
        pool_names = []
        for name in self.names:
            if env_strict and need_water and "TYPE_WATER" not in self.types_by_name[name]:
                continue
            if (
                level_strict
                and LOW_LEVEL_MAX_BST > 0
                and max_level is not None
                and max_level <= LOW_LEVEL_THRESHOLD
            ):
                bst = self.bst_by_name.get(name)
                if bst is not None and bst > LOW_LEVEL_MAX_BST:
                    continue
            if map_strict and MAX_DUP_PER_MAP > 0 and map_used.get(name, 0) >= MAX_DUP_PER_MAP:
                continue
            if global_strict and PREFER_GLOBAL_UNIQUE and global_used.get(name, 0) > 0:
                continue
            pool_names.append(name)
        return pool_names

    def sample(self, environment, max_level=None, map_used=None, global_used=None, stats=None, context_hint="", region="unknown"):
        map_counts = map_used if map_used is not None else Counter()
        global_counts = global_used if global_used is not None else Counter()
        need_water = self._requires_water(environment)

        # Global uniqueness has priority over map-duplicate and low-level BST
        # preferences. First exhaust every eligible unused candidate, relaxing
        # map/level preferences as needed; only then permit global repeats.
        fallback_tiers = [
            (True,  True,  True,  True,  "strict"),
            (True,  True,  False, True,  "unique_relax_map"),
            (True,  False, False, True,  "unique_relax_level_map"),
            (True,  True,  True,  False, "global_repeat"),
            (True,  True,  False, False, "global_repeat_relax_map"),
            (True,  False, False, False, "global_repeat_relax_level_map"),
        ]
        if not (STRICT_WATER_ENV_LOCK and need_water):
            fallback_tiers.append((False, False, False, False, "pool_fallback"))

        pool_names = []
        chosen_tier = fallback_tiers[-1][4]
        for env_strict, level_strict, map_strict, global_strict, tier_name in fallback_tiers:
            pool_names = self._select_candidates(
                environment,
                max_level,
                map_counts,
                global_counts,
                env_strict,
                level_strict,
                map_strict,
                global_strict,
            )
            if pool_names:
                chosen_tier = tier_name
                break

        if not pool_names:
            if need_water:
                if self.water_names:
                    pool_names = self.water_names
                    chosen_tier = "water_emergency_fallback"
                    if stats is not None:
                        stats["water_emergency_fallbacks"] += 1
                elif ABORT_ON_WATER_LEAK:
                    raise RuntimeError(f"水系候选池为空，已中止抽样: {context_hint}")
                else:
                    pool_names = self.names
                    chosen_tier = "water_pool_empty_fallback"
                    if stats is not None:
                        stats["water_pool_empty"] += 1
                        stats["water_empty_contexts"][context_hint or environment] += 1
                    log(
                        f"ALERT: 水系候选池为空，已退回全池 "
                        f"(env={environment}, context={context_hint})"
                    )
            else:
                pool_names = self.names
                chosen_tier = "empty_fallback"

        if stats is not None:
            stats["fallback_tiers"][chosen_tier] += 1

        weights = self._get_weights(environment, pool_names, global_counts=global_counts, region=region)
        if sum(weights) <= 0:
            chosen = self.rng.choice(pool_names)
        else:
            chosen = self.rng.choices(pool_names, weights=weights, k=1)[0]

        if need_water and "TYPE_WATER" not in self.types_by_name.get(chosen, ()):
            if stats is not None:
                stats["water_non_water_leaks"] += 1
                stats["water_leak_species"][chosen] += 1
            if self.water_names:
                chosen = self.rng.choice(self.water_names)
            elif ABORT_ON_WATER_LEAK:
                raise RuntimeError(f"拒绝写入非水系物种 {chosen} 到 {context_hint}")

        return chosen


# ------------------------------------------------------------
# FRLG & wild_encounters.json traversal
# ------------------------------------------------------------

FRLG_WORDS = (
    "FIRE_RED",
    "FIRERED",
    "LEAF_GREEN",
    "LEAFGREEN",
    "FRLG",
    "SEVII",
    "ONE_ISLAND",
    "TWO_ISLAND",
    "THREE_ISLAND",
    "FOUR_ISLAND",
    "FIVE_ISLAND",
    "SIX_ISLAND",
    "SEVEN_ISLAND",
    "RESORT_GORGEOUS",
    "WATER_LABYRINTH",
    "TRAINER_TOWER",
    "ALTERING_CAVE",
    "PATTERN_BUSH",
    "LOST_CAVE",
    "ICEFALL_CAVE",
    "DOTTED_HOLE",
    "TANOBY_RUINS",
    "MT_EMBER",
    "BERRY_FOREST",
    "ROCKET_WAREHOUSE",
    "OUTCAST_ISLAND",
    "GREEN_PATH",
    "NAVEL_ROCK",
    "BIRTH_ISLAND",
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


def randomize_encounter_entry(entry, group_context, pool, global_used, stats, path_hint="", map_usage_cache=None):
    if not isinstance(entry, dict):
        return

    entry_text = " ".join(
        str(x) for x in (
            entry.get("map", ""),
            entry.get("base_label", ""),
            path_hint,
        ) if x
    )

    if EXCLUDE_FRLG and is_frlg_map(entry_text):
        stats["frlg_skipped"] += 1
        skipped_maps = stats.setdefault("frlg_skipped_maps", [])
        map_name = entry.get("map") or path_hint
        if map_name and map_name not in skipped_maps:
            skipped_maps.append(map_name)
        return

    map_name = str(entry.get("map") or path_hint)
    group_name = str(group_context.get("label", "")) if isinstance(group_context, dict) else ""
    map_identity = f"{group_name}::{map_name}" if group_name else map_name
    map_used = (map_usage_cache.setdefault(map_identity, Counter()) if map_usage_cache is not None else Counter())
    region = detect_region(entry_text)
    stats["region_counts"][region] += 1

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
                context_hint=f"{entry.get('map', path_hint)}.{key}",
                region=region,
            )
            slot["species"] = new_species
            map_used[new_species] += 1
            global_used[new_species] += 1

            stats["changed"] += 1
            stats["env_counts"][environment] += 1
            stats["species"][new_species] += 1



def walk_and_randomize(data, pool, global_used, stats, path_hint="", active_group=None, map_usage_cache=None):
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
                    map_usage_cache=map_usage_cache,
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
                map_usage_cache=map_usage_cache,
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
                map_usage_cache=map_usage_cache,
            )


def audit_water_slots(data, catalog, exclude_frlg=EXCLUDE_FRLG):
    violations = []

    def _scan(obj, ctx="", path_hint=""):
        if isinstance(obj, dict):
            entry_text = " ".join(
                str(x) for x in (
                    obj.get("map", ""),
                    obj.get("base_label", ""),
                    path_hint,
                ) if x
            )
            if exclude_frlg and is_frlg_map(entry_text):
                return

            current_ctx = obj.get("map") or ctx
            for key in ("water_mons", "fishing_mons"):
                mons = iter_mons_list(obj.get(key))
                for slot in mons:
                    if not isinstance(slot, dict):
                        continue
                    sp = slot.get("species")
                    if not isinstance(sp, str):
                        continue
                    types = catalog.get(sp, {}).get("types", set())
                    if "TYPE_WATER" not in types:
                        violations.append((f"{current_ctx}.{key}", sp))

            for k, v in obj.items():
                if k not in ("water_mons", "fishing_mons"):
                    _scan(v, current_ctx, f"{path_hint}.{k}".strip("."))

        elif isinstance(obj, list):
            for idx, item in enumerate(obj):
                _scan(item, f"{ctx}[{idx}]", f"{path_hint}[{idx}]")

    _scan(data)
    return violations


def audit_high_bst(data, catalog, candidates, threshold=HIGH_BST_AUDIT_THRESHOLD, exclude_frlg=EXCLUDE_FRLG):
    catalog_over = []
    for name, info in catalog.items():
        bst = info.get("bst")
        if bst is not None and bst > threshold:
            catalog_over.append((name, bst, name in candidates))
    catalog_over.sort(key=lambda x: (-x[1], x[0]))

    slot_hits = []
    species_counts = Counter()

    def _scan(obj, ctx="", path_hint=""):
        if isinstance(obj, dict):
            entry_text = " ".join(
                str(x) for x in (
                    obj.get("map", ""),
                    obj.get("base_label", ""),
                    path_hint,
                ) if x
            )
            if exclude_frlg and is_frlg_map(entry_text):
                return

            current_ctx = obj.get("map") or ctx
            for key in SLOT_KEYS:
                mons = iter_mons_list(obj.get(key))
                for slot in mons:
                    if not isinstance(slot, dict):
                        continue
                    sp = slot.get("species")
                    if not isinstance(sp, str):
                        continue
                    bst = catalog.get(sp, {}).get("bst")
                    if bst is not None and bst > threshold:
                        slot_hits.append((f"{current_ctx}.{key}", sp, bst))
                        species_counts[sp] += 1

            for k, v in obj.items():
                if k not in SLOT_KEYS:
                    _scan(v, current_ctx, f"{path_hint}.{k}".strip("."))

        elif isinstance(obj, list):
            for idx, item in enumerate(obj):
                _scan(item, f"{ctx}[{idx}]", f"{path_hint}[{idx}]")

    _scan(data)
    return catalog_over, slot_hits, species_counts


def print_high_bst_report(catalog_over, slot_hits, species_counts, threshold, show_limit=40, export_path=None):
    in_pool = [x for x in catalog_over if x[2]]
    print(f"\n========== HIGH BST (>{threshold}) AUDIT ==========")
    print(f"Catalog >{threshold}: {len(catalog_over)} | Still in candidates: {len(in_pool)} | Encounter slot hits: {len(slot_hits)}")

    if in_pool:
        preview = ", ".join(f"{name}({bst})" for name, bst, _ in in_pool[:show_limit])
        print("In-pool >threshold: " + preview)
        if len(in_pool) > show_limit:
            print(f"... (+{len(in_pool) - show_limit} more)")

    if species_counts:
        top_hits = ", ".join(f"{sp}({cnt})" for sp, cnt in species_counts.most_common(25))
        print("Slot hit species: " + top_hits)
        for ctx, sp, bst in slot_hits[:20]:
            print(f"  HIT: {ctx} -> {sp} (BST={bst})")
        if len(slot_hits) > 20:
            print(f"  ... (+{len(slot_hits) - 20} more hits)")
    print("====================================================")

    if export_path:
        payload = {
            "threshold": threshold,
            "catalog_over_count": len(catalog_over),
            "in_pool_count": len(in_pool),
            "slot_hits_count": len(slot_hits),
            "catalog_over": [
                {"species": n, "bst": b, "in_candidates": ok}
                for n, b, ok in catalog_over
            ],
            "species_hit_counts": dict(species_counts.most_common()),
            "slot_hits": [
                {"context": c, "species": s, "bst": b}
                for c, s, b in slot_hits
            ],
        }
        Path(export_path).write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        log(f"High BST report exported to {export_path}")


def collect_assigned_species_with_counts(data, exclude_frlg=EXCLUDE_FRLG):
    """Count species only in the same for_maps entries that randomizer processes."""
    counts = Counter()

    def _scan(obj, path_hint=""):
        if isinstance(obj, dict):
            if obj.get("for_maps") is True and isinstance(obj.get("encounters"), list):
                group_label = str(obj.get("label", ""))
                group_hint = f"{path_hint}/{group_label}".strip("/") if group_label else path_hint
                for idx, entry in enumerate(obj["encounters"]):
                    if not isinstance(entry, dict):
                        continue
                    entry_map = entry.get("map", idx)
                    entry_text = " ".join(str(x) for x in (
                        entry.get("map", ""), entry.get("base_label", ""),
                        f"{group_hint}/{entry_map}".strip("/"),
                    ) if x)
                    if exclude_frlg and is_frlg_map(entry_text):
                        continue
                    for key in SLOT_KEYS:
                        for slot in iter_mons_list(entry.get(key)):
                            if isinstance(slot, dict) and isinstance(slot.get("species"), str):
                                counts[slot["species"]] += 1
                return
            current_name = obj.get("map") or obj.get("label") or obj.get("name") or ""
            next_hint = f"{path_hint}/{current_name}".strip("/") if current_name else path_hint
            for key, value in obj.items():
                _scan(value, f"{next_hint}.{key}".strip("."))
        elif isinstance(obj, list):
            for idx, item in enumerate(obj):
                _scan(item, f"{path_hint}[{idx}]")

    _scan(data)
    return counts


def print_unassigned_report(catalog, candidates, stats, data, show_limit=80, export_path=None):
    actual_counts = collect_assigned_species_with_counts(data, exclude_frlg=EXCLUDE_FRLG)
    assigned_set = set(actual_counts.keys())

    stat_keys = set(stats.get("species", {}).keys())
    if stat_keys != assigned_set:
        log(
            f"WARN: stats 与实际 JSON 物种集合不一致 "
            f"(only_in_stats={len(stat_keys - assigned_set)}, only_in_json={len(assigned_set - stat_keys)})"
        )

    unassigned_candidates = sorted(set(candidates.keys()) - assigned_set)
    unassigned_water = [sp for sp in unassigned_candidates if "TYPE_WATER" in candidates[sp]["types"]]
    unassigned_non_water = [sp for sp in unassigned_candidates if "TYPE_WATER" not in candidates[sp]["types"]]
    filtered_out = sorted(set(catalog.keys()) - set(candidates.keys()))

    print("\n========== UNASSIGNED SPECIES REPORT ==========")
    print(
        f"Candidates total: {len(candidates)} | Assigned(JSON): {len(assigned_set)} "
        f"| Unassigned: {len(unassigned_candidates)}"
    )
    print(
        f"Unassigned (water): {len(unassigned_water)} "
        f"| Unassigned (non-water): {len(unassigned_non_water)}"
    )

    if unassigned_candidates:
        preview = unassigned_candidates[:show_limit]
        print("Unassigned candidates: " + ", ".join(preview))
        if len(unassigned_candidates) > show_limit:
            print(f"... (+{len(unassigned_candidates) - show_limit} more)")

    print(f"Filtered out from catalog: {len(filtered_out)}")
    print("================================================")

    if export_path:
        report_payload = {
            "candidates_total": len(candidates),
            "assigned_count": len(assigned_set),
            "unassigned_count": len(unassigned_candidates),
            "unassigned_water": unassigned_water,
            "unassigned_non_water": unassigned_non_water,
            "unassigned_candidates": unassigned_candidates,
            "filtered_out_count": len(filtered_out),
            "filtered_out": filtered_out,
        }
        Path(export_path).write_text(
            json.dumps(report_payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        log(f"Unassigned report exported to {export_path}")


def audit_time_weather_support(data):
    """Detect existing time/weather fields without injecting unknown game-schema keys."""
    found = Counter()
    time_keys = {"time", "time_of_day", "timeofday", "day_night", "daytime", "nighttime"}
    weather_keys = {"weather", "weather_type", "weather_mons", "rain_mons", "snow_mons", "sandstorm_mons"}
    def walk(obj):
        if isinstance(obj, dict):
            for key, value in obj.items():
                lower = str(key).lower()
                if lower in time_keys:
                    found["time_fields"] += 1
                if lower in weather_keys:
                    found["weather_fields"] += 1
                walk(value)
        elif isinstance(obj, list):
            for value in obj:
                walk(value)
    walk(data)
    return found


def validate_encounter_document(data, catalog, valid_species=None):
    # Encounter files may contain valid species constants whose species_info block is
    # absent from this parser/catalog (for example special legacy entries such as Unown).
    # Validate against species.h constants, not the filtered randomization catalog.
    if valid_species is None:
        valid_species = set(catalog.keys())
    if not isinstance(data, (dict, list)):
        raise RuntimeError("wild_encounters.json 顶层必须是 object 或 array")
    invalid = []
    slot_count = 0
    def walk(obj, ctx="root"):
        nonlocal slot_count
        if isinstance(obj, dict):
            for key in SLOT_KEYS:
                for slot in iter_mons_list(obj.get(key)):
                    if isinstance(slot, dict) and "species" in slot:
                        slot_count += 1
                        sp = slot.get("species")
                        if not isinstance(sp, str) or sp not in valid_species:
                            invalid.append((ctx, key, str(sp)))
            for key, value in obj.items():
                if key not in SLOT_KEYS:
                    walk(value, f"{ctx}.{key}")
        elif isinstance(obj, list):
            for i, value in enumerate(obj):
                walk(value, f"{ctx}[{i}]")
    walk(data)
    if invalid:
        raise RuntimeError(f"遭遇 JSON 中存在 {len(invalid)} 个未知物种/无效 species 字段；首项={invalid[0]}")
    if slot_count == 0:
        raise RuntimeError("没有发现可处理的野生遭遇槽位；拒绝写入")
    return slot_count


def atomic_write_json(target_path, payload):
    serialized = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=".wild_tmp_", dir=str(target_path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(serialized)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, target_path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


# ------------------------------------------------------------
# Backup, Seed & Main
# ------------------------------------------------------------

def parse_args():
    parser = argparse.ArgumentParser(description="Pokeemerald Expansion Wild Randomizer V7.1 Global Unique Edition")
    parser.add_argument("--seed", type=int, default=RANDOM_SEED)
    parser.add_argument("--dry-run", action="store_true", default=DEFAULT_DRY_RUN)
    parser.add_argument("--write", action="store_true", help="确认审计后写入 wild_encounters.json")
    parser.add_argument("--report-limit", type=int, default=80)
    parser.add_argument("--export-unassigned", type=str, default=None)
    parser.add_argument("--bst-threshold", type=int, default=HIGH_BST_AUDIT_THRESHOLD)
    parser.add_argument("--abort-on-high-bst", action="store_true", default=ABORT_ON_HIGH_BST_LEAK)
    parser.add_argument("--export-high-bst", type=str, default=None)
    return parser.parse_args()


def main():
    args = parse_args()
    seed = args.seed if args.seed is not None else random.SystemRandom().randrange(1, 10**9)
    rng = random.Random(seed)
    log(f"Using seed={seed}, dry_run={args.dry_run}, exclude_frlg={EXCLUDE_FRLG}")

    catalog, evolution_targets, valid_species = build_species_catalog()
    candidates = build_candidates(catalog, evolution_targets)
    pool = WeightedPool(candidates, rng=rng)

    data = json.loads(read_text(WILD_FILE))
    stats = {
        "changed": 0,
        "frlg_skipped": 0,
        "frlg_skipped_maps": [],
        "map_dup_violations": 0,
        "water_emergency_fallbacks": 0,
        "water_pool_empty": 0,
        "water_non_water_leaks": 0,
        "water_empty_contexts": Counter(),
        "water_leak_species": Counter(),
        "fallback_tiers": Counter(),
        "env_counts": Counter(),
        "species": Counter(),
        "region_counts": Counter(),
        "map_dup_details": [],
    }
    original_slot_count = validate_encounter_document(data, catalog, valid_species)
    global_used = Counter()
    map_usage_cache = {}
    walk_and_randomize(data, pool, global_used, stats, map_usage_cache=map_usage_cache)

    # Count map-level duplicate violations once per map/species pair, rather
    # than repeatedly after every encounter slot in an entry.
    if MAX_DUP_PER_MAP > 0:
        for map_identity, counts in map_usage_cache.items():
            for species, count in counts.items():
                if count > MAX_DUP_PER_MAP:
                    stats["map_dup_violations"] += 1
                    stats["map_dup_details"].append({
                        "map": map_identity, "species": species, "count": count
                    })

    log(f"FRLG skipped entries: {stats['frlg_skipped']}")
    if stats["frlg_skipped_maps"]:
        log("Skipped FRLG maps: " + ", ".join(stats["frlg_skipped_maps"][:20]))

    final_slot_count = validate_encounter_document(data, catalog, valid_species)
    if final_slot_count != original_slot_count:
        raise RuntimeError("遭遇槽位数量发生变化，拒绝写入")

    water_violations = audit_water_slots(data, catalog, exclude_frlg=EXCLUDE_FRLG)
    if water_violations:
        for ctx, sp in water_violations[:30]:
            log(f"WATER LEAK: {ctx}: {sp}")
        if ABORT_ON_WATER_LEAK:
            raise RuntimeError(
                f"检测到 {len(water_violations)} 处水系/钓鱼槽位非水系残留，已中止写入"
            )

    catalog_over, bst_hits, bst_counts = audit_high_bst(
        data,
        catalog,
        candidates,
        threshold=args.bst_threshold,
        exclude_frlg=EXCLUDE_FRLG,
    )
    print_high_bst_report(
        catalog_over,
        bst_hits,
        bst_counts,
        threshold=args.bst_threshold,
        show_limit=min(args.report_limit, 40),
        export_path=args.export_high_bst,
    )
    if bst_hits and args.abort_on_high_bst:
        raise RuntimeError(
            f"检测到 {len(bst_hits)} 处 BST > {args.bst_threshold} 槽位，已中止写入"
        )

    unique_species_assigned = len(stats["species"])
    repeated_species_count = sum(1 for n in stats["species"].values() if n > 1)
    repeated_slot_excess = sum(max(0, n - 1) for n in stats["species"].values())
    log(
        f"Global unique coverage: {unique_species_assigned}/{len(candidates)}; "
        f"species appearing more than once={repeated_species_count}; "
        f"repeat placements beyond first={repeated_slot_excess}"
    )
    top30 = stats["species"].most_common(30)
    if top30:
        print("\n========== TOP 30 SPECIES ==========")
        for sp, cnt in top30:
            print(f"{sp}: {cnt}")
        print("========================================")

    print_unassigned_report(
        catalog,
        candidates,
        stats,
        data,
        show_limit=args.report_limit,
        export_path=args.export_unassigned,
    )

    if stats["env_counts"]:
        log("Env counts: " + ", ".join(f"{k}={v}" for k, v in stats["env_counts"].most_common()))
    if stats["region_counts"]:
        log("Region contexts: " + ", ".join(f"{k}={v}" for k, v in stats["region_counts"].most_common()))
    if stats["map_dup_details"]:
        log("Map duplicate violations: " + json.dumps(stats["map_dup_details"][:30], ensure_ascii=False))

    time_weather = audit_time_weather_support(data)
    log(f"Day/night schema fields detected: {time_weather['time_fields']}; weather fields detected: {time_weather['weather_fields']}")
    if not time_weather["time_fields"]:
        log("INFO: JSON has no recognized time-of-day encounter fields; no unsupported fields were injected.")
    if not time_weather["weather_fields"]:
        log("INFO: JSON has no recognized weather encounter fields; runtime weather integration is still required.")
    if stats["fallback_tiers"]:
        log("Fallback tiers: " + ", ".join(f"{k}={v}" for k, v in stats["fallback_tiers"].most_common()))

    if args.write:
        args.dry_run = False
    if not args.dry_run:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = WILD_FILE.with_suffix(f".bak.{seed}.{stamp}")
        shutil.copy2(WILD_FILE, backup_path)
        atomic_write_json(WILD_FILE, data)
        # Re-open and validate the serialized file after replacement.
        with WILD_FILE.open("r", encoding="utf-8") as check_file:
            check_data = json.load(check_file)
        validate_encounter_document(check_data, catalog, valid_species)
        log(f"Backup saved to {backup_path.name}, changed={stats['changed']}")
    else:
        log(f"Dry-run finished, changed={stats['changed']}")


if __name__ == "__main__":
    main()