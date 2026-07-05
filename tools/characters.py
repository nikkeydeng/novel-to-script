"""
characters.py — 角色提取与关系分析
"""

import re
from collections import Counter, defaultdict

from .constants import (
    CHARACTER_BLACKLIST, CHARACTER_CONTEXT_VERBS, NON_NOVEL_TERMS,
    DIALOGUE_SPLIT_PATTERN,
)
from .nlp_utils import ChineseNLP
from .chapter_scene import detect_characters_in_para


TITLE_PREFIX_PATTERN = r'(?:产品经理|项目经理|负责人|公关负责人|法务|运维|工程师|经理|主管|总监|掌门|长老|少主|弟子|师父|师尊|公子|夫人|小姐|姑娘)?'
BAD_NAME_PARTS = (
    "如果", "不是", "就是", "没有", "自动", "脚本", "产品", "法务", "公关",
    "负责", "负责人", "责人", "经理", "运维", "推眼镜", "打断", "看向", "沉默", "低声", "拦住",
    "不耐烦", "不耐", "有人", "翻开", "宗弟",
)
ACTION_CUE_VERBS = (
    "点头|摇头|转身|抬头|低头|回头|站起|起身|皱眉|叹气|沉默|"
    "推了推眼镜|打断他|打断她|看向|望向|盯着|冷笑|苦笑|笑了笑|"
    "立在|翻开|拔出|没有说话|脸色一变|把|拦住他|拦住她"
)


def clean_character_name(name):
    """清洗正则抽出的角色名，去掉职位、动作和粘连虚词"""
    if not name:
        return ""
    name = re.sub(r'^(?:[\u4e00-\u9fff]{2,8})?(?:产品经理|项目经理|公关负责人|负责人|责人|法务|运维|工程师|经理|主管|总监|少主|弟子)', '', name.strip())
    name = re.sub(r'(?:推了推眼镜|打断他|打断她|看向|望向|沉默|点头|摇头|皱眉|叹气|不耐.*)$', '', name)
    return name.strip()


def is_bad_character_name(name):
    if not ChineseNLP._is_plausible_character_name(name):
        return True
    return any(part in name for part in BAD_NAME_PARTS)


def score_character_candidate(name, text, dialogue_count=0):
    """给角色候选打置信度分，降低说明性短语误判为角色的概率"""
    mentions = len(re.findall(re.escape(name), text))
    score = mentions * 1.0 + dialogue_count * 3.0
    evidence = []
    if dialogue_count:
        evidence.append("dialogue_speaker")
    if re.search(re.escape(name) + r'(?:说道|问道|低声道|冷声道|回答|喊道)', text):
        score += 3
        evidence.append("speech_context")
    if re.search(re.escape(name) + r'(?:走|跑|跪|站|握|抬头|低头|回头|点头|摇头|转身|皱眉|看|笑|叹)', text):
        score += 2
        evidence.append("action_context")
    if re.search(r'(?:他|她)[们]?[，、。；：]?' + re.escape(name), text):
        score += 1.5
        evidence.append("pronoun_context")
    if any(term in name for term in NON_NOVEL_TERMS) or is_bad_character_name(name):
        score -= 4
        evidence.append("non_novel_term_penalty")
    if name in CHARACTER_BLACKLIST:
        score -= 6
        evidence.append("blacklist_penalty")
    if mentions <= 1 and not dialogue_count:
        score -= 1
    confidence = max(0.0, min(1.0, score / 10.0))
    return score, confidence, evidence


def extract_characters(text, config=None):
    """提取角色列表"""
    config = config or {}
    character_mode = config.get("character_list", "char_semi_auto")
    manual_names = config.get("character_names") or config.get("manual_characters") or []
    if isinstance(manual_names, str):
        manual_names = [n.strip() for n in re.split(r'[,，、\s]+', manual_names) if n.strip()]

    min_freq = 1 if character_mode == "char_all" else 3
    if character_mode == "char_auto":
        min_freq = 3
    names = ChineseNLP.extract_potential_names(text, min_freq=min_freq)

    verb_pattern = '|'.join(re.escape(v) for v in sorted(CHARACTER_CONTEXT_VERBS, key=len, reverse=True))
    dialogue_name_pattern = re.compile(rf'({TITLE_PREFIX_PATTERN}[\u4e00-\u9fff]{{2,4}}?)(?:{verb_pattern})')
    dialogue_matches = [clean_character_name(d) for d in dialogue_name_pattern.findall(text)]
    dialogue_counter = Counter(d for d in dialogue_matches if d and not is_bad_character_name(d))
    action_name_pattern = re.compile(
        rf'({TITLE_PREFIX_PATTERN}[\u4e00-\u9fff]{{2,4}})(?:{ACTION_CUE_VERBS})[：:，,。]'
    )
    action_matches = [clean_character_name(d) for d in action_name_pattern.findall(text)]
    action_counter = Counter(d for d in action_matches if d and not is_bad_character_name(d))
    subject_action_pattern = re.compile(
        rf'({TITLE_PREFIX_PATTERN}[\u4e00-\u9fff]{{2,4}})(?:{ACTION_CUE_VERBS})'
    )
    subject_action_matches = [clean_character_name(d) for d in subject_action_pattern.findall(text)]
    action_counter.update(d for d in subject_action_matches if d and not is_bad_character_name(d))
    adverb_action_pattern = re.compile(
        rf'({TITLE_PREFIX_PATTERN}[\u4e00-\u9fff]{{2,4}})(?:[\u4e00-\u9fff]{{0,6}}地)?(?:拔出|翻开|立在|注入|缠住)'
    )
    adverb_action_matches = [clean_character_name(d) for d in adverb_action_pattern.findall(text)]
    action_counter.update(d for d in adverb_action_matches if d and not is_bad_character_name(d))

    role_name_pattern = re.compile(
        r'(?:[\u4e00-\u9fff]{2,8}(?:少主|弟子|掌门|长老|负责人))'
        r'([\u4e00-\u9fff]{2,3})(?=[，。:：\s]|不|翻|低|叹|说|问|拔|看|转)'
    )
    action_counter.update(d for d in role_name_pattern.findall(text) if d and not is_bad_character_name(d))

    quoted_speaker_pattern = re.compile(
        rf'{DIALOGUE_SPLIT_PATTERN}\s*({TITLE_PREFIX_PATTERN}[\u4e00-\u9fff]{{1,4}})(?:{verb_pattern})'
    )
    quoted_counter = Counter()
    for match in quoted_speaker_pattern.finditer(text):
        name = clean_character_name(match.group(2))
        if name == "她" or name == "他":
            continue
        if name and not is_bad_character_name(name):
            quoted_counter[name] += 1

    for name, count in (dialogue_counter + action_counter + quoted_counter).items():
        existing = next((c for c in names if c["name"] == name), None)
        if existing:
            if count > 3:
                existing["type"] = "major"
            else:
                existing["type"] = existing.get("type", "minor")
        else:
            char_type = "major" if count > 3 else "minor"
            names.append({"name": name, "mentions": count, "type": char_type})

    for name in manual_names:
        if not ChineseNLP._is_plausible_character_name(name):
            continue
        existing = next((c for c in names if c["name"] == name), None)
        if existing:
            existing["type"] = "major"
            existing["manual"] = True
        else:
            names.append({
                "name": name,
                "mentions": len(re.findall(re.escape(name), text)),
                "type": "major",
                "manual": True,
            })

    scored = []
    for c in names:
        d_count = dialogue_counter.get(c["name"], 0)
        action_count = action_counter.get(c["name"], 0)
        quoted_count = quoted_counter.get(c["name"], 0)
        score, confidence, evidence = score_character_candidate(c["name"], text, d_count)
        if action_count or quoted_count:
            score += action_count * 2 + quoted_count * 2
            confidence = max(confidence, min(1.0, score / 10.0))
            if action_count:
                evidence.append("action_speaker_cue")
            if quoted_count:
                evidence.append("post_dialogue_speaker_cue")
        c["score"] = round(score, 2)
        c["confidence"] = round(confidence, 2)
        c["evidence"] = evidence
        if c.get("manual"):
            c["confidence"] = max(c["confidence"], 0.95)
            c["evidence"] = list(dict.fromkeys(c["evidence"] + ["manual_config"]))
        if confidence >= 0.7 and c.get("mentions", 0) >= 2:
            c["type"] = "major"
        include_threshold = 0.45 if character_mode == "char_all" else 0.65
        if character_mode == "char_manual" and not c.get("manual"):
            continue
        if not is_bad_character_name(c["name"]) and (
            c.get("manual") or confidence >= include_threshold or d_count > 0 or action_count > 0 or quoted_count > 0 or c.get("mentions", 0) >= min_freq
        ):
            scored.append(c)

    gender_names = infer_genders(text, [n["name"] for n in scored])
    for c in scored:
        c["gender"] = gender_names.get(c["name"], "unknown")

    scored.sort(key=lambda x: (-x.get("confidence", 0), -x.get("mentions", 0)))
    if scored and not any(c.get("type") == "major" for c in scored):
        scored[0]["type"] = "major"
    limit = 80 if character_mode == "char_all" else 30
    return scored[:limit]


def infer_genders(text, names):
    """根据文本推断角色性别"""
    genders = {}
    for name in names:
        he_pattern = re.compile(rf'(?:他|她)[们]?[，、。；：]?{re.escape(name)}')
        if he_pattern.search(text):
            context = text[max(0, text.index(name) - 20):text.index(name) + len(name) + 20]
            if '他' in context and '她' not in context:
                genders[name] = "male"
            elif '她' in context and '他' not in context:
                genders[name] = "female"
            else:
                genders[name] = "unknown"

        title_patterns = [
            (r'[他她]\s*叫\s*' + re.escape(name), "unknown"),
            (r'先生', "male"), (r'公子', "male"),
            (r'小姐', "female"), (r'姑娘', "female"),
            (r'夫人', "female"), (r'太太', "female"),
            (r'大娘', "female"), (r'奶奶', "female"),
            (r'老爷', "male"), (r'爷', "male"),
        ]
        for pattern, gender in title_patterns:
            if re.search(pattern, text):
                if name not in genders:
                    genders[name] = gender
                elif genders[name] == "unknown":
                    genders[name] = gender
                break

    for n in names:
        if n not in genders:
            genders[n] = "unknown"

    return genders


def extract_character_relationships(text, characters):
    """基于共现的角色关系提取"""
    names = [c["name"] for c in characters]
    cooccurrence = defaultdict(int)
    sentences = re.split(r'[。！？\n]+', text)

    for sent in sentences:
        present = [n for n in names if n in sent]
        for i, n1 in enumerate(present):
            for n2 in present[i + 1:]:
                if n1 < n2:
                    cooccurrence[(n1, n2)] += 1

    relationships = []
    for (n1, n2), count in cooccurrence.items():
        if count >= 2:
            rel_type = infer_relationship(text, n1, n2)
            relationships.append({
                "source": n1,
                "target": n2,
                "weight": count,
                "type": rel_type,
            })

    relationships.sort(key=lambda x: -x["weight"])
    return relationships[:50]


def infer_relationship(text, n1, n2):
    """推断角色关系类型"""
    search_range = 60

    idx1 = text.find(n1)
    idx2 = text.find(n2)
    if idx1 < 0 or idx2 < 0:
        return "关联"

    start = max(0, min(idx1, idx2) - search_range)
    end = min(len(text), max(idx1, idx2) + len(n1) + len(n2) + search_range)
    context = text[start:end]

    relationship_patterns = [
        (r'(?:兄妹|姐弟|兄弟|姐妹|父[子女]|母[子女]|父子|母女)', "血缘"),
        (r'(?:夫妻|夫妇|配偶|丈夫|妻子|伴侣)', "伴侣"),
        (r'(?:师徒|师父|师傅|弟子|徒弟|师娘|师叔|师伯)', "师徒"),
        (r'(?:恋人|情侣|未婚[夫妻]|心上人|相爱)', "恋人"),
        (r'(?:朋友|好友|挚友|兄弟|姐妹|知己)', "友"),
        (r'(?:仇[人敌]|死敌|对手|对头|宿敌)', "敌对"),
        (r'(?:主仆|仆人|奴婢|奴才|主人|主子|属下|下属|部下)', "主仆"),
        (r'(?:结拜|义兄|义弟|义姐|义妹|义父|义母)', "结义"),
        (r'(?:同学|同门|同窗|同僚|同事)', "同门"),
    ]
    for pattern, rel_type in relationship_patterns:
        if re.search(pattern, context):
            return rel_type
    return "关联"
