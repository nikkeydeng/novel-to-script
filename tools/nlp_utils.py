"""
nlp_utils.py — 中文 NLP 工具（封装 jieba 分词 + 启发式规则）
"""

import re
from collections import Counter

try:
    import jieba
except ImportError:
    jieba = None

from .constants import CHARACTER_BLACKLIST, CHARACTER_CONTEXT_VERBS


class ChineseNLP:
    """中文 NLP 工具（封装 jieba 分词 + 启发式规则）"""

    @staticmethod
    def segment(text):
        if jieba:
            return list(jieba.cut(text))
        return list(text)

    @staticmethod
    def extract_potential_names(text, min_freq=3):
        """提取潜在角色名：jieba 分词 + 启发式过滤"""
        regex_names = ChineseNLP._extract_names_regex(text, min_freq)

        if not jieba:
            return regex_names

        words = ChineseNLP.segment(text)
        candidates = []
        for w in words:
            w = w.strip()
            if len(w) < 2 or len(w) > 4:
                continue
            if w in CHARACTER_BLACKLIST:
                continue
            if not re.match(r'^[\u4e00-\u9fff]{2,4}$', w):
                continue
            candidates.append(w)

        counter = Counter(candidates)
        for item in regex_names:
            counter[item["name"]] += item.get("mentions", 1)

        return ChineseNLP._rank_name_counter(counter, min_freq)

    @staticmethod
    def _extract_names_regex(text, min_freq=3):
        """正则方式提取人名（jieba 不可用时的后备方案）"""
        candidates = []
        verb_pattern = '|'.join(re.escape(v) for v in sorted(CHARACTER_CONTEXT_VERBS, key=len, reverse=True))
        patterns = [
            r'[。，、；：？！\n\s]([\u4e00-\u9fff]{2,4})[。，、；：？！\n\s]',
            rf'([\u4e00-\u9fff]{{2,4}})(?:{verb_pattern})',
            rf'[\"""「『][^\"""」』]+[\"""」』]\s*([\u4e00-\u9fff]{{2,4}})(?:{verb_pattern})',
            rf'(?:看到|望着|看向|跟着|拉住|扶起|拦住|追上|打量了?|盯着)([\u4e00-\u9fff]{{2,4}})',
            rf'([\u4e00-\u9fff]{{2,4}})(?:走近|走来|站起|跪下|跟着|握紧|来到|抬头|低头|转身|冲出|跑进)',
            r'「([\u4e00-\u9fff]{2,4})」',
            r'『([\u4e00-\u9fff]{2,4})』',
        ]
        for pattern in patterns:
            matches = re.findall(pattern, text)
            for match in matches:
                name = match[0] if isinstance(match, tuple) else match
                if ChineseNLP._is_plausible_character_name(name):
                    candidates.append(name)

        counter = Counter(candidates)
        return ChineseNLP._rank_name_counter(counter, min_freq)

    @staticmethod
    def _is_plausible_character_name(name):
        if not name:
            return False
        name = name.strip()
        if len(name) < 2 or len(name) > 4:
            return False
        if name in CHARACTER_BLACKLIST:
            return False
        if not re.match(r'^[\u4e00-\u9fff]{2,4}$', name):
            return False
        bad_prefixes = ("将", "把", "为", "从", "在", "到", "与", "和", "及", "或", "被", "他", "她", "它")
        bad_suffixes = ("小", "大", "的", "了", "着", "过", "中", "里", "上", "下", "冷")
        if name.startswith(bad_prefixes) or name.endswith(bad_suffixes):
            return False
        action_tails = (
            "抬头", "低头", "回头", "转身", "点头", "摇头", "皱眉", "叹气", "沉默",
            "握紧", "知道", "看着", "穿着", "来到", "走进", "跑进", "站起",
        )
        if any(name.endswith(tail) for tail in action_tails):
            return False
        if re.search(r'(?:护法|弟子|掌门|长老).?[冷笑怒喝问说]$', name):
            return False
        return True

    @staticmethod
    def _rank_name_counter(counter, min_freq=3):
        names = [{"name": k, "mentions": v, "type": "unknown"}
                 for k, v in counter.most_common(50)
                 if v >= min_freq and ChineseNLP._is_plausible_character_name(k)]
        return names

    @staticmethod
    def extract_speaker(text_before_dialogue):
        """从对白前的文本中提取说话人"""
        return ChineseNLP.extract_speaker_with_known_names(text_before_dialogue)

    @staticmethod
    def extract_speaker_with_known_names(text_before_dialogue, known_names=None):
        """从对白前文本中提取说话人；已知角色优先，避免把动作短语当角色名"""
        known_names = sorted(set(known_names or []), key=len, reverse=True)
        text = text_before_dialogue[-100:] if len(text_before_dialogue) > 100 else text_before_dialogue

        if known_names:
            speaker_verbs = "|".join(re.escape(v) for v in sorted(CHARACTER_CONTEXT_VERBS, key=len, reverse=True))
            action_verbs = (
                "点头|摇头|抬头|低头|回头|转身|起身|站起|跪下|冷笑|苦笑|笑了笑|"
                "皱眉|叹气|沉默|看着|望着|盯着|握紧|松开|停下|上前|后退"
            )
            for name in known_names:
                name_re = re.escape(name)
                patterns = [
                    rf'{name_re}\s*(?:{speaker_verbs})\s*$',
                    rf'{name_re}\s*(?:{action_verbs})?[，,。；;：:]*\s*$',
                    rf'{name_re}\s*(?:{action_verbs})?[，,。；;：:]\s*$',
                ]
                if any(re.search(pattern, text) for pattern in patterns):
                    return name

        verb_pattern = '|'.join(re.escape(v) for v in sorted(CHARACTER_CONTEXT_VERBS, key=len, reverse=True))
        patterns = [
            r'([\u4e00-\u9fff]{2,4})[:：](?:\s*[「『])',
            r'([\u4e00-\u9fff]{2,4})[:：]',
            rf'([\u4e00-\u9fff]{{2,4}}?)(?:{verb_pattern})',
            r'只听([\u4e00-\u9fff]{2,4})道',
            r'只听得([\u4e00-\u9fff]{2,4})',
        ]
        for pattern in patterns:
            m = re.search(pattern, text)
            if m:
                name = m.group(1)
                if ChineseNLP._is_plausible_character_name(name):
                    return name
        return None

    @staticmethod
    def detect_emotion_words(text):
        """检测文本中的情绪词（含成语和复合词）"""
        emotions = {
            "愤怒": ["愤怒", "生气", "怒", "恼", "火", "恨", "暴跳", "咆哮", "咬牙",
                     "怒不可遏", "勃然大怒", "怒火", "愤然", "愠怒", "忿然"],
            "悲伤": ["悲伤", "伤心", "难过", "哀", "哭", "泣", "泪", "悲痛", "痛心",
                     "悲愤", "哀伤", "凄然", "酸楚", "苦涩", "哽咽", "啜泣", "呜咽",
                     "心酸", "伤感", "黯然"],
            "恐惧": ["恐惧", "害怕", "怕", "慌", "惊恐", "恐慌", "畏惧", "胆怯",
                     "惊惧", "惧怕", "心悸", "胆寒", "毛骨悚然", "不寒而栗",
                     "惶惶", "惊慌", "骇然"],
            "喜悦": ["喜悦", "高兴", "开心", "笑", "乐", "欢喜", "愉快", "快乐",
                     "欣喜", "狂喜", "雀跃", "喜色", "喜气", "欢欣", "愉悦",
                     "欣喜若狂", "眉开眼笑"],
            "惊讶": ["惊讶", "震惊", "吃惊", "诧异", "意外", "惊", "愕然",
                     "目瞪口呆", "难以置信", "怔住", "愣住", "错愕", "讶异"],
            "厌恶": ["厌恶", "恶心", "反感", "讨厌", "嫌弃", "憎恶", "厌烦", "腻烦"],
            "焦虑": ["焦虑", "紧张", "不安", "着急", "焦躁", "急躁", "烦躁",
                     "忐忑", "心神不宁", "坐立不安", "如坐针毡", "焦虑不安"],
            "平静": ["平静", "淡然", "从容", "淡定", "镇定", "冷静", "沉稳",
                     "不动声色", "面不改色", "古井无波", "坦然"],
            "激动": ["激动", "澎湃", "热血", "振奋", "激昂", "心潮", "难平"],
            "欣慰": ["欣慰", "宽慰", "释然", "如释重负", "松了口气", "安心"],
            "轻蔑": ["轻蔑", "不屑", "藐视", "鄙夷", "嗤笑", "冷笑", "嘲讽"],
            "委屈": ["委屈", "冤枉", "不忿", "憋屈", "压抑", "郁闷"],
        }
        result = []
        for emotion, words in emotions.items():
            if any(w in text for w in words):
                result.append(emotion)
        return result
