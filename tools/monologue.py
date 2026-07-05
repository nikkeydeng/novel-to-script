"""
monologue.py — 心理描写 → 动作/表情 转换
"""

import re

from .constants import (
    INNER_MONOLOGUE_PATTERNS, PAIN_CONVERSION,
    DIALOGUE_OPEN_CHARS,
)
from .nlp_utils import ChineseNLP


def analyze_situation(para):
    """分析段落的情景上下文：角色身份、社交场景、动作状态"""
    situation = {
        "subject": "他",
        "has_dialogue": any(c in para for c in DIALOGUE_OPEN_CHARS),
        "is_moving": bool(re.search(r'(走|跑|跳|奔|追|逃|冲|退|进|来|去|回|起|站|坐|跪|俯|仰|转)', para)),
        "is_kneeling": bool(re.search(r'(跪|拜|俯首|叩首|行礼|躬身)', para)),
        "is_fighting": bool(re.search(r'(剑|刀|拳|刺|劈|砍|挡|攻|守|战|斗|杀|掌[风法影劲]|出掌|对掌|挥拳|出拳|拔剑|挥剑|收剑)', para)),
        "is_with_superior": bool(re.search(r'(掌门|师父|师尊|长老|陛下|王|皇|尊|上|大人|将军|主公|宗主|首座)', para)),
        "is_with_inferior": bool(re.search(r'(弟子|徒弟|徒儿|属下|下人|奴婢|奴才|小儿|晚辈)', para)),
        "is_with_lover": bool(re.search(r'(心爱|爱人|恋人|夫君|妻子|娘子|相公|妾身)', para)),
        "is_public": bool(re.search(r'(众人|众人面前|大厅|大殿|朝堂|百官|弟子们|所有人)', para)),
        "is_alone": bool(re.search(r'(独自|一人|独坐|独处|四下无人|无人)', para)),
        "is_night": bool(re.search(r'(夜|晚|深夜|午夜|月光|月色|昏暗|黑暗|漆黑)', para)),
        "body_part_hint": None,
    }

    body_parts = {
        "手": "手", "拳": "拳", "指": "指", "腕": "手腕",
        "臂": "手臂", "肩": "肩膀", "背": "脊背",
        "脚": "脚", "腿": "腿", "膝": "膝盖",
        "头": "头", "颈": "脖颈", "脸": "脸", "面": "面颊",
        "眼": "眼睛", "目": "目光", "眉": "眉头", "额": "额头",
        "唇": "嘴唇", "口": "嘴", "齿": "牙关",
        "胸": "胸口", "心": "心头", "腹": "腹部",
    }
    for kw, part in body_parts.items():
        if kw in para:
            situation["body_part_hint"] = part
            break

    return situation


def detect_intensity(para):
    """检测情感强度"""
    intensity_words = {
        "high": ["极", "非常", "十分", "无比", "万分", "疯狂", "剧烈", "猛烈", "暴", "狂", "剧", "震", "惊", "骇",
                 "撕心裂肺", "痛不欲生", "怒不可遏", "欣喜若狂", "恐惧万分"],
        "medium": ["很", "相当", "颇为", "甚", "大", "深感", "不由", "不禁", "忍不住", "不觉"],
        "low": ["略", "稍", "微", "有点", "些", "一丝", "一抹", "隐约", "淡淡"],
    }
    for level, words in intensity_words.items():
        if any(w in para for w in words):
            return level
    return "medium"


def generate_contextual_action(text, situation, intensity, emotion_words, ptype):
    """根据情景和情感生成精准的动作/表情描述"""
    has_pain = '疼' in text or '痛' in text or '伤' in text

    if has_pain:
        for pain_word, action in PAIN_CONVERSION.items():
            if pain_word in text:
                return action

    if ptype == 'thought':
        return generate_thought_action(text, situation, intensity, emotion_words)

    if ptype == 'emotion':
        return generate_emotion_action(text, situation, intensity, emotion_words)

    if ptype == 'reaction':
        return generate_reaction_action(text, situation, intensity, emotion_words)

    if ptype == 'flashback':
        return generate_flashback_action(text, situation)

    return '顿了顿'


def generate_thought_action(text, situation, intensity, emotions):
    """根据思考类型生成外部可见动作"""
    is_decision = bool(re.search(r'(决定|打算|计划|准备|要|必须|一定|无论如何)', text))
    is_confused = bool(re.search(r'(疑惑|不解|不明白|为什么|为何|怎么回事)', text))
    is_realization = bool(re.search(r'(明白|懂了|原来|终于|恍然|意识到|发现)', text))
    is_planning = bool(re.search(r'(如何|怎么办|怎样|对策|办法|计策|策略)', text))

    if situation["is_kneeling"] or situation["is_with_superior"]:
        if is_decision:
            return "暗暗攥紧拳头，目光坚定"
        if is_realization:
            return "低头沉思片刻，缓缓抬起头来"
        return "垂首不语，眼神微微闪烁"

    if situation["is_fighting"]:
        if is_decision:
            return "目光骤然一凝，周身气势暴涨"
        if is_confused:
            return "眉头紧锁，动作微微一滞"
        return "眼中精光一闪，出手更快了几分"

    if situation["is_alone"] or not situation["is_public"]:
        if is_decision:
            if intensity == "high":
                return "猛地攥紧拳头，指节捏得发白"
            return "眼神渐渐变得坚定，握紧了拳头"
        if is_confused:
            if intensity == "high":
                return "眉头深锁，来回踱步"
            return "微微偏头，眉间拧出浅浅的纹路"
        if is_realization:
            if intensity == "high":
                return "瞳孔骤然收缩，整个人僵在原地"
            return "眸光微动，若有所思地点了点头"
        if is_planning:
            return "目光沉凝，指尖在桌面上轻轻叩击"
        if "悲伤" in emotions:
            return "缓缓闭上眼睛，喉结上下滚动了一下"
        if "恐惧" in emotions:
            return "抱紧双臂，指节微微泛白"

    if situation["is_public"]:
        if is_decision:
            return "深吸一口气，挺直了脊背"
        if is_confused:
            return "面色不变，眼底却闪过一丝思索"
        if is_realization:
            return "神色如常，眸光却微微一闪"
        return "面上不动声色，暗自动了动手指"

    if "焦虑" in emotions or "恐惧" in emotions:
        return "指甲深深掐进掌心，面上却不动声色"
    if "愤怒" in emotions:
        return "下颌线绷紧，压下翻涌的情绪"
    if "悲伤" in emotions:
        return "眼睫微微颤动，低垂的目光泛起水光"
    if "喜悦" in emotions:
        return "嘴角压了又压，眼底却泄出几分亮色"

    return {
        "high": "呼吸凝滞了一瞬，瞳孔微缩",
        "medium": "眸光沉了沉",
        "low": "眉梢微微一动",
    }.get(intensity, '顿了顿')


def generate_emotion_action(text, situation, intensity, emotions):
    """根据情感类型生成外部可见动作/表情"""
    result_parts = []

    face_reactions = {
        "愤怒": {
            "high": "脸色铁青，额角青筋微微跳动",
            "medium": "脸色沉了下来",
            "low": "面色微沉",
        },
        "悲伤": {
            "high": "眼眶泛红，泪水在眼眶里打转",
            "medium": "眼眶微微泛红",
            "low": "眼底掠过一抹黯然",
        },
        "恐惧": {
            "high": "脸色煞白，瞳孔骤然收缩",
            "medium": "脸色微微发白",
            "low": "面色微变",
        },
        "喜悦": {
            "high": "眉眼弯弯，笑意几乎藏不住",
            "medium": "嘴角微微上扬",
            "low": "眼底漾开一丝笑意",
        },
        "惊讶": {
            "high": "瞳孔地震，整个人愣在原地",
            "medium": "愣了一瞬",
            "low": "眉尾微微一扬",
        },
        "焦虑": {
            "high": "面色焦灼，额角沁出细密的汗珠",
            "medium": "眉头紧锁，神色不安",
            "low": "眉间浮上一丝焦虑",
        },
        "平静": {
            "high": "面色古井无波，目光沉静如水",
            "medium": "神色淡然",
            "low": "面色如常",
        },
        "厌恶": {
            "high": "眉头拧紧，眼底闪过一丝嫌恶",
            "medium": "微微皱眉，别开视线",
            "low": "眉宇间掠过一丝不耐",
        },
    }

    if situation["is_kneeling"]:
        if "激动" in emotions or "喜悦" in emotions or "欣慰" in emotions:
            return "暗暗攥紧拳头，额头抵在地面上，指尖微微发白"
        if "悲伤" in emotions or "委屈" in emotions:
            return "肩膀微微抽动，伏在地上久久没有起身"
        if "恐惧" in emotions or "焦虑" in emotions:
            return "脊背绷紧，额头紧贴地面不敢抬头"

    if situation["is_night"] and situation["is_alone"]:
        if "悲伤" in emotions or "委屈" in emotions:
            return "抱着膝盖蜷缩在角落里，将脸埋进臂弯"
        if "恐惧" in emotions or "焦虑" in emotions:
            return "裹紧被子，指尖攥得发白，目光在黑暗中游移"
        if "愤怒" in emotions or "激动" in emotions:
            return "在黑暗中睁着眼，盯着天花板，胸口微微起伏"

    if situation["is_fighting"]:
        if "愤怒" in emotions:
            return "双目赤红，出手越发凌厉狠辣"
        if "恐惧" in emotions:
            return "动作变得凌乱，额角冷汗涔涔"
        if "激动" in emotions or "热血" in emotions:
            return "战意翻涌，招式大开大合"

    for emo in emotions:
        if emo in face_reactions:
            result_parts.append(face_reactions[emo].get(intensity, face_reactions[emo]["medium"]))

    body_reactions = {
        "愤怒": {
            "high": "指节捏得咔咔作响",
            "medium": "握紧的拳头微微发抖",
        },
        "恐惧": {
            "high": "双腿发软，几乎站不稳",
            "medium": "身子不易察觉地往后缩了缩",
        },
        "悲伤": {
            "high": "肩膀微微抽动",
            "medium": "垂在身侧的手指蜷了蜷",
        },
        "焦虑": {
            "high": "来回踱步，手心全是汗",
            "medium": "不安地攥紧衣角",
        },
        "喜悦": {
            "high": "激动得双手微颤",
            "medium": "指尖轻轻敲击着桌面",
        },
        "欣慰": {
            "high": "长长舒出一口气，肩膀松弛下来",
            "medium": "神色柔和下来，眉间舒展",
        },
        "激动": {
            "high": "双手紧握成拳，身子微微发抖",
            "medium": "呼吸微微急促，眼中亮起一抹光",
        },
        "委屈": {
            "high": "咬着下唇，拼命忍住即将夺眶而出的泪水",
            "medium": "别过脸去，眼眶发酸",
        },
        "轻蔑": {
            "high": "嘴角勾起一抹嘲讽的弧度",
            "medium": "眉梢微挑，眼底一片凉薄",
        },
    }

    for emo in emotions:
        if emo in body_reactions:
            result_parts.append(body_reactions[emo].get(intensity, body_reactions[emo]["medium"]))

    if not result_parts:
        return f"表情微微变化"

    return "，".join(result_parts[:2])


def generate_reaction_action(text, situation, intensity, emotions):
    """根据'心中一惊/一紧'类反应生成外部动作"""
    if '一紧' in text:
        if situation["is_kneeling"] or situation["is_with_superior"]:
            return "脊背绷紧，指尖微微发凉"
        if situation["is_fighting"]:
            return "心头警铃大作，身体本能地做出防御姿态"
        if intensity == "high":
            return "心脏猛地一缩，呼吸都漏了一拍"
        return "胸口发紧，指尖不自觉地蜷了蜷"

    if '一沉' in text:
        if situation["is_public"]:
            return "面色不变，眼底却沉了沉"
        return "心往下沉了沉，脸色微微发白"

    if '一暖' in text:
        if situation["is_with_lover"]:
            return "鼻尖微微发酸，眼底泛起温柔的笑意"
        return "眉眼间的冷硬融化了几分"

    if '一酸' in text or '一荡' in text:
        if situation["is_with_lover"]:
            return "眼眶发热，视线有些模糊"
        return "喉间一梗，别过脸去"

    if '一惊' in text or '一震' in text:
        if situation["is_public"]:
            return "瞳孔微不可察地缩了缩，旋即恢复如常"
        if intensity == "high":
            return "猛地抬起头来，瞳孔骤缩"
        return "浑身一震，怔在原地"

    return '身体微微一僵'


def generate_flashback_action(text, situation):
    """根据回忆/闪回生成外部动作"""
    if situation["is_night"]:
        return "望着窗外出神，目光渐渐失焦"
    if situation["is_alone"]:
        return "缓缓闭上眼睛，陷入久久的沉默"
    if situation["is_kneeling"]:
        return "低着头，肩膀微微发抖"
    return "目光变得悠远，仿佛穿透了眼前的景象"


def convert_inner_monologue(para, config):
    """将心理描写转换为外部可见的动作/表情，精准匹配情景"""
    mode = config.get("inner_monologue", "inner_action")
    result = para

    situation = analyze_situation(para)
    intensity = detect_intensity(para)

    if mode == "inner_voiceover":
        for pattern, ptype in INNER_MONOLOGUE_PATTERNS:
            if ptype in ('thought', 'emotion'):
                m = re.search(pattern, result)
                if m:
                    before = result[:m.start()]
                    matched = m.group(0)
                    after = result[m.end():]
                    after = re.sub(r'^[，,、\s]+', '', after)
                    after = re.sub(r'^一阵[\u4e00-\u9fff]{2,8}[，。！？、\s]*', '', after)
                    result = f"{before}（内心独白）{matched}。{after}"
        return result

    if mode == "inner_flashback":
        for pattern, ptype in INNER_MONOLOGUE_PATTERNS:
            if ptype == 'flashback':
                m = re.search(pattern, result)
                if m:
                    action = generate_flashback_action(result, situation)
                    before = result[:m.start()]
                    after = result[m.end():]
                    after = re.sub(r'^[，,、\s]+', '', after)
                    result = f"{before}{action}。{after}"
        return result

    if mode == "inner_dialogue":
        for pattern, ptype in INNER_MONOLOGUE_PATTERNS:
            if ptype == 'thought':
                m = re.search(pattern, result)
                if m:
                    before = result[:m.start()]
                    after = result[m.end():]
                    after = re.sub(r'^[，,、\s]+', '', after)
                    result = f"{before}（低声自语）{after}"
        return result

    if mode == "inner_action":
        emotion_words = ChineseNLP.detect_emotion_words(result)
        for pattern, ptype in INNER_MONOLOGUE_PATTERNS:
            m = re.search(pattern, result)
            if m:
                replacement = generate_contextual_action(result, situation, intensity, emotion_words, ptype)
                before = result[:m.start()]
                after = result[m.end():]
                after = re.sub(r'^[，,、\s]+', '', after)
                after = re.sub(r'^一阵[\u4e00-\u9fff]{2,8}[，。！？、\s]*', '', after)
                after = re.sub(r'^[\u4e00-\u9fff]{1,4}(?:不由|不禁|忍不住|几乎)[\u4e00-\u9fff]{2,8}[，。！？、\s]*', '', after)
                after = re.sub(r'^(?:悲伤|恐惧|愤怒|喜悦|惊讶|焦虑|紧张|激动|不安|害怕|担心|疑惑|震惊|平静|委屈|欣慰|不屑)[，。！？、\s]*', '', after)
                after = re.sub(r'^(?:伤口|后背|脑海|心头|心中|掌心|额头|全身)[\u4e00-\u9fff]{0,4}[，。！？、\s]*', '', after)
                after = re.sub(r'^(?:猛地|突然|骤然|赶紧|连忙|急忙|立刻|马上|迅速)[，]?\s*', '', after)
                after = re.sub(r'^[，,、\s]+', '', after)
                matched_word = m.group(0).strip()
                after = re.sub(re.escape(matched_word).replace(r'\ ', r'\s*'), '', after, count=1)
                after = re.sub(r'^[，,、\s]+', '', after)
                result = f"{before}{replacement}。{after}" if not replacement.endswith('。') else f"{before}{replacement}{after}"
                break
        return result

    if mode == "inner_mixed":
        fidelity = config.get("fidelity", "fidelity_medium")
        if fidelity == "fidelity_high":
            return convert_inner_monologue(para, {**config, "inner_monologue": "inner_voiceover"})
        return convert_inner_monologue(para, {**config, "inner_monologue": "inner_action"})

    return result
