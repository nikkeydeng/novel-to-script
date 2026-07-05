"""
detection.py — 场景属性检测（表演节拍、音乐、服饰、文化风格等）
放置于独立模块以避免 formatting ↔ timeline 循环导入。
"""

import re

from .constants import (
    COLOR_KEYWORDS, GARMENT_KEYWORDS, MATERIAL_KEYWORDS,
    MAKEUP_STATUS_KEYWORDS, ACTION_BEAT_LIBRARY,
    CHARACTER_BLACKLIST, DIALOGUE_SPLIT_PATTERN,
    DEFAULT_CONFIG, get_cultural_profile, detect_lighting,
)
from .nlp_utils import ChineseNLP


def detect_performance_beats(text, config=None):
    """将情绪/关系/动作意图转换为可表演的人物动作节拍"""
    emotions = ChineseNLP.detect_emotion_words(text)
    candidates = []
    if "恐惧" in emotions:
        candidates.append("fear")
    if "愤怒" in emotions or "轻蔑" in emotions:
        candidates.append("anger")
    if "悲伤" in emotions or "委屈" in emotions:
        candidates.append("grief")
    if "喜悦" in emotions or "欣慰" in emotions or "激动" in emotions:
        candidates.append("joy")
    if "焦虑" in emotions or any(w in text for w in ["不安", "紧张", "心中一紧", "杀气", "危机"]):
        candidates.append("tension")
    if any(w in text for w in ["撒谎", "隐瞒", "瞒着", "不敢说", "避开", "支吾"]):
        candidates.append("deception")
    if any(w in text for w in ["逼近", "压迫", "威压", "居高临下", "命令", "冷冷"]):
        candidates.append("pressure")
    if any(w in text for w in ["心动", "脸红", "耳根", "温柔", "凝视", "相拥"]):
        candidates.append("romance")
    if any(w in text for w in ["决定", "发誓", "必须", "从今日起", "绝不", "一定"]):
        candidates.append("resolve")
    if any(w in text for w in ["剑", "刀", "拳", "刺", "劈", "砍", "激战", "搏杀", "攻上"]):
        candidates.append("combat")

    if not candidates:
        candidates.append("resolve" if any(w in text for w in ["握紧", "站起", "抬头"]) else "tension")

    beats = []
    for key in list(dict.fromkeys(candidates))[:3]:
        label, action, note = ACTION_BEAT_LIBRARY[key]
        beats.append({
            "beat": label,
            "visible_action": action,
            "performance_note": note,
        })
    return beats


def detect_music_cue(text, config):
    """生成每场音乐和声音设计提示"""
    from .constants import detect_sound_effects  # local to avoid cycle at import time
    emotions = ChineseNLP.detect_emotion_words(text)
    genre = config.get("genre", "xianxia")
    profile = get_cultural_profile(config)
    sounds = detect_sound_effects(text)

    if any(e in emotions for e in ["恐惧", "焦虑"]) or any(w in text for w in ["杀气", "危机", "漆黑"]):
        mood = "悬疑压迫"
        cue = "低频铺底先入，关键动作前短暂停顿"
    elif any(e in emotions for e in ["愤怒", "激动"]) or any(w in text for w in ["攻上", "迎敌", "战", "剑"]):
        mood = "热血紧张"
        cue = "鼓点随动作加速，冲突爆发时增强低鼓"
    elif any(e in emotions for e in ["悲伤", "委屈"]):
        mood = "悲怆克制"
        cue = "对白后进入弱弦乐，避免盖住角色呼吸"
    elif any(e in emotions for e in ["喜悦", "欣慰"]):
        mood = "温暖释然"
        cue = "轻音乐在情绪落点后进入，保持留白"
    elif genre in ("xianxia", "wuxia"):
        mood = "空灵古风"
        cue = "环境声先行，镜头建立后加入旋律"
    else:
        mood = "中性叙事"
        cue = "低音量铺底，转场处自然淡出"

    instruments = profile.get("music", [])[:3]
    if genre == "horror" and "低频合成器" not in instruments:
        instruments.append("低频合成器")
    if genre == "romance" and "弦乐" not in instruments:
        instruments.append("弦乐")

    return {
        "bgm_mood": mood,
        "instrumentation": instruments,
        "sound_design": sounds if sounds else ["环境底噪", "角色呼吸"],
        "music_cue": cue,
    }


def is_key_ai_directing_moment(text):
    return any(re.search(p, text) for p in [
        r'(高潮|关键时刻|致命|决一死战|生死|尾钩)',
        r'(突然|骤然|猛地|霍然)',
        r'(攻上|迎敌|激战|搏杀|刺|劈|砍)',
        r'(震惊|崩溃|绝望|狂喜|心动|告白)',
    ])


def should_emit_music_cue(text, config):
    mode = config.get("music_cues", "music_scene")
    if mode == "music_none":
        return False
    if mode == "music_key":
        return is_key_ai_directing_moment(text)
    return True


def should_emit_performance_actions(text, config):
    mode = config.get("performance_actions", "actions_contextual")
    if mode == "actions_none":
        return False
    if mode == "actions_minimal":
        return is_key_ai_directing_moment(text)
    return True


def detect_costume_elements(text, config=None):
    """提取服饰、材质、配饰、破损与妆容状态"""
    config = config or DEFAULT_CONFIG
    profile = get_cultural_profile(config)
    colors = []
    for color_name, keywords in COLOR_KEYWORDS.items():
        if any(kw in text for kw in keywords):
            colors.append(color_name)

    garments = []
    for kw, label in GARMENT_KEYWORDS.items():
        if kw in text and label not in garments:
            garments.append(label)
    materials = []
    for kw, label in MATERIAL_KEYWORDS.items():
        if kw in text and label not in materials:
            materials.append(label)
    accessories = [p for p in profile.get("props", []) if p in text]
    for acc in re.findall(r'([\u4e00-\u9fff]{1,3}(?:佩|簪|冠|链|镯|坠|环|戒|带|令))', text):
        if acc not in accessories:
            accessories.append(acc)

    damage = []
    for kw, label in [("破", "破损"), ("裂", "撕裂"), ("血", "染血"), ("湿", "潮湿"), ("尘", "沾尘"), ("焦", "焦痕")]:
        if kw in text and label not in damage:
            damage.append(label)

    makeup_status = []
    for kw, label in MAKEUP_STATUS_KEYWORDS.items():
        if kw in text and label not in makeup_status:
            makeup_status.append(label)

    return {
        "garments": garments or [profile.get("costume", "基础服装")],
        "colors": colors or ["随文化风格设定"],
        "materials": materials or ["材质待定"],
        "accessories": accessories[:6],
        "damage_state": damage or ["完整"],
        "makeup_status": makeup_status or ["常态"],
    }


def infer_character_visual_profile(name, text, config=None):
    """推断角色外观、服饰与状态，用于 character_bible"""
    idx = text.find(name)
    context = text[max(0, idx - 120): idx + 160] if idx >= 0 else text[:240]
    costume = detect_costume_elements(context, config)
    traits = []
    for kw, label in [
        ("少年", "少年感"), ("少女", "少女感"), ("白发", "白发"), ("老者", "年长"),
        ("高大", "高大身形"), ("瘦", "清瘦"), ("目光如炬", "目光锐利"), ("冷", "气质冷峻"),
    ]:
        if kw in context and label not in traits:
            traits.append(label)
    return {
        "appearance": traits or ["外观待人工确认"],
        "base_costume": costume,
        "consistency_prompt": f"{name}保持相同面部特征、发型轮廓、身形比例和核心服饰识别点",
    }


def infer_dialogue_voice(name, text):
    """推断角色台词风格"""
    quotes = []
    for match in re.finditer(DIALOGUE_SPLIT_PATTERN, text):
        before = text[max(0, match.start() - 40):match.start()]
        after = text[match.end():match.end() + 20]
        if name in before or name in after:
            quotes.append(match.group(0)[1:-1])
    sample = " ".join(quotes[:3])
    if any(w in sample for w in ["本座", "尔等", "放肆", "退下"]):
        tone = "威严克制"
    elif any(w in sample for w in ["弟子", "师父", "掌门", "晚辈"]):
        tone = "恭敬谨慎"
    elif any(w in sample for w in ["不要", "为什么", "怎么办", "就是"]):
        tone = "口语自然"
    else:
        tone = "中性叙事对白"
    return {
        "tone": tone,
        "sentence_length": "短句为主" if sample and len(sample) / max(1, len(quotes)) < 16 else "中等句长",
        "addressing": "保留原文称谓体系",
        "sample_dialogue": quotes[:3],
    }
