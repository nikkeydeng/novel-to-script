"""
dialogue.py — 对白处理（说话人识别、口语化、段落转换入口）
"""

import re

from .constants import (
    DIALOGUE_SPLIT_PATTERN, DIALOGUE_OPEN_CHARS,
    INNER_MONOLOGUE_PATTERNS, detect_lighting,
)
from .nlp_utils import ChineseNLP
from .monologue import convert_inner_monologue


ACTION_CUE_VERBS = (
    "点头|摇头|抬头|低头|回头|转身|起身|站起|跪下|冷笑|苦笑|笑了笑|"
    "皱眉|叹气|沉默|看着|望着|盯着|握紧|松开|停下|上前|后退|"
    "推了推眼镜|打断他|打断她|看向|望向|沉默(?:[一二两三四五六七八九十\\d]+秒)?"
)
TITLE_PREFIX = r'(?:产品经理|项目经理|公关负责人|负责人|法务|运维|工程师|经理|主管|总监)?'


def process_dialogue_paragraph(para, config, known_characters=None):
    """处理含对白的段落，识别说话人，支持同一段落多对话说话人交替"""
    lines = []
    parts = re.split(DIALOGUE_SPLIT_PATTERN, para)

    if not known_characters:
        known_characters = []

    known_names = [c["name"] for c in known_characters if c.get("name")] if known_characters else []
    gender_by_name = {c.get("name"): c.get("gender") for c in known_characters if c.get("name")}
    language_style = config.get("language_style", "lang_mainland")
    dialogue_style = config.get("dialogue_style", "dialogue_moderate")
    if language_style == "lang_free":
        dialogue_style = "dialogue_none"
    elif language_style == "lang_hk_tw":
        dialogue_style = "dialogue_mixed"
    last_speaker = config.get("_last_speaker")
    speaker_hint = config.get("_speaker_hint")
    speaker_history = []

    for part_index, part in enumerate(parts):
        if part and part[0] in DIALOGUE_OPEN_CHARS:
            dialogue = part[1:-1]

            if dialogue_style == "dialogue_full":
                dialogue = oralize_full(dialogue)
            elif dialogue_style == "dialogue_moderate":
                dialogue = oralize_moderate(dialogue)
            elif dialogue_style == "dialogue_mixed":
                if len(dialogue) < 15:
                    dialogue = oralize_moderate(dialogue)
            elif dialogue_style == "dialogue_none":
                pass
            if language_style == "lang_bilingual":
                dialogue = f"{dialogue}\n\t\t[EN cue pending]"

            if part_index >= 1:
                text_before = parts[part_index - 1][-60:] if parts[part_index - 1] else ""
            else:
                text_before = ""

            speaker = infer_dialogue_speaker(text_before, known_names, gender_by_name)
            if not speaker and known_names:
                pre_text = ''.join(parts[:part_index])
                speaker = infer_dialogue_speaker(pre_text[-120:], known_names, gender_by_name)
            if not speaker and known_names:
                next_part = parts[part_index + 1] if part_index + 1 < len(parts) else ""
                speaker = infer_post_dialogue_speaker(next_part[:80], known_names, gender_by_name, last_speaker)
            if not speaker and speaker_hint in known_names:
                speaker = speaker_hint

            if not speaker and known_names and len(known_names) == 2 and last_speaker:
                other_names = [n for n in known_names if n != last_speaker]
                if other_names:
                    speaker = other_names[0]

            if not speaker:
                speaker = last_speaker or "角色"

            last_speaker = speaker
            config["_last_speaker"] = speaker
            speaker_history.append(speaker)
            speaker_display = speaker
            lines.append(f"\t\t{speaker_display}")
            lines.append(f"\t\t{dialogue}")
        else:
            part = part.strip()
            if part:
                next_part = parts[part_index + 1] if part_index + 1 < len(parts) else ""
                if next_part and next_part[0] in DIALOGUE_OPEN_CHARS:
                    part = strip_dialogue_cue(part, known_names).strip()
                    if not part:
                        continue
                prev_part = parts[part_index - 1] if part_index > 0 else ""
                if prev_part and prev_part[0] in DIALOGUE_OPEN_CHARS:
                    part = strip_post_dialogue_speaker_cue(part, known_names).strip()
                    if not part:
                        continue
                directions = extract_stage_direction(part)
                if directions:
                    narrative = re.sub(r'[（(][^）)]+[）)]', '', part).strip()
                    if narrative:
                        lines.append(narrative)
                    for d in directions:
                        lines.append(f"（表演指示：{d}）")
                else:
                    lines.append(part)

    return '\n'.join(lines)


def strip_dialogue_cue(text, known_names=None):
    """删除对白前的说话人提示，避免把“某人点头：”渲染成动作正文"""
    known_names = list(dict.fromkeys(known_names or []))
    for name in known_names:
        text = re.sub(rf'(?:{TITLE_PREFIX}){re.escape(name)}\s*(?:{ACTION_CUE_VERBS}).*?[，,。；;：:]*\s*$', '', text)
        text = re.sub(rf'^(?:{TITLE_PREFIX}){re.escape(name)}[，,。；;：:]*\s*$', '', text)
    return text


def strip_post_dialogue_speaker_cue(text, known_names=None):
    """删除对白后的“某某问/说道”等归属提示"""
    known_names = list(dict.fromkeys(known_names or []))
    verb_pattern = "说道|问道|低声道|冷声道|回答|喊道|说|问|道"
    if known_names:
        for name in known_names:
            text = re.sub(rf'^{re.escape(name)}\s*(?:{verb_pattern})[。.!！?？]*', '', text)
    text = re.sub(rf'^(?:他|她)\s*(?:{verb_pattern})[。.!！?？]*', '', text)
    text = re.sub(rf'^[\u4e00-\u9fff]{{2,4}}\s*(?:{verb_pattern})[。.!！?？]*', '', text)
    return text


def infer_dialogue_speaker(text, known_names=None, gender_by_name=None):
    """从对白前的动作/职位/姓名提示中识别说话人"""
    known_names = list(dict.fromkeys(known_names or []))
    if known_names:
        for name in known_names:
            if re.search(rf'(?:{TITLE_PREFIX}){re.escape(name)}\s*(?:{ACTION_CUE_VERBS}).*?[，,。；;：:]*\s*$', text):
                return name
        for name in known_names:
            if re.search(rf'^(?:{TITLE_PREFIX}){re.escape(name)}[，,。；;：:]*\s*$', text.strip()):
                return name
    return ChineseNLP.extract_speaker_with_known_names(text, known_names)


def infer_post_dialogue_speaker(text, known_names=None, gender_by_name=None, last_speaker=None):
    """从对白后的“她问/某人说”识别或回指说话人"""
    known_names = list(dict.fromkeys(known_names or []))
    gender_by_name = gender_by_name or {}
    verb_pattern = "说道|问道|低声道|冷声道|回答|喊道|说|问|道"
    for name in known_names:
        if re.search(rf'^(?:{TITLE_PREFIX}){re.escape(name)}\s*(?:{verb_pattern})', text):
            return name
    pronoun = re.match(rf'^(他|她)\s*(?:{verb_pattern})', text)
    if pronoun:
        gender = "female" if pronoun.group(1) == "她" else "male"
        candidates = [name for name in known_names if gender_by_name.get(name) == gender and name != last_speaker]
        if candidates:
            return candidates[0]
    return None


def extract_stage_direction(text):
    """提取括号内的舞台指示，返回所有匹配项"""
    matches = re.findall(r'[（(]([^）)]+)[）)]', text)
    return matches if matches else []


def oralize_full(text):
    """完全口语化"""
    replacements = [
        (r'难道(你|他|她|我)', r'难不成\1'),
        (r'为何', '怎么'),
        (r'如何', '怎么样'),
        (r'何处', '哪儿'),
        (r'何时', '什么时候'),
        (r'何人', '谁'),
        (r'此事', '这事'),
        (r'诸君', '各位'),
        (r'莫要', '别'),
        (r'勿要', '别'),
        (r'尚未', '还没'),
        (r'极其', '特别'),
        (r'颇为', '挺'),
        (r'略微', '有点'),
        (r'然则', '不过'),
        (r'故而', '所以'),
        (r'倘若', '要是'),
        (r'若非', '要不是'),
    ]
    for pattern, replacement in replacements:
        text = re.sub(pattern, replacement, text)
    return text


def oralize_moderate(text):
    """适度口语化"""
    replacements = [
        (r'为何', '为什么'),
        (r'如何', '怎么样'),
        (r'此事', '这件事'),
        (r'莫要', '不要'),
        (r'勿要', '不要'),
        (r'诸君', '大家'),
    ]
    for pattern, replacement in replacements:
        text = re.sub(pattern, replacement, text)
    return text


def convert_paragraph(para, config, known_characters=None):
    """段落转换入口"""
    if not para.strip():
        return ""

    has_dialogue = any(c in para for c in DIALOGUE_OPEN_CHARS)
    has_inner = any(re.search(p[0], para) for p in INNER_MONOLOGUE_PATTERNS)
    action_handling = config.get("action_handling", "action_detailed")
    scene_desc = config.get("scene_description", "scene_visual")

    if has_dialogue:
        para = process_dialogue_paragraph(para, config, known_characters)
        return para

    if has_inner:
        para = convert_inner_monologue(para, config)

    fidelity = config.get("fidelity", "fidelity_medium")

    if scene_desc == "scene_concise":
        if fidelity != "fidelity_high" and len(para) > 100 and '。' in para:
            threshold = 80 if fidelity == "fidelity_loose" else 100
            if len(para) > threshold:
                sentences = para.split('。')
                keep = 2 if fidelity == "fidelity_loose" else 3
                para = '。'.join(sentences[:keep]) + '。'
    elif scene_desc == "scene_visual":
        has_lighting = any(w in para for w in ['光', '亮', '暗', '影', '明', '昏', '烛', '月', '日'])
        has_color = any(w in para for w in ['红', '白', '黑', '青', '绿', '金', '紫', '碧', '苍', '银'])
        if not has_lighting and not has_color and len(para) > 30:
            lighting_hint = detect_lighting(para)
            if lighting_hint != "自然光线，明暗适中":
                para = para.rstrip('。') + f"。{lighting_hint}。"
    elif scene_desc == "scene_flexible":
        has_action = any(w in para for w in ['打', '战', '冲', '追', '逃', '杀', '劈', '刺', '挡'])
        if not has_action and len(para) > 120 and '。' in para:
            sentences = para.split('。')
            para = '。'.join(sentences[:4]) + '。'

    if action_handling == "action_detailed" and not has_dialogue:
        action_verbs = re.findall(r'(挥[剑拳刀]|拔[剑刀]|出[拳掌手]|劈[下砍]|刺[出入]|冲[上过]|跳[上下起]|翻[身滚]|闪[身避开]|挡[住开]|退[后开步])', para)
        if len(action_verbs) >= 2 and len(para) < 50:
            para = para.rstrip('。') + "。（动作连贯，一气呵成）"

    if not has_dialogue:
        directions = extract_stage_direction(para)
        if directions:
            narrative = re.sub(r'[（(][^）)]+[）)]', '', para).strip()
            parts_out = []
            if narrative:
                parts_out.append(narrative)
            for d in directions:
                parts_out.append(f"（表演指示：{d}）")
            para = '\n'.join(parts_out)

    return para
