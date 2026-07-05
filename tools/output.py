"""
output.py — 输出文件写入 + 转换摘要
"""

import os
from datetime import datetime

from .constants import VERSION, DEFAULT_CONFIG
from .io_utils import save_json
from .nlp_utils import ChineseNLP
from .constants import detect_lighting, suggest_camera_shot
from .prompts import generate_scene_prompt
from .rendering import (
    format_standard_script, format_storyboard_script,
    format_play_script, format_comparison_script,
)


def build_conversion_summary(result):
    """生成转换摘要"""
    config = result.get("config", {})
    episodes = result.get("episodes", [])
    total_scenes = sum(len(ep.get("scenes", [])) for ep in episodes)
    return {
        "version": VERSION,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "config": config,
        "counts": {
            "episodes": len(episodes),
            "scenes": total_scenes,
            "characters": len(result.get("characters", [])),
            "locations": len(result.get("locations", [])),
            "timeline_events": len(result.get("timeline", [])),
            "continuity_items": len(result.get("continuity", [])),
            "character_bible_items": len(result.get("character_bible", [])),
            "costume_continuity_items": len(result.get("costume_continuity", [])),
            "art_direction_items": len(result.get("art_direction", [])),
            "prop_registry_items": len(result.get("prop_registry", [])),
            "action_continuity_items": len(result.get("action_continuity", [])),
            "camera_continuity_items": len(result.get("camera_continuity", [])),
            "makeup_status_items": len(result.get("makeup_status", [])),
            "worldbuilding_categories": len(result.get("worldbuilding_glossary", {})),
            "adaptation_suggestions": len(result.get("adaptation_report", {}).get("recommendations", [])),
            "character_review_items": len(result.get("review_files", {}).get("characters", {}).get("items", [])),
            "location_review_items": len(result.get("review_files", {}).get("locations", {}).get("items", [])),
        },
        "ai_directing": {
            "performance_actions": config.get("performance_actions"),
            "cultural_style": config.get("cultural_style"),
            "music_cues": config.get("music_cues"),
            "prompt_layers": config.get("prompt_layers"),
            "continuity_check": config.get("continuity_check"),
        },
    }


def write_output(result, output_dir):
    """写入所有输出文件（支持选择性辅助文件输出）"""
    os.makedirs(output_dir, exist_ok=True)
    script_dir = os.path.join(output_dir, "script")
    os.makedirs(script_dir, exist_ok=True)

    config = result["config"]
    fmt = config.get("output_format", "format_standard")
    known_chars = result.get("characters", [])

    formatters = {
        "format_standard": format_standard_script,
        "format_storyboard": format_storyboard_script,
        "format_play": format_play_script,
        "format_comparison": format_comparison_script,
    }
    formatter = formatters.get(fmt, format_standard_script)

    ext_map = {
        "format_standard": "txt",
        "format_storyboard": "md",
        "format_play": "txt",
        "format_comparison": "md",
    }
    ext = ext_map.get(fmt, "txt")

    ai_mode = config.get("ai_prompts", "prompt_full")
    prompt_dir = os.path.join(output_dir, "prompts")
    if ai_mode != "prompt_none":
        os.makedirs(prompt_dir, exist_ok=True)

    for ep in result["episodes"]:
        script_text = formatter(ep, config, known_chars)
        ep_path = os.path.join(script_dir, f"episode_{ep['episode']:02d}.{ext}")
        with open(ep_path, 'w', encoding='utf-8') as f:
            f.write(script_text)

        if ai_mode in ("prompt_full", "prompt_attachment"):
            prompts = [generate_scene_prompt(s, config) for s in ep["scenes"]]
            prompt_path = os.path.join(prompt_dir, f"episode_{ep['episode']:02d}_prompts.json")
            save_json(prompts, prompt_path)
        elif ai_mode == "prompt_tags":
            tag_prompts = []
            for s in ep["scenes"]:
                combined = ' '.join(s.get("paragraphs", []))
                emotions = ChineseNLP.detect_emotion_words(combined)
                lighting = detect_lighting(combined)
                shots = suggest_camera_shot(combined)
                tag_prompts.append({
                    "scene_id": s["id"],
                    "tags": {
                        "mood": emotions[:3] if emotions else [],
                        "lighting": lighting,
                        "camera": shots[0] if shots else "标准中景",
                    }
                })
            prompt_path = os.path.join(prompt_dir, f"episode_{ep['episode']:02d}_tags.json")
            save_json(tag_prompts, prompt_path)

    aux = config.get("auxiliary_files", ["aux_all"])
    aux_all = "aux_all" in aux
    aux_none = "aux_none" in aux

    if not aux_none:
        if aux_all or "aux_chars" in aux:
            chars_path = os.path.join(output_dir, "characters.json")
            save_json({
                "characters": result.get("characters", []),
                "total": len(result.get("characters", [])),
                "relationships": result.get("relationships", []),
            }, chars_path)

        if aux_all or "aux_locations" in aux:
            locs_path = os.path.join(output_dir, "locations.json")
            save_json({
                "locations": result.get("locations", []),
                "total": len(result.get("locations", [])),
            }, locs_path)

        if aux_all or "aux_timeline" in aux:
            timeline_path = os.path.join(output_dir, "timeline.json")
            save_json({
                "timeline": result.get("timeline", []),
                "total_events": len(result.get("timeline", [])),
            }, timeline_path)

        if aux_all or "aux_continuity" in aux:
            continuity_path = os.path.join(output_dir, "continuity.json")
            save_json({
                "continuity": result.get("continuity", []),
                "total_scenes": len(result.get("continuity", [])),
            }, continuity_path)

        extra_outputs = [
            ("aux_character_bible", "character_bible.json", "characters", result.get("character_bible", [])),
            ("aux_costume", "costume_continuity.json", "costume_continuity", result.get("costume_continuity", [])),
            ("aux_art_direction", "art_direction.json", "art_direction", result.get("art_direction", [])),
            ("aux_props", "prop_registry.json", "props", result.get("prop_registry", [])),
            ("aux_action", "action_continuity.json", "action_continuity", result.get("action_continuity", [])),
            ("aux_camera", "camera_continuity.json", "camera_continuity", result.get("camera_continuity", [])),
            ("aux_makeup", "makeup_status.json", "makeup_status", result.get("makeup_status", [])),
            ("aux_worldbuilding", "worldbuilding_glossary.json", "worldbuilding", result.get("worldbuilding_glossary", {})),
        ]
        for aux_key, filename, root_key, payload in extra_outputs:
            if aux_all or aux_key in aux:
                save_json({root_key: payload}, os.path.join(output_dir, filename))

    save_json(build_conversion_summary(result), os.path.join(output_dir, "conversion_summary.json"))

    # 使用预计算的质量/改编/确认报告，避免循环导入 quality 模块
    from .quality import build_quality_report
    quality_report = result.get("quality_report") or build_quality_report(result)
    save_json(quality_report, os.path.join(output_dir, "quality_report.json"))

    if config.get("adaptation_report", "adaptation_full") != "adaptation_none":
        from .quality import build_adaptation_report
        adaptation = result.get("adaptation_report") or build_adaptation_report(result)
        save_json(adaptation, os.path.join(output_dir, "adaptation_report.json"))

    if config.get("review_exports", "review_confidence") != "review_none":
        from .quality import build_review_files
        review_files = result.get("review_files") or build_review_files(result)
        review_dir = os.path.join(output_dir, "review")
        os.makedirs(review_dir, exist_ok=True)
        save_json(review_files["characters"], os.path.join(review_dir, "characters_review.json"))
        save_json(review_files["locations"], os.path.join(review_dir, "locations_review.json"))

    print(f"[OK] 输出已生成至: {output_dir}")
    print(f"  - {'剧本' if fmt != 'format_storyboard' else '分镜脚本'}: {len(result['episodes'])} 集")
    print(f"  - 角色: {len(result.get('characters', []))} 个")
    print(f"  - 关系: {len(result.get('relationships', []))} 条")
    print(f"  - 场景: {len(result.get('locations', []))} 个")
    print(f"  - 时间线: {len(result.get('timeline', []))} 条")
