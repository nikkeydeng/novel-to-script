"""
chapter_scene.py — 章节提取与场景边界检测
"""

import re

from .constants import (
    LOCATION_SUFFIXES, LOCATION_REGEX_SUFFIXES, INDOOR_SUFFIXES,
    TIME_KEYWORDS, TIME_TRANSITIONS, classify_int_ext,
)
from .nlp_utils import ChineseNLP


NON_LOCATION_TERMS = {
    "产品", "法务", "公关", "运维", "负责人", "经理", "主管", "总监",
    "林轩", "顾行舟", "阿宁", "许曼", "陈屿", "林乔", "韩悦",
}


def is_valid_location_candidate(candidate):
    """过滤地点候选中的人名、职能词、标点粘连和动作短语"""
    if not candidate:
        return False
    candidate = candidate.strip()
    if not re.match(r'^[\u4e00-\u9fff]{2,12}$', candidate):
        return False
    if candidate in NON_LOCATION_TERMS:
        return False
    if any(term in candidate for term in ["说道", "问道", "低声", "不是", "没有", "看向", "站在", "打断", "推了推"]):
        return False
    if re.search(r'(?:他|她|我|你|如果|不是|就是|产品|法务|公关|运维)$', candidate):
        return False
    return True


def extract_chapters(text):
    """提取小说章节，支持多种章节标记"""
    patterns = [
        r'(?:第[一二三四五六七八九十百千\d\s]+章)',
        r'(?:第[一二三四五六七八九十百千\d\s]+节)',
        r'(?:第[一二三四五六七八九十百千\d\s]+回)',
        r'(?:第[一二三四五六七八九十百千\d\s]+卷)',
        r'(?:序章|序幕|尾声|楔子|后记|番外)',
    ]
    combined = '|'.join(patterns)
    chapter_pattern = re.compile(f'({combined})\\s*[^\\n]*')

    chapters = []
    lines = text.split('\n')
    current_chapter = None
    current_content = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            current_content.append(line)
            continue
        m = chapter_pattern.match(stripped)
        if m:
            if current_chapter is not None and current_content:
                chapters.append({
                    "title": current_chapter,
                    "content": '\n'.join(current_content).strip()
                })
            current_chapter = stripped
            current_content = []
        else:
            current_content.append(line)

    if current_chapter is not None and current_content:
        chapters.append({
            "title": current_chapter,
            "content": '\n'.join(current_content).strip()
        })

    if not chapters:
        chapters = [{"title": "全文", "content": text.strip()}]

    return chapters


def detect_scene_boundaries(paragraphs, known_characters=None):
    """
    语义级场景边界检测。
    检测地点/时间/角色变化，返回场景列表。
    """
    scenes = []
    if not paragraphs:
        return scenes

    current_location = "未知地点"
    current_time = "日"
    current_chars = set()
    current_paras = []
    scene_id = 0

    known_char_names = {c["name"] for c in (known_characters or [])}

    for i, para in enumerate(paragraphs):
        para = para.strip()
        if not para:
            continue

        new_location = detect_location(para)
        new_time = detect_time(para)
        new_char = detect_characters_in_para(para, known_char_names)

        is_new_location = new_location and new_location != current_location
        is_new_time = new_time and new_time != current_time
        is_strong_break = bool(re.search(r'(?:^|[\n。！？])(?:与此同时|另一边|同一时间|镜头转|画面切|话分两头)', para))
        is_time_transition = any(re.search(re.escape(tt), para) for tt in TIME_TRANSITIONS)

        should_break = (
            (is_new_location and len(current_paras) >= 1) or
            (is_strong_break) or
            (is_time_transition and len(current_paras) >= 2) or
            (is_new_time and len(current_paras) >= 3)
        )

        if should_break and current_paras:
            scene_id += 1
            scenes.append({
                "id": f"scene_{scene_id:03d}",
                "scene_number": scene_id,
                "location": current_location,
                "time": current_time,
                "characters": list(current_chars),
                "paragraphs": current_paras,
                "para_count": len(current_paras),
            })
            current_paras = []

        if new_location:
            current_location = new_location
        if new_time:
            current_time = new_time
        if new_char:
            current_chars.update(new_char)

        if is_strong_break and current_paras:
            pass

        current_paras.append(para)

    if current_paras:
        scene_id += 1
        scenes.append({
            "id": f"scene_{scene_id:03d}",
            "scene_number": scene_id,
            "location": current_location,
            "time": current_time,
            "characters": list(current_chars),
            "paragraphs": current_paras,
            "para_count": len(current_paras),
        })

    return scenes


def detect_location(para):
    """检测段落中的地点信息"""
    matches = []
    common_non_location_words = {
        "说道", "知道", "一道", "大道", "人道", "天道", "地道",
        "霸道", "信道", "报道", "通道", "云海", "脑海", "人海",
        "火海", "血海", "花海", "林海", "苦海", "林轩", "书轩",
    }
    exclude_chars = {"的", "了", "在", "是", "有", "不", "就", "之", "为", "所", "以", "与", "及", "和", "也", "都", "还", "或", "但"}

    for candidate in extract_regex_location_candidates(para):
        if candidate not in common_non_location_words and is_valid_location_candidate(candidate):
            matches.append(candidate)

    words = ChineseNLP.segment(para)
    for i, w in enumerate(words):
        for suffix in LOCATION_SUFFIXES:
            if w.endswith(suffix) and len(w) >= 2:
                if w in common_non_location_words:
                    continue
                if not is_valid_location_candidate(w):
                    continue
                if any(c in w for c in exclude_chars):
                    continue
                matches.append(w)
                break
            if len(w) == 1 and w == suffix and i > 0:
                next_word = words[i + 1] if i + 1 < len(words) else ""
                if suffix == "站" and next_word in {"在", "着", "起"}:
                    continue
                prev = words[i-1]
                if prev in exclude_chars:
                    continue
                compound = prev + w
                if compound not in common_non_location_words and is_valid_location_candidate(compound):
                    if not any(c in compound for c in exclude_chars):
                        matches.append(compound)
                if i > 1:
                    prev2 = words[i-2]
                    if prev2 in exclude_chars:
                        continue
                    compound3 = prev2 + prev + w
                    if compound3 not in common_non_location_words and is_valid_location_candidate(compound3):
                        if not any(c in compound3 for c in exclude_chars):
                            matches.append(compound3)
                break
    if matches:
        for preferred in ("会议室", "山门", "茶馆", "大殿"):
            if preferred in matches:
                return preferred
        return matches[-1]
    return None


def extract_regex_location_candidates(text):
    """从未稳定分词的句子中补充现代/机构/空间类地点候选"""
    suffix_alt = "|".join(sorted((re.escape(s) for s in LOCATION_REGEX_SUFFIXES), key=len, reverse=True))
    candidates = []
    for match in re.finditer(rf'([\u4e00-\u9fff]{{1,10}}(?:{suffix_alt}))', text):
        candidate = match.group(1)
        next_char = text[match.end():match.end() + 1]
        if candidate.endswith("站") and next_char in {"在", "着", "起"}:
            continue
        candidate = re.sub(r'^(?:在|到|至|从|向|往|于|和|与|把|将|见|是|的|了|这|那|一个|一座)', '', candidate)
        candidate = re.sub(r'(?:外|内|前|后|里|中|上|下)$', lambda m: m.group(0) if len(candidate) <= 3 else '', candidate)
        if candidate.endswith("山门") and len(candidate) > 2:
            candidate = "山门"
        if 2 <= len(candidate) <= 12 and is_valid_location_candidate(candidate):
            candidates.append(candidate)
    return candidates


def detect_time(para):
    """检测段落中的时间信息"""
    for keyword, normalized in TIME_KEYWORDS.items():
        if keyword in para:
            return normalized
    return None


def detect_characters_in_para(para, known_names):
    """检测段落中出现的已知角色"""
    found = set()
    for name in known_names:
        if name in para:
            found.add(name)
    return found
