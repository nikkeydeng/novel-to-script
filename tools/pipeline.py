"""
pipeline.py — 主编排器 + CLI 入口
"""

import os
import re
import sys
import argparse

from .constants import (
    VERSION, DEFAULT_CONFIG, GENRE_PRESETS,
)
from .io_utils import load_json, read_text, load_config
from .nlp_utils import ChineseNLP
from .chapter_scene import extract_chapters, detect_scene_boundaries
from .characters import extract_characters, extract_character_relationships
from .locations import extract_locations, merge_locations
from .episodes import plan_episodes
from .timeline import (
    extract_timeline, build_continuity_report,
    build_character_bible, build_costume_continuity,
    build_art_direction, build_prop_registry,
    build_action_continuity, build_camera_continuity,
    build_makeup_status_report, build_worldbuilding_glossary,
)
from .quality import (
    build_quality_report, build_adaptation_report,
    build_review_files, validate_output, load_output_for_validation,
)
from .output import write_output


def normalize_config(config):
    """将配置 ID 映射为实际数值"""
    config = config.copy()
    scale_episodes = {
        "scale_feature_film": 1,
        "scale_short_drama": 8,
        "scale_series": 20,
        "scale_animation": 12,
    }
    scale = config.get("script_scale", "")
    if scale in scale_episodes and config.get("target_episodes", 8) == DEFAULT_CONFIG.get("target_episodes", 8):
        config["target_episodes"] = scale_episodes[scale]

    length_pages = {
        "ep_len_short": 5,
        "ep_len_medium": 10,
        "ep_len_long": 20,
    }
    length = config.get("episode_length", "")
    if length in length_pages and config.get("target_pages_per_ep", 10) == DEFAULT_CONFIG.get("target_pages_per_ep", 10):
        config["target_pages_per_ep"] = length_pages[length]

    return config


def _scene_relevance_score(scene, main_characters):
    text = " ".join(scene.get("paragraphs", []))
    chars = set(scene.get("characters", []))
    score = sum(3 for name in main_characters if name in chars or name in text)
    score += sum(1 for word in ["突然", "危机", "决定", "必须", "攻", "杀", "战", "秘密", "真相", "地图", "信"] if word in text)
    return score


def filter_mainline_scenes(scenes, characters, max_ratio=0.7):
    """提取主线：保留主要角色、高冲突或强情节信息场景"""
    if len(scenes) <= 3:
        return scenes
    main_chars = [c["name"] for c in characters if c.get("type") == "major"] or [c["name"] for c in characters[:3]]
    scored = [(idx, _scene_relevance_score(scene, main_chars), scene) for idx, scene in enumerate(scenes)]
    keep_count = max(3, int(len(scenes) * max_ratio))
    keep_indexes = {idx for idx, _, _ in sorted(scored, key=lambda x: x[1], reverse=True)[:keep_count]}
    keep_indexes.add(0)
    keep_indexes.add(len(scenes) - 1)
    return [scene for idx, _, scene in scored if idx in keep_indexes]


def convert_novel(novel_text, config):
    """完整小说→剧本转换流程"""
    if not novel_text or not novel_text.strip():
        print("  [错误] 输入文本为空，请检查文件路径和内容")
        return {
            "config": config, "characters": [], "relationships": [],
            "locations": [], "timeline": [], "episodes": [],
            "total_scenes": 0, "total_paragraphs": 0,
        }

    config = normalize_config(config)

    print("  分析小说结构...")
    chapters = extract_chapters(novel_text)
    print(f"  [OK] 识别到 {len(chapters)} 个章节")

    print("  提取角色...")
    characters = extract_characters(novel_text, config)
    print(f"  [OK] 识别到 {len(characters)} 个角色")
    for c in characters[:5]:
        print(f"    - {c['name']} ({c.get('type', 'unknown')})")

    print("  建立角色关系...")
    relationships = extract_character_relationships(novel_text, characters)
    print(f"  [OK] 建立 {len(relationships)} 条关系")

    print("  提取场景地点...")
    locations = extract_locations(novel_text)
    if config.get("location_management") == "loc_merge":
        locations = merge_locations(locations)
    elif config.get("location_management") == "loc_auto":
        locations = merge_locations(locations) if len(locations) > 12 else locations
    elif config.get("location_management") == "loc_flexible":
        locations = locations
    print(f"  [OK] 识别到 {len(locations)} 个场景地点")

    print("  检测场景边界...")
    all_paragraphs = []
    for ch in chapters:
        paras = re.split(r'\n\s*\n', ch["content"])
        for p in paras:
            p = p.strip()
            if p:
                all_paragraphs.append(p)

    chapter_pattern = re.compile(r'^(?:第[一二三四五六七八九十百千\d\s]+(?:章|节|回|卷)|序章|序幕|尾声|楔子|后记|番外)')

    all_scenes = []
    for ch in chapters:
        paras = re.split(r'\n\s*\n', ch["content"])
        paras = [p.strip() for p in paras if p.strip()]
        paras = [p for p in paras if not chapter_pattern.match(p)]
        if paras:
            ch_scenes = detect_scene_boundaries(paras, characters)
            for s in ch_scenes:
                s["chapter"] = ch["title"]
            all_scenes.extend(ch_scenes)

    print(f"  [OK] 检测到 {len(all_scenes)} 个场景")
    if config.get("fidelity") == "fidelity_mainline":
        original_count = len(all_scenes)
        all_scenes = filter_mainline_scenes(all_scenes, characters)
        print(f"  [OK] 主线提取保留 {len(all_scenes)}/{original_count} 个场景")

    print("  规划分集结构...")
    episodes = plan_episodes(all_scenes, config)
    print(f"  [OK] 规划 {len(episodes)} 集")

    print("  提取时间线...")
    timeline = extract_timeline(all_scenes, novel_text)
    print(f"  [OK] 提取 {len(timeline)} 条时间线事件")

    continuity = []
    if config.get("continuity_check", "continuity_basic") != "continuity_none":
        print("  生成连续性检查...")
        continuity = build_continuity_report(episodes, config)
        warning_count = sum(len(item.get("warnings", [])) for item in continuity)
        print(f"  [OK] 连续性记录 {len(continuity)} 条，提示 {warning_count} 条")

    print("  生成角色与美术增强附件...")
    character_bible = [] if config.get("character_bible") == "bible_none" else build_character_bible(characters, novel_text, all_scenes, config)
    costume_continuity = [] if config.get("costume_tracking") == "costume_none" else build_costume_continuity(episodes, character_bible, config)
    art_direction = [] if config.get("art_direction") == "art_none" else build_art_direction(all_scenes, locations, config)
    prop_registry = [] if config.get("prop_tracking") == "props_none" else build_prop_registry(episodes, config)
    action_continuity = [] if config.get("action_continuity") == "action_none" else build_action_continuity(episodes, config)
    camera_continuity = [] if config.get("camera_continuity") == "camera_none" else build_camera_continuity(episodes, config)
    makeup_status = [] if config.get("makeup_status") == "makeup_none" else build_makeup_status_report(episodes, config)
    worldbuilding_glossary = {} if config.get("worldbuilding_glossary") == "world_none" else build_worldbuilding_glossary(novel_text, config)
    print(f"  [OK] 角色圣经 {len(character_bible)} 条，道具 {len(prop_registry)} 条，美术场景 {len(art_direction)} 条")

    result = {
        "config": config,
        "characters": characters,
        "relationships": relationships,
        "locations": locations,
        "timeline": timeline,
        "continuity": continuity,
        "character_bible": character_bible,
        "costume_continuity": costume_continuity,
        "art_direction": art_direction,
        "prop_registry": prop_registry,
        "action_continuity": action_continuity,
        "camera_continuity": camera_continuity,
        "makeup_status": makeup_status,
        "worldbuilding_glossary": worldbuilding_glossary,
        "episodes": episodes,
        "total_scenes": len(all_scenes),
        "total_paragraphs": len(all_paragraphs),
    }
    result["quality_report"] = build_quality_report(result)
    result["adaptation_report"] = {} if config.get("adaptation_report") == "adaptation_none" else build_adaptation_report(result)
    result["review_files"] = {} if config.get("review_exports") == "review_none" else build_review_files(result)

    print("  验证输出质量...")
    issues = validate_output(result)
    for issue in issues:
        level_mark = "[WARN]" if issue["severity"] == "warning" else ("[ERR]" if issue["severity"] == "error" else "[INFO]")
        print(f"    {level_mark} {issue['message']}")

    return result


def run_interactive_setup():
    """5阶段35问交互式配置"""
    print("=" * 60)
    print("  小说转剧本 — 交互式配置")
    print("=" * 60)
    print()

    config = DEFAULT_CONFIG.copy()

    phases = load_json(os.path.join(os.path.dirname(__file__), "..",
                                    "template", "project", "setup_script_conversion.json"))

    for phase in phases.get("phases", []):
        print(f"\n{'─' * 50}")
        print(f"  {phase['label']}")
        print(f"  {phase.get('summary', '')}")
        print(f"{'─' * 50}\n")

        for q in phase.get("questions", []):
            options = q.get("options", [])
            recommended = q.get("recommended_option_id", options[0]["id"] if options else "")
            field = q.get("field", "")
            field_key = field.split(".")[-1] if "." in field else field
            is_multi = q.get("multi_select", False)

            print(f"  {q['label']}")
            for idx, opt in enumerate(options, 1):
                marker = " [推荐]" if opt["id"] == recommended else ""
                print(f"    {idx}. {opt['label']}{marker}")
            print()

            while True:
                try:
                    hint = f"1-{len(options)}"
                    if is_multi:
                        hint = f"{hint}，可多选如 1,3"
                    choice = input(f"  请选择 ({hint}, 默认={recommended}): ").strip()
                    if not choice:
                        selected = recommended
                    elif is_multi:
                        indexes = [int(part.strip()) - 1 for part in choice.split(",") if part.strip()]
                        if indexes and all(0 <= idx < len(options) for idx in indexes):
                            selected = [options[idx]["id"] for idx in indexes]
                        else:
                            print(f"  请输入 1-{len(options)} 范围内的数字，可用逗号分隔")
                            continue
                    else:
                        idx = int(choice) - 1
                        if 0 <= idx < len(options):
                            selected = options[idx]["id"]
                        else:
                            print(f"  请输入 1-{len(options)}")
                            continue
                    break
                except ValueError:
                    print(f"  请输入有效数字")

            config[field_key] = selected
            if isinstance(selected, list):
                labels = [opt["label"] for opt in options if opt["id"] in selected]
                print(f"  → 已选择: {'、'.join(labels)}")
            else:
                print(f"  → 已选择: {options[[o['id'] for o in options].index(selected)]['label']}")
            print()

    print(f"\n{'=' * 50}")
    print("  配置完成！确认如下：")
    print(f"{'=' * 50}")

    summary_fields = [
        ("output_format", "输出格式"),
        ("use_case", "使用场景"),
        ("script_scale", "剧本规模"),
        ("fidelity", "改编忠实度"),
        ("inner_monologue", "心理描写处理"),
        ("dialogue_style", "对白风格"),
        ("ai_prompts", "AI提示词"),
        ("performance_actions", "人物动作增强"),
        ("cultural_style", "文化融合风格"),
        ("music_cues", "音乐与声音"),
        ("prompt_layers", "Prompt分层"),
        ("continuity_check", "连续性检查"),
        ("character_bible", "角色圣经"),
        ("costume_tracking", "服饰系统"),
        ("art_direction", "场景美术"),
        ("prop_tracking", "道具法器"),
        ("worldbuilding_glossary", "世界观术语"),
    ]
    for key, label in summary_fields:
        val = config.get(key, "未设置")
        print(f"  {label}: {val}")

    print()
    confirm = input("  确认以上配置？(Y/n): ").strip().lower()
    if confirm == 'n':
        print("  已取消，请重新运行 --interactive")
        sys.exit(0)

    return config


def get_presets():
    return {
        "quick_ai_video": {
            "description": "快速AI视频生成（推荐默认）",
            "config": {
                "output_format": "format_standard",
                "use_case": "use_ai_video",
                "script_scale": "scale_short_drama",
                "target_episodes": 8,
                "fidelity": "fidelity_medium",
                "inner_monologue": "inner_action",
                "scene_description": "scene_visual",
                "dialogue_style": "dialogue_moderate",
                "ai_prompts": "prompt_full",
                "prompt_layers": "layers_full",
                "performance_actions": "actions_contextual",
                "music_cues": "music_scene",
                "continuity_check": "continuity_basic",
                "auxiliary_files": ["aux_all"],
            }
        },
        "feature_film": {
            "description": "电影剧本改编 (90-120分钟)",
            "config": {
                "output_format": "format_standard",
                "use_case": "use_live_action",
                "script_scale": "scale_feature_film",
                "target_episodes": 1,
                "fidelity": "fidelity_loose",
                "inner_monologue": "inner_voiceover",
                "scene_description": "scene_concise",
                "dialogue_style": "dialogue_original",
                "ai_prompts": "prompt_none",
                "prompt_layers": "layers_compact",
                "performance_actions": "actions_minimal",
                "music_cues": "music_key",
                "continuity_check": "continuity_strict",
                "auxiliary_files": ["aux_none"],
            }
        },
        "storyboard": {
            "description": "分镜脚本",
            "config": {
                "output_format": "format_storyboard",
                "use_case": "use_animation",
                "script_scale": "scale_short_drama",
                "target_episodes": 8,
                "fidelity": "fidelity_medium",
                "inner_monologue": "inner_action",
                "scene_description": "scene_visual",
                "camera_notes": "camera_all",
                "ai_prompts": "prompt_full",
                "prompt_layers": "layers_visual",
                "performance_actions": "actions_contextual",
                "music_cues": "music_scene",
                "continuity_check": "continuity_basic",
                "auxiliary_files": ["aux_all"],
            }
        },
        "audio_drama": {
            "description": "广播剧/有声剧",
            "config": {
                "output_format": "format_play",
                "use_case": "use_audio_drama",
                "script_scale": "scale_short_drama",
                "target_episodes": 8,
                "fidelity": "fidelity_high",
                "inner_monologue": "inner_voiceover",
                "dialogue_style": "dialogue_moderate",
                "scene_description": "scene_concise",
                "ai_prompts": "prompt_none",
                "prompt_layers": "layers_compact",
                "performance_actions": "actions_minimal",
                "music_cues": "music_scene",
                "continuity_check": "continuity_basic",
            }
        }
    }


def list_configs():
    print("可用的预设配置：\n")
    for name, info in get_presets().items():
        print(f"  {name}: {info['description']}")
        for k, v in info['config'].items():
            print(f"    {k}: {v}")
        print()

    print("可用的体裁预设：\n")
    for name, info in GENRE_PRESETS.items():
        print(f"  {name}: {info['description']}")
        for k, v in info['config'].items():
            print(f"    {k}: {v}")
        print()


def glob_scripts(output_dir):
    """查找输出目录中的剧本文件"""
    script_dir = os.path.join(output_dir, "script")
    if os.path.isdir(script_dir):
        return sorted(os.listdir(script_dir))
    return []


def main():
    parser = argparse.ArgumentParser(
        description="小说转剧本工具 v2.0 — 支持交互式配置、多格式输出、AI增强",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
预设配置:
  quick_ai_video    快速AI视频生成（推荐）
  feature_film      电影剧本改编

体裁预设:
  xianxia           仙侠/修真
  wuxia             武侠
  romance           言情/都市
  horror            悬疑/恐怖
  modern            现代/都市生活
  animation         动画/动漫

示例:
  %(prog)s -i novel.txt -o ./output --interactive
  %(prog)s -i novel.txt -o ./output --preset quick_ai_video
  %(prog)s -i novel.txt -o ./output --genre xianxia
        """
    )
    parser.add_argument('--input', '-i', help='输入小说文件路径')
    parser.add_argument('--output', '-o', default='./script_output', help='输出目录')
    parser.add_argument('--config', '-c', help='配置文件路径')
    parser.add_argument('--interactive', '-m', action='store_true', help='交互式配置模式')
    parser.add_argument('--quick', action='store_true', help='使用快速默认配置')
    parser.add_argument('--preset', help='使用预设配置名称')
    parser.add_argument('--genre', help='使用体裁预设')
    parser.add_argument('--validate', action='store_true', help='仅验证输出目录')
    parser.add_argument('--list-configs', action='store_true', help='列出可用预设')
    parser.add_argument('--version', action='store_true', help='显示版本号')

    args = parser.parse_args()

    if args.version:
        print(f"novel-to-script v{VERSION}")
        return

    if args.list_configs:
        list_configs()
        return

    if args.validate:
        if os.path.isdir(args.output):
            result = load_output_for_validation(args.output)
            issues = validate_output(result)
            for issue in issues:
                print(f"[{issue['severity']}] {issue['message']}")
            return
        else:
            print(f"未找到输出目录: {args.output}")
            return

    config = DEFAULT_CONFIG.copy()
    interactive_config = None

    if not args.input:
        if args.interactive:
            interactive_config = run_interactive_setup()
            args.input = input("请输入小说文件路径: ").strip()
            if not args.input:
                parser.print_help()
                return
        else:
            parser.print_help()
            print("\n错误: 请指定输入文件 (--input) 或使用 --interactive 交互模式")
            return

    if args.interactive:
        config = interactive_config or run_interactive_setup()

    if args.genre:
        genre_config = GENRE_PRESETS.get(args.genre)
        if genre_config:
            print(f"应用体裁预设: {genre_config['description']}")
            config.update(genre_config["config"])
            config["genre"] = args.genre
        else:
            print(f"错误: 未知体裁 '{args.genre}'，可用体裁: {', '.join(GENRE_PRESETS.keys())}")
            return

    if args.preset:
        presets = get_presets()
        if args.preset in presets:
            print(f"应用预设: {presets[args.preset]['description']}")
            config.update(presets[args.preset]["config"])
        else:
            print(f"错误: 未知预设 '{args.preset}'")
            list_configs()
            return

    if args.config:
        user_config = load_json(args.config)
        config.update(user_config)

    if args.quick:
        config.update({
            "output_format": "format_standard",
            "use_case": "use_ai_video",
            "inner_monologue": "inner_action",
            "ai_prompts": "prompt_full",
            "prompt_layers": "layers_full",
            "performance_actions": "actions_contextual",
            "music_cues": "music_scene",
            "continuity_check": "continuity_basic",
            "auxiliary_files": ["aux_all"],
        })

    print(f"\n读取小说: {args.input}")
    novel_text = read_text(args.input)
    print(f"  [OK] 共 {len(novel_text)} 字符")

    result = convert_novel(novel_text, config)

    print(f"\n生成剧本 ({len(result['episodes'])} 集)...")
    write_output(result, args.output)

    print(f"\n{'=' * 40}")
    print("  全部完成！")
    print(f"{'=' * 40}")


if __name__ == '__main__':
    main()
