"""
episodes.py — 场景分集规划
"""

import math
from collections import defaultdict


def score_scene_drama(scene):
    """给场景打戏剧分，用于高潮/尾钩候选选择"""
    text = " ".join(scene.get("paragraphs", []))
    score = 0
    keyword_weights = [
        (["突然", "骤然", "就在这时", "没想到", "真相", "秘密", "背叛", "揭开"], 3),
        (["攻", "杀", "战", "剑", "刀", "逃", "追", "危机", "危险", "不好"], 2),
        (["愤怒", "恐惧", "震惊", "崩溃", "绝望", "激动", "冷汗", "凝重"], 2),
        (["决定", "发誓", "必须", "从今日起", "绝不", "地图", "信", "令牌"], 1),
    ]
    for words, weight in keyword_weights:
        score += sum(weight for word in words if word in text)
    dialogue_count = text.count("「") + text.count("『") + text.count('"')
    if dialogue_count >= 2:
        score += 1
    return score


def plan_episodes(scenes, config):
    """
    按戏剧结构规划分集。
    确保每集有：钩子 → 冲突/发展 → 高潮 → 尾钩悬念。
    """
    target_episodes = config.get("target_episodes", 8)
    target_pages = config.get("target_pages_per_ep", 10)
    strategy = config.get("splitting_strategy", "split_beat")
    total_scenes = len(scenes)

    if total_scenes == 0:
        return []

    if target_pages and target_pages > 0 and strategy == "split_scene":
        avg_para_count = max(1, sum(s.get("para_count", 1) for s in scenes) // max(1, total_scenes))
        scenes_per_ep_est = max(1, target_pages * 3 // max(1, avg_para_count))
        if scenes_per_ep_est < target_episodes and total_scenes // scenes_per_ep_est > 0:
            target_episodes = min(target_episodes, max(1, total_scenes // scenes_per_ep_est))

    if strategy == "split_chapter":
        return split_by_chapter(scenes, config)
    elif strategy == "split_scene":
        return split_evenly(scenes, target_episodes, scenes_per_group=1)
    elif strategy == "split_cliffhanger":
        return split_with_cliffhanger(scenes, target_episodes)
    else:
        return split_by_dramatic_beat(scenes, target_episodes)


def split_evenly(scenes, target_count, scenes_per_group=None):
    """均匀分配场景到各集"""
    if target_count <= 0:
        target_count = 1
    if scenes_per_group:
        groups = []
        for i in range(0, len(scenes), scenes_per_group):
            group = scenes[i:i + scenes_per_group]
            if group:
                groups.append(group)
        episodes = []
        for i, group in enumerate(groups[:target_count]):
            episodes.append(build_episode(i + 1, group))
        return episodes

    scenes_per_ep = max(1, math.ceil(len(scenes) / target_count))
    episodes = []
    for i in range(0, len(scenes), scenes_per_ep):
        group = scenes[i:i + scenes_per_ep]
        if group:
            episodes.append(build_episode(len(episodes) + 1, group))
    return episodes


def split_by_chapter(scenes, config):
    """按原文章节分集"""
    target = config.get("target_episodes", 8)
    chapters = defaultdict(list)
    for s in scenes:
        ch = s.get("chapter", "未知")
        chapters[ch].append(s)

    chapter_list = list(chapters.values())
    if len(chapter_list) <= target:
        return [build_episode(i + 1, ch) for i, ch in enumerate(chapter_list)]
    else:
        per_ep = max(1, math.ceil(len(chapter_list) / target))
        episodes = []
        for i in range(0, len(chapter_list), per_ep):
            group = []
            for ch in chapter_list[i:i + per_ep]:
                group.extend(ch)
            if group:
                episodes.append(build_episode(len(episodes) + 1, group))
        return episodes


def split_by_dramatic_beat(scenes, target_episodes):
    """按戏剧节拍分集（起承转合）"""
    if target_episodes <= 0:
        target_episodes = 1
    total = len(scenes)
    if total <= target_episodes:
        return [build_episode(i + 1, [s]) for i, s in enumerate(scenes)]

    episodes = []
    segments = distribute_by_beat(total, target_episodes)
    start = 0
    for i, count in enumerate(segments):
        group = scenes[start:start + count]
        if group:
            episodes.append(build_episode(i + 1, group, use_dramatic_structure=True))
        start += count
    return episodes


def distribute_by_beat(total, target):
    """按戏剧节奏分配场景数"""
    if total <= target:
        return [1] * total
    base = total // target
    remainder = total % target
    segments = []
    for i in range(target):
        segments.append(base + (1 if i < remainder else 0))
    return segments


def split_with_cliffhanger(scenes, target_episodes):
    """在高潮处切分，制造悬念"""
    if target_episodes <= 0:
        target_episodes = 1
    if len(scenes) <= target_episodes:
        return [build_episode(i + 1, [s]) for i, s in enumerate(scenes)]

    episodes = []
    start = 0
    remaining_targets = target_episodes
    while start < len(scenes) and remaining_targets > 0:
        remaining_scenes = len(scenes) - start
        if remaining_targets == 1:
            group = scenes[start:]
            episodes.append(build_episode(len(episodes) + 1, group, use_dramatic_structure=True, use_cliffhanger=True))
            break

        ideal = max(1, round(remaining_scenes / remaining_targets))
        low = start + max(1, ideal - 2)
        high = min(len(scenes) - remaining_targets + 1, start + ideal + 2)
        candidates = range(low, max(low, high))
        cut = max(candidates, key=lambda idx: (score_scene_drama(scenes[idx - 1]), -abs((idx - start) - ideal)))
        group = scenes[start:cut]
        if group:
            episodes.append(build_episode(len(episodes) + 1, group, use_dramatic_structure=True, use_cliffhanger=True))
        start = cut
        remaining_targets -= 1
    return episodes


def build_episode(ep_num, scenes, use_dramatic_structure=False, use_cliffhanger=False):
    """构建单集"""
    total = len(scenes)
    episode = {
        "episode": ep_num,
        "scenes": scenes,
        "total_scenes": total,
        "structure": {}
    }

    if use_dramatic_structure and total >= 4:
        beat_size = max(1, total // 4)
        scored = sorted(((score_scene_drama(s), s) for s in scenes), key=lambda item: item[0], reverse=True)
        climax_scene = scored[0][1] if scored and scored[0][0] > 0 else scenes[-2]
        episode["structure"] = {
            "hook": scenes[0]["id"] if total > 0 else None,
            "rising": [s["id"] for s in scenes[1:1 + beat_size]] if total > 1 else [],
            "climax": climax_scene["id"] if total >= 2 else scenes[-1]["id"],
            "cliffhanger": scenes[-1]["id"] if use_cliffhanger else None,
        }
    elif use_cliffhanger and total >= 2:
        episode["structure"] = {
            "hook": scenes[0]["id"],
            "cliffhanger": scenes[-1]["id"],
        }

    return episode
