"""
prompts.py — AI Prompt 生成
"""

from .constants import (
    COLOR_KEYWORDS, GENRE_STYLE_MAP, DIALOGUE_SPLIT_PATTERN,
    classify_int_ext, detect_lighting, detect_camera,
    get_cultural_profile, detect_sound_effects, extract_scene_props,
)
from .nlp_utils import ChineseNLP
from .detection import (
    detect_performance_beats, detect_music_cue, detect_costume_elements,
    should_emit_music_cue, should_emit_performance_actions,
)
from .timeline import build_worldbuilding_glossary


def generate_scene_prompt(scene, config):
    """从场景内容生成 AI 提示词"""
    combined_text = '\n'.join(scene["paragraphs"])
    emotions = ChineseNLP.detect_emotion_words(combined_text)
    location = scene.get("location", "未知地点")
    scene_time = scene.get("time", "日")
    location_type = classify_int_ext(location)
    culture = get_cultural_profile(config)

    palette = []
    for color, keywords in COLOR_KEYWORDS.items():
        if any(kw in combined_text for kw in keywords):
            palette.append(color)
    if not palette:
        palette = ["檀褐·暖墨（默认暖调暗光）"]

    lighting = detect_lighting(combined_text)
    camera = detect_camera(combined_text)

    atm_str = "、".join(emotions) if emotions else "待定"

    fmt = config.get("output_format", "format_standard")
    genre = config.get("genre", "")
    style = GENRE_STYLE_MAP.get(genre, "电影级光影")

    sound_effects = detect_sound_effects(combined_text)
    performance_beats = detect_performance_beats(combined_text, config) if should_emit_performance_actions(combined_text, config) else []
    music_cue = detect_music_cue(combined_text, config) if should_emit_music_cue(combined_text, config) else {
        "bgm_mood": "不生成",
        "instrumentation": [],
        "sound_design": sound_effects if sound_effects else [],
        "music_cue": "不生成音乐提示",
    }
    props = extract_scene_props(combined_text, config)
    costume = detect_costume_elements(combined_text, config)
    world_terms = build_worldbuilding_glossary(combined_text, config)
    negative_prompt = [
        "避免角色五官前后不一致",
        "避免多余手指和肢体错位",
        "避免字幕、水印和UI叠加",
    ] + culture.get("negative", [])

    full_prompt_layers = {
        "visual_prompt": f"{style}，{culture['visual']}，{location}，{scene_time}，{lighting}",
        "character_prompt": "；".join(f"{b['beat']}：{b['visible_action']}" for b in performance_beats) or "不生成额外人物动作节拍",
        "camera_prompt": camera,
        "lighting_prompt": lighting,
        "sound_prompt": f"{music_cue['bgm_mood']}；{music_cue['music_cue']}；音效：{'，'.join(music_cue['sound_design'])}",
        "costume_prompt": f"服饰：{'、'.join(costume['garments'])}；颜色：{'、'.join(costume['colors'])}；材质：{'、'.join(costume['materials'])}；状态：{'、'.join(costume['damage_state'])}",
        "character_consistency_prompt": "同一角色保持稳定脸型、发型、身形、服饰识别点和妆容状态",
        "art_direction_prompt": f"{location}保持{culture['label']}美术体系，建筑、陈设、色彩和光线连续",
        "prop_prompt": f"关键道具：{'、'.join(props) if props else '无明确道具'}；道具归属和状态需跨镜头一致",
        "dialogue_style_prompt": "对白保留角色身份、称谓关系、句长和语气差异",
        "action_continuity_prompt": "保持角色站位、持物、进入/离开方向、受伤部位和动作衔接",
        "camera_continuity_prompt": f"镜头连续：{camera}；保持视线方向、运动方向和转场逻辑",
        "makeup_status_prompt": f"妆容状态：{'、'.join(costume['makeup_status'])}",
        "negative_prompt": "，".join(negative_prompt),
    }
    prompt_layers = dict(full_prompt_layers)
    layer_mode = config.get("prompt_layers", "layers_full")
    if layer_mode == "layers_visual":
        prompt_layers = {k: v for k, v in prompt_layers.items()
                         if k in ("visual_prompt", "character_prompt", "camera_prompt", "lighting_prompt", "negative_prompt")}
    elif layer_mode == "layers_compact":
        prompt_layers = {
            "visual_prompt": prompt_layers["visual_prompt"],
            "camera_prompt": prompt_layers["camera_prompt"],
            "costume_prompt": prompt_layers["costume_prompt"],
            "negative_prompt": prompt_layers["negative_prompt"],
        }

    prompt = {
        "scene_id": scene["id"],
        "location": location,
        "location_type": location_type,
        "time": scene_time,
        "style": style,
        "cultural_style": {
            "id": culture["id"],
            "label": culture["label"],
            "visual": culture["visual"],
            "costume": culture["costume"],
        },
        "lighting": lighting,
        "color_palette": palette,
        "camera": camera,
        "atmosphere": emotions if emotions else ["待定"],
        "reference_mood": atm_str,
        "sound_effects": sound_effects if sound_effects else ["待定"],
        "music_cue": music_cue,
        "performance_beats": performance_beats,
        "props_costume": {
            "props": props,
            "costume_style": culture["costume"],
            "costume": costume,
        },
        "costume_prompt": full_prompt_layers.get("costume_prompt"),
        "character_consistency_prompt": full_prompt_layers.get("character_consistency_prompt"),
        "art_direction_prompt": full_prompt_layers.get("art_direction_prompt"),
        "prop_prompt": full_prompt_layers.get("prop_prompt"),
        "dialogue_style_prompt": full_prompt_layers.get("dialogue_style_prompt"),
        "action_continuity_prompt": full_prompt_layers.get("action_continuity_prompt"),
        "camera_continuity_prompt": full_prompt_layers.get("camera_continuity_prompt"),
        "makeup_status_prompt": full_prompt_layers.get("makeup_status_prompt"),
        "worldbuilding_terms": world_terms,
        "prompt_layers": prompt_layers,
        "negative_prompt": negative_prompt,
        "action_summary": combined_text[:100] + "..." if len(combined_text) > 100 else combined_text,
    }

    if fmt == "format_storyboard":
        prompt["format"] = "storyboard"
        prompt["shot_breakdown"] = "每句对白/动作一个镜头"

    return prompt
