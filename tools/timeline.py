"""
timeline.py — 时间线、连续性报告、角色圣经、服化道、美术、道具、
              动作/镜头连续性、妆容状态、世界观术语
"""

import re
from collections import defaultdict

from .constants import (
    COLOR_KEYWORDS, CHARACTER_BLACKLIST, DIALOGUE_SPLIT_PATTERN,
    DEFAULT_CONFIG, classify_int_ext,
    detect_lighting, detect_camera, get_cultural_profile,
    extract_scene_props, detect_sound_effects,
)
from .nlp_utils import ChineseNLP
from .detection import (
    detect_performance_beats, detect_costume_elements,
    infer_character_visual_profile, infer_dialogue_voice,
    should_emit_performance_actions,
)


# ─── 时间线 ──────────────────────────────────────────────────────────────────

def extract_timeline(scenes, text):
    """从场景和原文中提取时间线"""
    timeline = []

    absolute_time_patterns = [
        (r'(武德|贞观|开元|天宝|建安|永和|洪武|永乐|康熙|乾隆|雍正)([元一二三四五六七八九十百千\d]+)年', "historical"),
        (r'(公元|公元前|公历)([\d]+)年', "absolute"),
        (r'(第[\d一二三四五六七八九十]+天|第[\d一二三四五六七八九十]+日|第[\d一二三四五六七八九十]+月)', "relative"),
        (r'([\d一二三四五六七八九十]+)年前', "past"),
        (r'([\d一二三四五六七八九十]+)年后', "future"),
    ]

    for scene in scenes:
        para_text = '\n'.join(scene["paragraphs"])
        time_label = f"{scene['time']}"

        abs_time = None
        for pattern, ttype in absolute_time_patterns:
            m = re.search(pattern, para_text)
            if m:
                abs_time = m.group(0)
                break

        events = []
        for para in scene["paragraphs"]:
            sentences = re.split(r'[。！？]', para)
            for sent in sentences:
                sent = sent.strip()
                if len(sent) > 5 and not re.match(r'^[「『]', sent):
                    events.append(sent[:50] + ("..." if len(sent) > 50 else ""))

        timeline.append({
            "scene_id": scene["id"],
            "location": scene["location"],
            "time_of_day": time_label,
            "absolute_time": abs_time,
            "characters": scene.get("characters", []),
            "events": events[:3],
        })

    return timeline


# ─── 连续性报告 ──────────────────────────────────────────────────────────────

def build_continuity_report(episodes, config=None):
    """生成基础连续性报告"""
    report = []
    last_seen = {}
    previous = None
    config = config or DEFAULT_CONFIG

    for ep in episodes:
        for scene in ep.get("scenes", []):
            text = ' '.join(scene.get("paragraphs", []))
            scene_id = scene.get("id", "")
            chars = scene.get("characters", []) or []
            props = extract_scene_props(text, config)
            entry = {
                "episode": ep.get("episode"),
                "scene_id": scene_id,
                "location": scene.get("location", "未知地点"),
                "time": scene.get("time", "日"),
                "characters": chars,
                "props": props,
                "continuity_notes": [],
                "warnings": [],
            }

            if previous:
                if scene.get("time") != previous.get("time"):
                    entry["continuity_notes"].append(f"时间由{previous.get('time')}转为{scene.get('time')}")
                if scene.get("location") != previous.get("location"):
                    entry["continuity_notes"].append(f"地点由{previous.get('location')}转为{scene.get('location')}")

            for char in chars:
                if char in last_seen:
                    last = last_seen[char]
                    if last["location"] != scene.get("location"):
                        entry["continuity_notes"].append(
                            f"{char}上一场在{last['location']}，本场在{scene.get('location')}，需交代移动或转场"
                        )
                    if last["props"] and props:
                        shared = sorted(set(last["props"]) & set(props))
                        if shared:
                            entry["continuity_notes"].append(f"{char}延续道具：{'、'.join(shared[:3])}")
                last_seen[char] = {
                    "scene_id": scene_id,
                    "location": scene.get("location"),
                    "time": scene.get("time"),
                    "props": props,
                }

            if scene.get("location") == "未知地点":
                entry["warnings"].append("地点未知，建议人工确认场景标题")
            if not chars:
                entry["warnings"].append("未识别到场景角色，生成视频前建议确认主体人物")

            report.append(entry)
            previous = scene

    return report


# ─── 角色圣经 ────────────────────────────────────────────────────────────────

def build_character_bible(characters, text, scenes, config=None):
    """生成角色圣经：外观、服饰、动作习惯、台词风格与连续性提示"""
    config = config or DEFAULT_CONFIG
    bible = []
    minimal = config.get("character_bible") == "bible_minimal"
    include_voice = config.get("dialogue_voice", "voice_character") != "voice_none"
    basic_voice = config.get("dialogue_voice") == "voice_basic"
    for char in characters:
        name = char.get("name", "")
        if not name:
            continue
        visual = infer_character_visual_profile(name, text, config)
        char_scenes = [s.get("id") for s in scenes if name in s.get("characters", []) or name in " ".join(s.get("paragraphs", []))]
        action_beats = detect_performance_beats(" ".join(
            p for s in scenes for p in s.get("paragraphs", []) if name in p
        ) or name, config)
        entry = {
            "name": name,
            "type": char.get("type", "unknown"),
            "gender": char.get("gender", "unknown"),
            "mentions": char.get("mentions", 0),
            "appearance": visual["appearance"],
            "base_costume": visual["base_costume"],
            "scene_ids": char_scenes[:20],
            "character_consistency_prompt": visual["consistency_prompt"],
        }
        if not minimal:
            if include_voice:
                voice = infer_dialogue_voice(name, text)
                entry["dialogue_voice"] = {"tone": voice["tone"]} if basic_voice else voice
            entry["signature_actions"] = action_beats[:3]
        bible.append(entry)
    return bible


# ─── 服饰连续性 ──────────────────────────────────────────────────────────────

def build_costume_continuity(episodes, character_bible, config=None):
    """逐场跟踪角色服饰、配饰、破损、妆容和状态"""
    config = config or DEFAULT_CONFIG
    if config.get("costume_tracking") == "costume_character":
        return [
            {
                "character": item.get("name"),
                "costume": item.get("base_costume", {}),
                "source": "character_bible",
            }
            for item in character_bible
        ]
    base_by_name = {c["name"]: c.get("base_costume", {}) for c in character_bible}
    continuity = []
    last_costume = {}
    for ep in episodes:
        for scene in ep.get("scenes", []):
            text = " ".join(scene.get("paragraphs", []))
            scene_costume = detect_costume_elements(text, config)
            for char in scene.get("characters", []):
                current = scene_costume
                if current["garments"] == [get_cultural_profile(config).get("costume")]:
                    current = base_by_name.get(char, current)
                notes = []
                if char in last_costume:
                    prev = last_costume[char]
                    if prev.get("damage_state") != current.get("damage_state"):
                        notes.append(f"服饰状态由{prev.get('damage_state')}变为{current.get('damage_state')}")
                    if prev.get("accessories") and current.get("accessories"):
                        shared = sorted(set(prev["accessories"]) & set(current["accessories"]))
                        if shared:
                            notes.append(f"延续配饰：{'、'.join(shared[:3])}")
                continuity.append({
                    "episode": ep.get("episode"),
                    "scene_id": scene.get("id"),
                    "character": char,
                    "costume": current,
                    "continuity_notes": notes,
                })
                last_costume[char] = current
    return continuity


# ─── 场景美术 ────────────────────────────────────────────────────────────────

def build_art_direction(scenes, locations, config=None):
    """生成场景美术设定：建筑、空间、色彩、陈设、灯光"""
    config = config or DEFAULT_CONFIG
    culture = get_cultural_profile(config)
    direction = []
    for loc in locations:
        name = loc.get("name", "未知地点")
        related = [s for s in scenes if s.get("location") == name]
        text = " ".join(p for s in related for p in s.get("paragraphs", []))
        direction.append({
            "location": name,
            "location_type": loc.get("type", classify_int_ext(name).replace(".", "")),
            "scope": "location" if config.get("art_direction") == "art_location" else "scene",
            "architecture": culture["visual"],
            "set_dressing": extract_scene_props(text, config) or culture.get("props", [])[:4],
            "color_palette": [c for c, kws in COLOR_KEYWORDS.items() if any(kw in text for kw in kws)] or ["随体裁风格设定"],
            "lighting": detect_lighting(text) if text else "自然光线，明暗适中",
            "art_direction_prompt": f"{name}保持{culture['label']}美术风格，空间布局、陈设和色彩在多镜头间一致",
        })
    return direction


# ─── 道具法器 ────────────────────────────────────────────────────────────────

def build_prop_registry(episodes, config=None):
    """生成道具/法器系统：首次出现、归属、状态和连续性"""
    config = config or DEFAULT_CONFIG
    registry = {}
    for ep in episodes:
        for scene in ep.get("scenes", []):
            text = " ".join(scene.get("paragraphs", []))
            owners = scene.get("characters", [])
            props = extract_scene_props(text, config)
            if config.get("prop_tracking") == "props_key":
                props = [p for p in props if any(k in p for k in ["剑", "刀", "令", "符", "丹", "炉", "玉", "灵石", "阵盘"])]
            for prop in props:
                if prop not in registry:
                    registry[prop] = {
                        "name": prop,
                        "first_seen": scene.get("id"),
                        "owner_candidates": owners[:3],
                        "appearances": [],
                        "state": "完整",
                    }
                if any(w in text for w in ["破", "裂", "断", "碎", "染血"]):
                    registry[prop]["state"] = "可能受损或染血"
                registry[prop]["appearances"].append({
                    "episode": ep.get("episode"),
                    "scene_id": scene.get("id"),
                    "location": scene.get("location"),
                })
    return list(registry.values())


# ─── 动作连续性 ──────────────────────────────────────────────────────────────

def build_action_continuity(episodes, config=None):
    """生成动作连续性：进入/离开、持物、战斗/受伤状态"""
    config = config or DEFAULT_CONFIG
    rows = []
    for ep in episodes:
        for scene in ep.get("scenes", []):
            text = " ".join(scene.get("paragraphs", []))
            if config.get("action_continuity") == "action_key" and not should_emit_performance_actions(text, {"performance_actions": "actions_minimal"}):
                continue
            movement = []
            for kw, label in [("来到", "进入"), ("走进", "进入"), ("跑进", "急入"), ("离开", "离开"), ("转身", "转身"), ("跪", "跪姿"), ("站起", "起身")]:
                if kw in text and label not in movement:
                    movement.append(label)
            rows.append({
                "episode": ep.get("episode"),
                "scene_id": scene.get("id"),
                "characters": scene.get("characters", []),
                "movement_state": movement or ["常规站位"],
                "held_props": extract_scene_props(text, config),
                "injury_or_fatigue": detect_costume_elements(text, config)["makeup_status"],
                "action_beats": detect_performance_beats(text, config),
            })
    return rows


# ─── 镜头连续性 ──────────────────────────────────────────────────────────────

def build_camera_continuity(episodes, config=None):
    """生成镜头连续性：景别、运动方向、转场和视线风险"""
    rows = []
    previous_shot = None
    for ep in episodes:
        for scene in ep.get("scenes", []):
            text = " ".join(scene.get("paragraphs", []))
            shot = detect_camera(text)
            transition = "切至" if previous_shot else "开场"
            if any(w in text for w in ["回忆", "想起", "恍惚"]):
                transition = "叠化/闪回"
            rows.append({
                "episode": ep.get("episode"),
                "scene_id": scene.get("id"),
                "camera": shot,
                "transition_from_previous": transition,
                "continuity_note": f"上一镜头：{previous_shot or '无'}；本镜头：{shot}",
            })
            previous_shot = shot
    return rows


# ─── 妆容状态 ────────────────────────────────────────────────────────────────

def build_makeup_status_report(episodes, config=None):
    """生成妆容、伤痕、血迹、疲惫等角色状态报告"""
    config = config or DEFAULT_CONFIG
    rows = []
    for ep in episodes:
        for scene in ep.get("scenes", []):
            text = " ".join(scene.get("paragraphs", []))
            status = detect_costume_elements(text, config)["makeup_status"]
            if config.get("makeup_status") == "makeup_key" and not any(s in status for s in ["血迹", "伤痕", "冷汗", "泪痕", "疲惫状态"]):
                continue
            if status != ["常态"]:
                rows.append({
                    "episode": ep.get("episode"),
                    "scene_id": scene.get("id"),
                    "characters": scene.get("characters", []),
                    "status": status,
                    "makeup_status_prompt": "保持血迹、泪痕、疲惫和伤痕在相邻镜头中的位置与强度一致",
                })
    return rows


# ─── 世界观术语 ──────────────────────────────────────────────────────────────

def build_worldbuilding_glossary(text, config=None):
    """提取世界观术语：宗门、等级、法术、地名、称谓、制度"""
    config = config or DEFAULT_CONFIG
    categories = {
        "sects": r'([\u4e00-\u9fff]{2,6}(?:门|宗|派|教|宫|阁|府))',
        "titles": r'(掌门|长老|弟子|师父|师尊|公子|夫人|殿下|陛下|宗主)',
        "arts": r'([\u4e00-\u9fff]{1,6}(?:术|诀|法|阵|咒|剑法|心法))',
        "artifacts": r'([\u4e00-\u9fff]{1,6}(?:剑|符|丹|炉|令|玉佩|灵石|阵盘))',
        "places": r'([\u4e00-\u9fff]{2,6}(?:山|殿|谷|城|峰|洞|湖|河|楼|院))',
    }
    glossary = {}
    for category, pattern in categories.items():
        values = []
        for item in re.findall(pattern, text):
            term = item[0] if isinstance(item, tuple) else item
            if term not in values and term not in CHARACTER_BLACKLIST:
                values.append(term)
        limit = 8 if config.get("worldbuilding_glossary") == "world_minimal" else 30
        glossary[category] = values[:limit]
    return glossary
