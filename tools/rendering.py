"""
rendering.py — 四种剧本格式渲染（标准/分镜/对话/对照表）
"""

import re

from .constants import (
    GENRE_ATMOSPHERE, DIALOGUE_OPEN_CHARS, INNER_MONOLOGUE_PATTERNS,
    classify_int_ext, detect_lighting, detect_camera,
    get_cultural_profile, detect_sound_effects, suggest_camera_shot,
)
from .nlp_utils import ChineseNLP
from .detection import (
    detect_performance_beats, detect_music_cue,
    should_emit_music_cue, should_emit_performance_actions,
)
from .dialogue import convert_paragraph


def format_scene_header(scene, config):
    """格式化场景标题（支持 4 种 time_marking 配置）"""
    int_ext = classify_int_ext(scene["location"])
    time = scene["time"]
    scene_num = scene.get("scene_number")
    if not scene_num:
        digit_match = re.search(r'\d+', scene["id"])
        scene_num = digit_match.group() if digit_match else "?"
    time_marking = config.get("time_marking", "time_subtitle")
    has_time = time and time != "未知"

    base_header = f"场景{scene_num}  {int_ext} {scene['location']}"

    if time_marking == "time_subtitle":
        return f"{base_header} — {time}" if has_time else base_header
    elif time_marking == "time_title" and has_time:
        return f"〔字幕卡：{time}〕\n{base_header}"
    elif time_marking == "time_state_hint":
        return base_header
    elif time_marking == "time_combined" and has_time:
        return f"〔字幕卡：{time}〕\n{base_header} — {time}"
    else:
        return base_header


def format_atmosphere_block(scene, config):
    """生成氛围标注块"""
    lines = []
    atm_mode = config.get("atmosphere_handling", "atmos_note")
    combined_text = ' '.join(scene["paragraphs"])
    use_case = config.get("use_case", "use_ai_video")
    culture = get_cultural_profile(config)

    if use_case == "use_audio_drama":
        sounds = detect_sound_effects(combined_text)
        emotions = ChineseNLP.detect_emotion_words(combined_text)
        if sounds:
            lines.append(f"[音效：{'，'.join(sounds[:3])}]")
        if emotions:
            lines.append(f"[情绪基调：{'、'.join(emotions[:2])}]")
        if lines:
            lines.append("")
        return lines

    if atm_mode == "atmos_note":
        emotions = ChineseNLP.detect_emotion_words(combined_text)
        atm_str = "、".join(emotions) if emotions else "待定"
        lines.append(f"[氛围：{atm_str}]")
        lighting = detect_lighting(combined_text)
        lines.append(f"[光线：{lighting}]")
        sounds = detect_sound_effects(combined_text)
        if sounds:
            lines.append(f"[音效：{'，'.join(sounds[:3])}]")
        else:
            lines.append("[音效：待定（可根据场景需要添加）]")
        genre = config.get("genre", "")
        if genre in GENRE_ATMOSPHERE:
            lines.append(f"[体裁风格：{GENRE_ATMOSPHERE[genre]}]")
        lines.append(f"[文化风格：{culture['label']}｜{culture['visual']}]")
        if should_emit_music_cue(combined_text, config):
            music = detect_music_cue(combined_text, config)
            lines.append(f"[音乐：{music['bgm_mood']}｜{', '.join(music['instrumentation'])}｜{music['music_cue']}]")
        lines.append("")

    elif atm_mode == "atmos_condense":
        emotions = ChineseNLP.detect_emotion_words(combined_text)
        lighting = detect_lighting(combined_text)
        sounds = detect_sound_effects(combined_text)
        parts = []
        if emotions:
            parts.append("、".join(emotions))
        if lighting != "自然光线，明暗适中":
            parts.append(lighting)
        if sounds:
            parts.append(sounds[0])
        if should_emit_music_cue(combined_text, config):
            parts.append(detect_music_cue(combined_text, config)["bgm_mood"])
        atm_str = "｜".join(parts) if parts else "待定"
        lines.append(f"[氛围：{atm_str}]")
        lines.append("")

    elif atm_mode == "atmos_camera":
        lighting = detect_lighting(combined_text)
        shots = suggest_camera_shot(combined_text)
        lines.append(f"[光线：{lighting}]")
        lines.append(f"[建议镜头：{'，'.join(shots)}]")
        emotions = ChineseNLP.detect_emotion_words(combined_text)
        if emotions:
            lines.append(f"[情绪基调：{'、'.join(emotions[:2])}]")
        lines.append(f"[文化风格：{culture['label']}]")
        lines.append("")

    elif atm_mode == "atmos_selective":
        is_key_scene = any(re.search(p, combined_text) for p in [
            r'(高潮|关键时刻|致命|决一死战|生死)',
            r'(突然|骤然|猛地)',
            r'(震惊|崩溃|绝望|狂喜)',
        ])
        if is_key_scene:
            emotions = ChineseNLP.detect_emotion_words(combined_text)
            atm_str = "、".join(emotions) if emotions else "紧张"
            lines.append(f"[关键场景·氛围：{atm_str}]")
            lighting = detect_lighting(combined_text)
            lines.append(f"[光线：{lighting}]")
            lines.append("")

    return lines


def format_camera_notes(scene, config):
    """生成镜头标注"""
    cm = config.get("camera_notes", "camera_none")
    if cm == "camera_none":
        return ""
    combined_text = ' '.join(scene["paragraphs"])
    if cm == "camera_all":
        shots = suggest_camera_shot(combined_text)
        return f"[镜头：{'，'.join(shots)}]"
    if cm == "camera_flexible":
        shots = suggest_camera_shot(combined_text)
        return f"[建议镜头：{shots[0]}]"
    if cm == "camera_key":
        if any(re.search(p, combined_text) for p in [r'(高潮|关键时刻|致命一击|决一死战)', r'[「『][^」』]{2,10}[」』]', r'(突然|骤然|猛地)']):
            shots = suggest_camera_shot(combined_text)
            return f"[关键镜头：{shots[0]}]"
        return ""
    return ""


def get_pov_characters(scene):
    """提取场景中的视角角色"""
    combined_text = ' '.join(scene.get("paragraphs", []))
    chars = scene.get("characters", [])
    if not chars:
        name_pattern = re.compile(r'([\u4e00-\u9fa5]{2,4})(?:想|心想|暗想|暗道|思忖|寻思|琢磨)')
        matches = name_pattern.findall(combined_text)
        chars = list(dict.fromkeys(matches))
    return chars[:2] if chars else []


def update_speaker_context_from_text(text, known_characters, current_hint=None):
    """从叙述段落中提取最近出现的角色，给下一段无署名对白使用"""
    names = [c.get("name") for c in (known_characters or []) if c.get("name")]
    found = []
    for name in names:
        idx = text.rfind(name)
        if idx >= 0:
            found.append((idx, name))
    if found:
        return sorted(found)[-1][1]
    return current_hint


def format_standard_script(episode, config, known_characters=None):
    """格式化为标准影视剧本"""
    lines = []
    lines.append(f"第{episode['episode']}集")
    lines.append("")

    pov = config.get("narrative_pov", "pov_original")
    scene_desc = config.get("scene_description", "scene_visual")

    if episode.get("structure", {}).get("hook"):
        hook_id = episode['structure']['hook']
        hook_num = re.sub(r'\D', '', hook_id) if hook_id else "?"
        lines.append(f"[开场钩子：场景 {hook_num}]")
        lines.append("")

    scene_count = len(episode["scenes"])
    for idx, scene in enumerate(episode["scenes"]):
        scene_config = config.copy()
        scene_config["_speaker_hint"] = None
        scene_config["_last_speaker"] = None
        header = format_scene_header(scene, config)
        lines.append(header)
        lines.append("")

        if pov != "pov_original":
            pov_chars = get_pov_characters(scene)
            if pov == "pov_objective":
                lines.append("[视角：客观镜头]")
                lines.append("")
            elif pov == "pov_mixed" and pov_chars:
                lines.append(f"[视角：{pov_chars[0]}]")
                lines.append("")
            elif pov in ("pov_multiline", "pov_multi") and pov_chars:
                lines.append(f"[视角线：{'、'.join(pov_chars)}]")
                lines.append("")

        atm_lines = format_atmosphere_block(scene, config)
        lines.extend(atm_lines)

        camera_note = format_camera_notes(scene, config)
        if camera_note:
            lines.append(camera_note)
            lines.append("")

        if should_emit_performance_actions(' '.join(scene.get("paragraphs", [])), config):
            combined = ' '.join(scene.get("paragraphs", []))
            beats = detect_performance_beats(combined, config)
            if beats:
                beat_text = "；".join(f"{b['beat']}：{b['visible_action']}" for b in beats[:2])
                lines.append(f"[表演动作：{beat_text}]")
                lines.append("")

        if scene_desc == "scene_technical":
            combined = ' '.join(scene["paragraphs"])
            props = re.findall(r'([\u4e00-\u9fa5]{1,4}(?:剑|刀|杖|珠|丹|符|玉|令|书|信|杯|壶|琴|棋|画|镜|灯|扇))', combined)
            if props:
                lines.append(f"[道具提示：{'、'.join(set(props[:4]))}]")
                lines.append("")

        action_handling = config.get("action_handling", "action_detailed")

        for para in scene["paragraphs"]:
            if not any(c in para for c in DIALOGUE_OPEN_CHARS):
                scene_config["_speaker_hint"] = update_speaker_context_from_text(
                    para, known_characters, scene_config.get("_speaker_hint")
                )
            converted = convert_paragraph(para, scene_config, known_characters)
            if converted:
                lines.append(converted)
                lines.append("")

                has_dialogue = any(c in para for c in DIALOGUE_OPEN_CHARS)
                if not has_dialogue:
                    if action_handling == "action_rhythm":
                        if any(re.search(p, para) for p in [r'(突然|骤然|猛地|霍然|倏地)', r'(瞬间|刹那|电光石火)']):
                            lines.append("（节奏：快）")
                            lines.append("")
                        elif any(re.search(p, para) for p in [r'(缓缓|慢慢|渐渐|徐徐|悠悠)', r'(良久|许久|半晌)']):
                            lines.append("（节奏：慢）")
                            lines.append("")
                    elif action_handling == "action_atmosphere":
                        emotions = ChineseNLP.detect_emotion_words(para)
                        if emotions:
                            lines.append(f"（情绪氛围：{'、'.join(emotions[:2])}）")
                            lines.append("")
                    elif action_handling == "action_mixed":
                        is_combat = any(w in para for w in ['剑', '刀', '拳', '刺', '劈', '砍', '对决', '激战', '搏杀'])
                        is_transition = any(w in para for w in ['走', '穿过', '来到', '沿着', '跟着']) and not is_combat
                        if is_combat:
                            lines.append("（详细动作）")
                            lines.append("")
                        elif is_transition:
                            lines.append("（简略过渡）")
                            lines.append("")

        if idx < scene_count - 1:
            genre = config.get("genre", "")
            if genre == "xianxia":
                lines.append("（镜头转换：云海翻涌，场景切换）")
            elif genre == "horror":
                lines.append("（画面渐暗，场景跳转）")
            elif genre == "romance":
                lines.append("（柔光转场，场景切换）")
            else:
                lines.append("（切至：）")
            lines.append("")

    if episode.get("structure", {}).get("cliffhanger"):
        lines.append("")
        cliff_id = episode['structure']['cliffhanger']
        cliff_num = re.sub(r'\D', '', cliff_id) if cliff_id else "?"
        lines.append(f"[尾钩悬念：场景 {cliff_num}]")

    return '\n'.join(lines)


def format_storyboard_script(episode, config, known_characters=None):
    """格式化为分镜脚本"""
    lines = []
    lines.append(f"第{episode['episode']}集 — 分镜脚本")
    lines.append("")

    shot_number = 0
    for scene in episode["scenes"]:
        header = format_scene_header(scene, config)
        lines.append(header)
        lines.append("")

        for para in scene["paragraphs"]:
            shot_number += 1
            converted = convert_paragraph(para, config, known_characters)
            if converted:
                shot_lines = converted.split('\n')
                for sl in shot_lines:
                    if sl.strip():
                        lines.append(f"  [{shot_number:03d}] {sl.strip()}")
                lines.append("")

        lines.append("  ---")
        lines.append("")

    return '\n'.join(lines)


def format_play_script(episode, config, known_characters=None):
    """格式化为对话剧本"""
    lines = []
    lines.append(f"第{episode['episode']}集 — 对话剧本")
    lines.append("")

    for idx, scene in enumerate(episode["scenes"]):
        lines.append(f"【{scene['location']} — {scene['time']}】")
        lines.append("")

        for para in scene["paragraphs"]:
            converted = convert_paragraph(para, config, known_characters)
            if converted:
                lines.append(converted)
                lines.append("")

        if idx < len(episode["scenes"]) - 1:
            lines.append("（转场）")
            lines.append("")

    return '\n'.join(lines)


def format_comparison_script(episode, config, known_characters=None):
    """格式化为小说改编对照表"""
    lines = []
    lines.append(f"# 第{episode['episode']}集 — 小说改编对照表")
    lines.append("")
    lines.append("| 序号 | 原作原文 | 改编剧本 | 改编说明 |")
    lines.append("|------|---------|---------|---------|")

    para_num = 0
    for scene in episode["scenes"]:
        header = format_scene_header(scene, config)
        lines.append(f"| — | **{header}** | — | 场景切换 |")

        for para in scene["paragraphs"]:
            para_num += 1
            converted = convert_paragraph(para, config, known_characters)
            if converted:
                original = para[:80] + "…" if len(para) > 80 else para
                adapted = converted[:80] + "…" if len(converted) > 80 else converted
                has_dialogue = any(c in para for c in DIALOGUE_OPEN_CHARS)
                has_inner = any(re.search(p[0], para) for p in INNER_MONOLOGUE_PATTERNS)
                if has_dialogue:
                    note = "对白格式化"
                elif has_inner:
                    note = "心理→动作"
                else:
                    note = "描述适配"
                original = original.replace('|', '｜').replace('\n', ' ')
                adapted = adapted.replace('|', '｜').replace('\n', ' ')
                lines.append(f"| {para_num} | {original} | {adapted} | {note} |")

    lines.append("")
    return '\n'.join(lines)
