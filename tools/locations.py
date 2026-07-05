"""
locations.py — 地点提取与合并
"""

import re
from collections import defaultdict

from .constants import (
    LOCATION_SUFFIXES, LOCATION_REGEX_SUFFIXES, INDOOR_SUFFIXES,
    NON_NOVEL_TERMS, classify_int_ext,
)
from .nlp_utils import ChineseNLP
from .chapter_scene import extract_regex_location_candidates, is_valid_location_candidate


def extract_locations(text):
    """提取并合并场景地点"""
    candidates = defaultdict(int)
    common_non_location_words = {
        "说道", "知道", "一道", "大道", "人道", "天道", "地道",
        "霸道", "信道", "报道", "通道", "云海", "脑海", "人海",
        "火海", "血海", "花海", "林海", "苦海", "林轩", "书轩",
    }

    exclude_chars = {"的", "了", "在", "是", "有", "不", "就", "之", "为", "所", "以", "与", "及", "和", "也", "都", "还", "或", "但"}

    for sent in re.split(r'[。！？\n]', text):
        if not sent.strip():
            continue
        for candidate in extract_regex_location_candidates(sent):
            if candidate not in common_non_location_words:
                if is_valid_location_candidate(candidate) and not any(c in candidate for c in exclude_chars):
                    candidates[candidate] += 1
        words = ChineseNLP.segment(sent)
        for i, w in enumerate(words):
            for suffix in LOCATION_SUFFIXES:
                if w.endswith(suffix) and len(w) >= 2:
                    if w in common_non_location_words:
                        continue
                    if not is_valid_location_candidate(w):
                        continue
                    if any(c in w for c in exclude_chars):
                        continue
                    candidates[w] += 1
                    break
                if len(w) == 1 and w == suffix and i > 0:
                    next_word = words[i + 1] if i + 1 < len(words) else ""
                    if suffix == "站" and next_word in {"在", "着", "起"}:
                        continue
                    prev = words[i-1]
                    if prev in exclude_chars:
                        continue
                    candidate = prev + w
                    if candidate not in common_non_location_words and is_valid_location_candidate(candidate):
                        if not any(c in candidate for c in exclude_chars):
                            candidates[candidate] += 1
                    if i > 1:
                        prev2 = words[i-2]
                        compound3 = prev2 + prev + w
                        if prev2 not in exclude_chars and compound3 not in common_non_location_words and is_valid_location_candidate(compound3):
                            if not any(c in compound3 for c in exclude_chars):
                                candidates[compound3] += 1
                    break

    locations = []
    for loc, count in sorted(candidates.items()):
        score, confidence, evidence = score_location_candidate(loc, text, count)
        if confidence < 0.35:
            continue
        locations.append({
            "name": loc,
            "type": classify_int_ext(loc).replace(".", ""),
            "indoor": classify_int_ext(loc) == "INT.",
            "scenes": 0,
            "mentions": count,
            "score": round(score, 2),
            "confidence": round(confidence, 2),
            "evidence": evidence,
        })
    locations.sort(key=lambda x: (-x["confidence"], x["name"]))
    return locations


def score_location_candidate(location, text, mentions=1):
    """给地点候选打置信度分，减少短语粘连和说明文本误判"""
    score = mentions * 1.2
    evidence = []
    if not is_valid_location_candidate(location):
        return -5, 0.0, ["invalid_location_shape"]
    if re.search(r'(?:来到|进入|走进|抵达|站在|位于|回到|穿过|赶往)' + re.escape(location), text):
        score += 3
        evidence.append("movement_context")
    if re.search(re.escape(location) + r'(?:内|外|前|后|里|中|上|下|深处|门前)', text):
        score += 2
        evidence.append("spatial_suffix_context")
    if any(location.endswith(s) for s in INDOOR_SUFFIXES):
        score += 1
        evidence.append("indoor_suffix")
    if location in {"会议室", "茶馆", "大殿", "山门"}:
        score += 2
        evidence.append("canonical_scene_location")
    if any(term in location for term in NON_NOVEL_TERMS):
        score -= 4
        evidence.append("non_novel_term_penalty")
    if len(location) > 6 or "、" in location or "/" in location:
        score -= 2
        evidence.append("shape_penalty")
    confidence = max(0.0, min(1.0, score / 8.0))
    return score, confidence, evidence


def merge_locations(locations):
    """按类合并相似场景"""
    merged = {}
    for loc in locations:
        key = loc["name"]
        if not any(k for k in merged if key.startswith(k) or k.startswith(key)):
            merged[key] = loc
    return list(merged.values())
