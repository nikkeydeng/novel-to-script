"""
quality.py — 质量评分、改编评估、人工确认文件、输出校验
"""

import re

from .constants import (
    DEFAULT_CONFIG, DIALOGUE_SPLIT_PATTERN,
)
from .io_utils import load_json
from .prompts import generate_scene_prompt


BAD_CHARACTER_NAME_PATTERNS = [
    r'(?:推眼镜|打断|看向|沉默|点头|摇头|问道|说道|如果|不是|自动脚本|拦住|不耐烦|不耐|有人|翻开|宗弟)',
    r'^(?:产品|法务|公关|运维|负责人|经理)$',
]
BAD_LOCATION_PATTERNS = [
    r'[^\u4e00-\u9fff]',
    r'^(?:产品|法务|公关|运维|负责人|经理)$',
    r'(?:。|，|：|；|林轩|顾行舟|阿宁|陈屿|林乔|韩悦|许曼)',
]


def is_suspicious_character_name(name):
    if not name or len(name) < 2 or len(name) > 4:
        return True
    return any(re.search(pattern, name) for pattern in BAD_CHARACTER_NAME_PATTERNS)


def is_suspicious_location_name(name):
    if not name or len(name) < 2 or len(name) > 12:
        return True
    return any(re.search(pattern, name) for pattern in BAD_LOCATION_PATTERNS)


def get_quality_thresholds(validation_level):
    """按验证等级返回质量门禁阈值"""
    if validation_level == "strict":
        return {
            "pass_score": 0.78,
            "fail_score": 0.58,
            "min_character_confidence": 0.55,
            "min_location_confidence": 0.5,
            "min_scene_character_coverage": 0.75,
            "min_known_location_coverage": 0.7,
            "max_continuity_warnings": 0,
            "max_long_dialogue_ratio": 0.2,
            "max_abstract_action_ratio": 0.25,
        }
    return {
        "pass_score": 0.68,
        "fail_score": 0.45,
        "min_character_confidence": 0.4,
        "min_location_confidence": 0.35,
        "min_scene_character_coverage": 0.55,
        "min_known_location_coverage": 0.5,
        "max_continuity_warnings": 3,
        "max_long_dialogue_ratio": 0.35,
        "max_abstract_action_ratio": 0.4,
    }


def build_quality_report(result):
    """生成输出质量评分报告"""
    config = result.get("config", DEFAULT_CONFIG)
    validation_level = config.get("validation_level", "normal")
    thresholds = get_quality_thresholds(validation_level)
    episodes = result.get("episodes", [])
    scenes = [s for ep in episodes for s in ep.get("scenes", [])]
    total_scenes = len(scenes)
    characters = result.get("characters", [])
    locations = result.get("locations", [])
    prompts = result.get("prompts", [])
    prompt_expected = config.get("ai_prompts") in ("prompt_full", "prompt_attachment")
    if prompt_expected and not prompts:
        for ep in episodes:
            prompts.extend(generate_scene_prompt(s, result.get("config", DEFAULT_CONFIG)) for s in ep.get("scenes", []))

    unknown_scene_count = sum(1 for s in scenes if s.get("location") == "未知地点")
    no_character_scene_count = sum(1 for s in scenes if not s.get("characters"))
    avg_character_conf = (sum(c.get("confidence", 0) for c in characters) / len(characters)) if characters else 0
    avg_location_conf = (sum(l.get("confidence", 0) for l in locations) / len(locations)) if locations else 0
    suspicious_characters = [c.get("name", "") for c in characters if is_suspicious_character_name(c.get("name", ""))]
    suspicious_locations = [l.get("name", "") for l in locations if is_suspicious_location_name(l.get("name", ""))]
    fallback_speaker_count = 0
    layered_prompt_count = sum(1 for p in prompts if p.get("prompt_layers"))
    costume_prompt_count = sum(1 for p in prompts if p.get("costume_prompt"))
    continuity_warnings = sum(len(item.get("warnings", [])) for item in result.get("continuity", []))
    long_dialogue_count = 0
    abstract_action_count = 0
    for scene in scenes:
        for para in scene.get("paragraphs", []):
            fallback_speaker_count += len(re.findall(r'(?:^|\n)\s*角色\s*(?:\n|$)', para))
            for dialogue in re.findall(DIALOGUE_SPLIT_PATTERN, para):
                if len(dialogue) > 80:
                    long_dialogue_count += 1
            if any(w in para for w in ["感觉", "认为", "意识到", "心中", "心想"]):
                abstract_action_count += 1
    fallback_speaker_count += count_rendered_fallback_speakers(result)

    def ratio(count):
        return round(count / total_scenes, 3) if total_scenes else 0

    long_dialogue_ratio = ratio(long_dialogue_count)
    abstract_action_ratio = ratio(abstract_action_count)
    prompt_layer_coverage = round(layered_prompt_count / len(prompts), 3) if prompts else (0 if prompt_expected else 1)
    costume_prompt_coverage = round(costume_prompt_count / len(prompts), 3) if prompts else (0 if prompt_expected else 1)

    scores = {
        "character_confidence": round(avg_character_conf, 3),
        "location_confidence": round(avg_location_conf, 3),
        "scene_character_coverage": round(1 - ratio(no_character_scene_count), 3),
        "known_location_coverage": round(1 - ratio(unknown_scene_count), 3),
        "prompt_layer_coverage": prompt_layer_coverage,
        "costume_prompt_coverage": costume_prompt_coverage,
    }
    overall = round(sum(scores.values()) / len(scores), 3) if scores else 0
    risks = []
    if scores["character_confidence"] < 0.5:
        risks.append("角色识别置信度偏低")
    if scores["location_confidence"] < 0.45:
        risks.append("地点识别置信度偏低")
    if unknown_scene_count:
        risks.append(f"存在{unknown_scene_count}个未知地点场景")
    if no_character_scene_count:
        risks.append(f"存在{no_character_scene_count}个无角色场景")
    if long_dialogue_count:
        risks.append(f"存在{long_dialogue_count}段长对白，可能需要拆分")
    if abstract_action_count:
        risks.append(f"存在{abstract_action_count}段心理/抽象描写，建议继续视觉化")
    if suspicious_characters:
        risks.append(f"疑似异常角色名：{'、'.join(suspicious_characters[:5])}")
    if suspicious_locations:
        risks.append(f"疑似异常地点名：{'、'.join(suspicious_locations[:5])}")
    if fallback_speaker_count:
        risks.append(f"存在{fallback_speaker_count}处兜底说话人“角色”")

    gate_failures = []
    review_items = []
    if not characters:
        gate_failures.append("未提取到角色")
    elif not any(c.get("type") == "major" for c in characters):
        review_items.append("未识别出主要角色，请人工确认角色表")
    if not locations:
        gate_failures.append("未提取到地点")
    if not scenes:
        gate_failures.append("未生成场景")
    if scores["character_confidence"] < thresholds["min_character_confidence"]:
        review_items.append("角色识别置信度低于当前验证等级阈值")
    if scores["location_confidence"] < thresholds["min_location_confidence"]:
        review_items.append("地点识别置信度低于当前验证等级阈值")
    if scores["scene_character_coverage"] < thresholds["min_scene_character_coverage"]:
        review_items.append("场景角色覆盖率低于当前验证等级阈值")
    if scores["known_location_coverage"] < thresholds["min_known_location_coverage"]:
        review_items.append("已知地点覆盖率低于当前验证等级阈值")
    if continuity_warnings > thresholds["max_continuity_warnings"]:
        review_items.append("连续性警告超过当前验证等级阈值")
    if long_dialogue_ratio > thresholds["max_long_dialogue_ratio"]:
        review_items.append("长对白比例超过当前验证等级阈值")
    if abstract_action_ratio > thresholds["max_abstract_action_ratio"]:
        review_items.append("心理/抽象描写比例超过当前验证等级阈值")
    if suspicious_characters:
        review_items.append("存在异常角色名：疑似动作/虚词粘连，请人工确认角色表")
    if suspicious_locations:
        review_items.append("存在异常地点名：疑似标点/人名/职能词粘连，请人工确认场景表")
    if fallback_speaker_count:
        review_items.append("剧本存在兜底说话人“角色”，建议修正对白归属")

    if gate_failures or overall < thresholds["fail_score"]:
        status = "fail"
    elif overall >= thresholds["pass_score"] and not review_items:
        status = "pass"
    else:
        status = "needs_review"

    return {
        "status": status,
        "validation_level": validation_level,
        "overall_score": overall,
        "thresholds": thresholds,
        "scores": scores,
        "counts": {
            "scenes": total_scenes,
            "characters": len(characters),
            "major_characters": sum(1 for c in characters if c.get("type") == "major"),
            "locations": len(locations),
            "unknown_location_scenes": unknown_scene_count,
            "no_character_scenes": no_character_scene_count,
            "continuity_warnings": continuity_warnings,
            "long_dialogues": long_dialogue_count,
            "abstract_action_paragraphs": abstract_action_count,
            "suspicious_characters": len(suspicious_characters),
            "suspicious_locations": len(suspicious_locations),
            "fallback_speakers": fallback_speaker_count,
            "long_dialogue_ratio": long_dialogue_ratio,
            "abstract_action_ratio": abstract_action_ratio,
        },
        "gate_failures": gate_failures,
        "review_items": review_items,
        "risks": risks,
        "recommendations": [
            "低置信度角色建议人工确认或加入角色白名单",
            "未知地点场景建议补充明确场景标题",
            "长对白建议拆成对白、动作和反应镜头",
            "抽象心理描写建议转成表情、动作、道具或环境反应",
            "异常角色名/地点名建议先修正后再进入角色圣经和场景美术",
        ],
    }


def count_rendered_fallback_speakers(result):
    """渲染剧本后扫描兜底说话人，避免最终文本错误漏过质量门禁"""
    episodes = result.get("episodes", [])
    if not episodes:
        return 0
    try:
        from .rendering import (
            format_standard_script, format_storyboard_script,
            format_play_script, format_comparison_script,
        )
        fmt = result.get("config", DEFAULT_CONFIG).get("output_format", "format_standard")
        formatter = {
            "format_standard": format_standard_script,
            "format_storyboard": format_storyboard_script,
            "format_play": format_play_script,
            "format_comparison": format_comparison_script,
        }.get(fmt, format_standard_script)
        text = "\n".join(formatter(ep, result.get("config", DEFAULT_CONFIG), result.get("characters", [])) for ep in episodes)
    except Exception:
        return 0
    return len(re.findall(r'(?:^|\n)\s*角色\s*(?:\n|$)', text))


def _review_action(confidence):
    if confidence >= 0.7:
        return "keep"
    if confidence >= 0.4:
        return "review"
    return "remove_or_merge"


def build_review_files(result):
    """生成人工确认文件：角色与地点按置信度给出保留/复核/合并建议"""
    config = result.get("config", DEFAULT_CONFIG)
    full_review = config.get("review_exports") == "review_all"
    characters = result.get("characters", [])
    locations = result.get("locations", [])

    char_items = []
    for char in characters:
        confidence = round(float(char.get("confidence", char.get("score", 0))), 3)
        action = _review_action(confidence)
        reason = "识别稳定，可直接进入角色圣经" if action == "keep" else (
            "证据不足，建议人工确认姓名、身份和戏份" if action == "review" else "置信度较低，建议删除或合并到已有角色"
        )
        char_items.append({
            "name": char.get("name"),
            "type": char.get("type", "unknown"),
            "mentions": char.get("mentions", 0),
            "confidence": confidence,
            "score": round(float(char.get("score", confidence)), 3),
            "evidence": char.get("evidence", [])[:5],
            "suggested_action": action,
            "reason": reason,
            "editable_fields": {
                "canonical_name": char.get("name"),
                "type": char.get("type", "unknown"),
                "keep": action != "remove_or_merge",
                "merge_to": "",
                "notes": "",
            },
        })
        if full_review:
            char_items[-1]["raw_item"] = char

    loc_items = []
    for loc in locations:
        confidence = round(float(loc.get("confidence", loc.get("score", 0))), 3)
        action = _review_action(confidence)
        reason = "地点识别稳定，可进入场景美术表" if action == "keep" else (
            "地点边界或名称需要人工确认" if action == "review" else "置信度较低，建议删除或合并到主场景"
        )
        loc_items.append({
            "name": loc.get("name"),
            "type": loc.get("type", "location"),
            "indoor": loc.get("indoor", False),
            "confidence": confidence,
            "score": round(float(loc.get("score", confidence)), 3),
            "evidence": loc.get("evidence", [])[:5],
            "suggested_action": action,
            "reason": reason,
            "editable_fields": {
                "canonical_location": loc.get("name"),
                "type": loc.get("type", "location"),
                "indoor": loc.get("indoor", False),
                "keep": action != "remove_or_merge",
                "merge_to": "",
                "notes": "",
            },
        })
        if full_review:
            loc_items[-1]["raw_item"] = loc

    return {
        "characters": {
            "type": "characters_review",
            "mode": "review_all" if full_review else "review_confidence",
            "total": len(char_items),
            "items": char_items,
            "instructions": [
                "确认 canonical_name/type/keep 后，可作为下一轮角色白名单或角色圣经输入。",
                "remove_or_merge 项建议人工删除、合并或补充证据后再使用。",
            ],
        },
        "locations": {
            "type": "locations_review",
            "mode": "review_all" if full_review else "review_confidence",
            "total": len(loc_items),
            "items": loc_items,
            "instructions": [
                "确认 canonical_location/type/indoor 后，可作为场景地图与美术设定输入。",
                "同义地点建议在 merge_to 中填写主地点名，避免美术与分镜重复。",
            ],
        },
    }


def build_adaptation_report(result):
    """生成改编质量报告"""
    episodes = result.get("episodes", [])
    scenes = [s for ep in episodes for s in ep.get("scenes", [])]
    total_scenes = len(scenes)
    conflict_words = ["攻", "杀", "战", "冲", "怒", "危险", "不好", "质问", "威胁", "争执", "跌跌撞撞"]
    emotion_words = ["激动", "恐惧", "愤怒", "震惊", "犹豫", "冷汗", "凝重", "悲伤", "欢喜"]
    abstract_words = ["感觉", "认为", "意识到", "心中", "心想", "知道", "明白"]

    scene_merge_suggestions = []
    redundant_narration = []
    long_dialogue_suggestions = []
    emotional_high_points = []
    conflict_progression = []
    visualizable_count = 0

    for idx, scene in enumerate(scenes):
        text = " ".join(scene.get("paragraphs", []))
        if any(w in text for w in ["走", "站", "握", "看", "跪", "跑", "打量", "穿过", "传来"]):
            visualizable_count += 1
        if any(w in text for w in emotion_words + conflict_words):
            emotional_high_points.append({
                "scene_id": scene.get("id"),
                "location": scene.get("location"),
                "suggested_use": "可作为情绪峰值、动作转折或集尾悬念候选",
                "evidence": text[:120],
            })
        for para in scene.get("paragraphs", []):
            if any(w in para for w in abstract_words):
                redundant_narration.append({
                    "scene_id": scene.get("id"),
                    "issue": "心理/抽象叙述偏多",
                    "suggestion": "改成表情、动作、道具反应或环境声画",
                    "text": para[:120],
                })
            for dialogue in re.findall(DIALOGUE_SPLIT_PATTERN, para):
                if len(dialogue) > 70:
                    long_dialogue_suggestions.append({
                        "scene_id": scene.get("id"),
                        "dialogue_length": len(dialogue),
                        "suggestion": "拆成短对白、停顿、反应镜头和动作节拍",
                        "text": dialogue[:120],
                    })

        if idx > 0:
            prev = scenes[idx - 1]
            if scene.get("location") == prev.get("location") and scene.get("time") == prev.get("time"):
                scene_merge_suggestions.append({
                    "from_scene": prev.get("id"),
                    "to_scene": scene.get("id"),
                    "location": scene.get("location"),
                    "suggestion": "相同时间地点的低跨度场景可考虑合并，减少转场成本",
                })

    for ep in episodes:
        ep_scenes = ep.get("scenes", [])
        conflict_count = 0
        climax_scene = None
        for scene in ep_scenes:
            text = " ".join(scene.get("paragraphs", []))
            score = sum(1 for w in conflict_words + emotion_words if w in text)
            conflict_count += score
            if score and (not climax_scene or score > climax_scene["score"]):
                climax_scene = {"scene_id": scene.get("id"), "score": score, "location": scene.get("location")}
        last_text = " ".join(ep_scenes[-1].get("paragraphs", [])) if ep_scenes else ""
        has_hook = any(w in last_text for w in conflict_words + ["突然", "就在这时", "开始", "出现"])
        conflict_progression.append({
            "episode": ep.get("episode"),
            "scene_count": len(ep_scenes),
            "conflict_count": conflict_count,
            "climax_candidate": climax_scene,
            "ending_hook": "strong" if has_hook else "weak",
            "ending_suggestion": "集尾已有冲突/悬念钩子" if has_hook else "建议在集尾增加反转、危机、任务或情感悬念",
        })

    visualizable_ratio = round(visualizable_count / total_scenes, 3) if total_scenes else 0
    long_dialogue_ratio = round(len(long_dialogue_suggestions) / total_scenes, 3) if total_scenes else 0
    abstract_ratio = round(len(redundant_narration) / total_scenes, 3) if total_scenes else 0
    hook_ratio = round(
        sum(1 for item in conflict_progression if item["ending_hook"] == "strong") / len(conflict_progression), 3
    ) if conflict_progression else 0
    adaptation_score = round((visualizable_ratio * 0.4) + ((1 - min(long_dialogue_ratio, 1)) * 0.2) +
                             ((1 - min(abstract_ratio, 1)) * 0.2) + (hook_ratio * 0.2), 3)

    recommendations = []
    if visualizable_ratio < 0.7:
        recommendations.append("增加人物动作、空间调度和可拍道具反应，提升画面可视化比例")
    if long_dialogue_suggestions:
        recommendations.append("长对白优先拆为短句、停顿、动作和反应镜头")
    if redundant_narration:
        recommendations.append("心理描写改为表情、肢体、镜头、环境和声音信息")
    if any(item["ending_hook"] == "weak" for item in conflict_progression):
        recommendations.append("弱集尾增加反转、威胁、任务目标或情感误会作为追看钩子")
    if scene_merge_suggestions:
        recommendations.append("相同时间地点的相邻场景可合并，减少转场并压缩节奏")

    report = {
        "adaptation_score": adaptation_score,
        "metrics": {
            "scenes": total_scenes,
            "visualizable_ratio": visualizable_ratio,
            "long_dialogue_ratio": long_dialogue_ratio,
            "abstract_narration_ratio": abstract_ratio,
            "strong_hook_ratio": hook_ratio,
        },
        "scene_merge_suggestions": scene_merge_suggestions[:30],
        "redundant_narration": redundant_narration[:30],
        "long_dialogue_suggestions": long_dialogue_suggestions[:30],
        "emotional_high_points": emotional_high_points[:20],
        "conflict_progression": conflict_progression,
        "recommendations": recommendations,
    }
    if result.get("config", {}).get("adaptation_report") == "adaptation_brief":
        return {
            "adaptation_score": adaptation_score,
            "metrics": report["metrics"],
            "conflict_progression": conflict_progression,
            "recommendations": recommendations[:5],
        }
    return report


def load_output_for_validation(output_dir):
    """从输出目录重建 validate_output 需要的最小 result 结构"""
    import os
    from .io_utils import read_text

    result = {
        "config": DEFAULT_CONFIG.copy(),
        "characters": [],
        "episodes": [],
        "locations": [],
        "prompts": [],
        "continuity": [],
        "summary": {},
        "quality_report": {},
        "adaptation_report": {},
        "review_files": {},
        "character_bible": [],
        "costume_continuity": [],
        "art_direction": [],
        "prop_registry": [],
    }

    summary_path = os.path.join(output_dir, "conversion_summary.json")
    if os.path.exists(summary_path):
        try:
            summary = load_json(summary_path)
            result["summary"] = summary
            if isinstance(summary.get("config"), dict):
                result["config"].update(summary["config"])
        except Exception as exc:
            result.setdefault("load_errors", []).append(f"conversion_summary.json: {exc}")

    quality_path = os.path.join(output_dir, "quality_report.json")
    if os.path.exists(quality_path):
        try:
            result["quality_report"] = load_json(quality_path)
        except Exception as exc:
            result.setdefault("load_errors", []).append(f"quality_report.json: {exc}")

    adaptation_path = os.path.join(output_dir, "adaptation_report.json")
    if os.path.exists(adaptation_path):
        try:
            result["adaptation_report"] = load_json(adaptation_path)
        except Exception as exc:
            result.setdefault("load_errors", []).append(f"adaptation_report.json: {exc}")

    review_dir = os.path.join(output_dir, "review")
    review_files = [
        ("characters_review.json", "characters"),
        ("locations_review.json", "locations"),
    ]
    for filename, result_key in review_files:
        path = os.path.join(review_dir, filename)
        if os.path.exists(path):
            try:
                result.setdefault("review_files", {})[result_key] = load_json(path)
            except Exception as exc:
                result.setdefault("load_errors", []).append(f"review/{filename}: {exc}")

    chars_path = os.path.join(output_dir, "characters.json")
    if os.path.exists(chars_path):
        try:
            chars_data = load_json(chars_path)
            result["characters"] = chars_data.get("characters", [])
        except Exception as exc:
            result.setdefault("load_errors", []).append(f"characters.json: {exc}")

    locs_path = os.path.join(output_dir, "locations.json")
    if os.path.exists(locs_path):
        try:
            locs_data = load_json(locs_path)
            result["locations"] = locs_data.get("locations", [])
        except Exception as exc:
            result.setdefault("load_errors", []).append(f"locations.json: {exc}")

    continuity_path = os.path.join(output_dir, "continuity.json")
    if os.path.exists(continuity_path):
        try:
            continuity_data = load_json(continuity_path)
            result["continuity"] = continuity_data.get("continuity", [])
        except Exception as exc:
            result.setdefault("load_errors", []).append(f"continuity.json: {exc}")

    extra_files = [
        ("character_bible.json", "characters", "character_bible"),
        ("costume_continuity.json", "costume_continuity", "costume_continuity"),
        ("art_direction.json", "art_direction", "art_direction"),
        ("prop_registry.json", "props", "prop_registry"),
    ]
    for filename, root_key, result_key in extra_files:
        path = os.path.join(output_dir, filename)
        if os.path.exists(path):
            try:
                data = load_json(path)
                result[result_key] = data.get(root_key, [])
            except Exception as exc:
                result.setdefault("load_errors", []).append(f"{filename}: {exc}")

    prompt_dir = os.path.join(output_dir, "prompts")
    if os.path.isdir(prompt_dir):
        for filename in sorted(os.listdir(prompt_dir)):
            if not filename.endswith(".json"):
                continue
            try:
                data = load_json(os.path.join(prompt_dir, filename))
                if isinstance(data, list):
                    result["prompts"].extend(data)
            except Exception as exc:
                result.setdefault("load_errors", []).append(f"{filename}: {exc}")

    script_dir = os.path.join(output_dir, "script")
    from .pipeline import glob_scripts
    for filename in glob_scripts(output_dir):
        if not re.match(r'episode_\d+\.(?:txt|md)$', filename):
            continue
        ep_match = re.search(r'episode_(\d+)', filename)
        ep_num = int(ep_match.group(1)) if ep_match else len(result["episodes"]) + 1
        path = os.path.join(script_dir, filename)
        try:
            content = read_text(path)
        except Exception as exc:
            result.setdefault("load_errors", []).append(f"{filename}: {exc}")
            content = ""
        scene_count = len(re.findall(r'(?:^|\n)(?:场景\d+|【[^】]+】)', content))
        scenes = [{"id": f"loaded_{ep_num:02d}_{i + 1:03d}", "paragraphs": ["loaded"]}
                  for i in range(max(scene_count, 1 if content.strip() else 0))]
        result["episodes"].append({"episode": ep_num, "scenes": scenes})

    return result


def validate_output(result):
    """验证输出质量"""
    issues = []
    config = result["config"]

    chars = result.get("characters", [])
    if not chars:
        issues.append({"severity": "error", "message": "未提取到任何角色"})
    else:
        major_chars = [c for c in chars if c.get("type") == "major"]
        if not major_chars:
            issues.append({"severity": "warning", "message": "未识别出主要角色，请检查角色表"})

    episodes = result.get("episodes", [])
    if not episodes:
        issues.append({"severity": "error", "message": "未生成任何剧本"})
    else:
        total_scenes = sum(len(ep.get("scenes", [])) for ep in episodes)
        if total_scenes == 0:
            issues.append({"severity": "error", "message": "剧本中没有任何场景"})
        if len(episodes) != config.get("target_episodes", 8):
            issues.append({"severity": "info",
                           "message": f"实际集数({len(episodes)})与目标集数({config.get('target_episodes', 8)})不一致"})

        for ep in episodes:
            scenes = ep.get("scenes", [])
            if scenes:
                empty_paras = [s for s in scenes if not s.get("paragraphs")]
                if empty_paras:
                    issues.append({"severity": "warning",
                                   "message": f"第{ep['episode']}集有{len(empty_paras)}个空场景"})

    locations = result.get("locations", [])
    unknown_locs = [l for l in locations if l.get("name") == "未知地点"]
    if unknown_locs:
        issues.append({"severity": "warning", "message": f"有{len(unknown_locs)}个未知地点"})
    suspicious_chars = [c.get("name", "") for c in chars if is_suspicious_character_name(c.get("name", ""))]
    if suspicious_chars:
        issues.append({"severity": "warning", "message": f"疑似异常角色名: {'、'.join(suspicious_chars[:5])}"})
    suspicious_locs = [l.get("name", "") for l in locations if is_suspicious_location_name(l.get("name", ""))]
    if suspicious_locs:
        issues.append({"severity": "warning", "message": f"疑似异常地点名: {'、'.join(suspicious_locs[:5])}"})

    prompts = result.get("prompts")
    if prompts:
        layered = [p for p in prompts if isinstance(p, dict) and p.get("prompt_layers")]
        if config.get("ai_prompts") in ("prompt_full", "prompt_attachment") and not layered:
            issues.append({"severity": "warning", "message": "AI Prompt 附件缺少 prompt_layers 分层字段"})
        missing_music = [p for p in layered if "music_cue" not in p]
        if missing_music and config.get("music_cues") != "music_none":
            issues.append({"severity": "warning", "message": f"有{len(missing_music)}条 Prompt 缺少 music_cue"})
        missing_costume = [p for p in layered if not p.get("costume_prompt")]
        if missing_costume:
            issues.append({"severity": "warning", "message": f"有{len(missing_costume)}条 Prompt 缺少 costume_prompt"})
    elif "prompts" in result and config.get("ai_prompts") in ("prompt_full", "prompt_attachment"):
        issues.append({"severity": "warning", "message": "配置要求生成 AI Prompt，但未读取到 Prompt 附件"})

    if "continuity" in result and config.get("continuity_check") != "continuity_none":
        continuity = result.get("continuity", [])
        if result.get("episodes") and not continuity:
            issues.append({"severity": "warning", "message": "配置要求连续性检查，但未读取到 continuity.json"})

    if "character_bible" in result and result.get("characters") and not result.get("character_bible"):
        issues.append({"severity": "warning", "message": "缺少 character_bible.json，角色外观与服饰一致性不可回溯"})
    if "art_direction" in result and result.get("locations") and not result.get("art_direction"):
        issues.append({"severity": "warning", "message": "缺少 art_direction.json，场景美术设定不可回溯"})
    if "quality_report" in result and not result.get("quality_report"):
        issues.append({"severity": "warning", "message": "缺少 quality_report.json，无法评估输出质量"})
    elif result.get("quality_report"):
        quality_status = result["quality_report"].get("status")
        if quality_status == "fail":
            issues.append({"severity": "error", "message": "quality_report.json 判定为 fail，输出未达到当前验证等级"})
        elif quality_status == "needs_review":
            issues.append({"severity": "warning", "message": "quality_report.json 判定为 needs_review，建议人工复核后使用"})
    if config.get("adaptation_report") != "adaptation_none" and "adaptation_report" in result and not result.get("adaptation_report"):
        issues.append({"severity": "warning", "message": "缺少 adaptation_report.json，无法评估改编可拍性与节奏"})
    if config.get("review_exports") != "review_none" and "review_files" in result:
        review_files = result.get("review_files", {})
        if result.get("characters") and not review_files.get("characters"):
            issues.append({"severity": "warning", "message": "缺少 review/characters_review.json，角色无法进入人工确认流程"})
        if result.get("locations") and not review_files.get("locations"):
            issues.append({"severity": "warning", "message": "缺少 review/locations_review.json，地点无法进入人工确认流程"})

    for err in result.get("load_errors", []):
        issues.append({"severity": "warning", "message": f"读取输出文件失败：{err}"})

    return issues
