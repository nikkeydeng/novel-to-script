"""
novel_to_script.py 测试套件
"""

import unittest
import json
import os
import tempfile
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import *

ROOT_DIR = Path(__file__).resolve().parents[1]


SAMPLE_NOVEL = """第一章 初入宗门

清晨。云雾缭绕的青云山脚下，一个少年背着行囊，仰望着山顶若隐若现的宫殿。

"就是这里了。"林轩喃喃自语，握紧了拳头。

山门前站着两个青衣弟子，看到林轩走近，其中一人问道："来者何人？"

"弟子林轩，前来拜师。"

另一个弟子打量了他几眼，说道："掌门已经在等了，随我来。"

林轩跟着那名弟子穿过长长的石阶，来到一座宏伟的大殿前。殿内，一个白发老者端坐在太师椅上，目光如炬。

"你就是林轩？"掌门问道。

"弟子正是。"

"好，从今日起，你就是青云门第一百零八代弟子。"

林轩心中一阵激动，跪下行礼。

就在这时，殿外突然传来一阵喧哗。一个弟子跌跌撞撞地跑进来："掌门！不好了！魔教的人攻上山来了！"

掌门站起身来，面色凝重："来得好。通知所有弟子，列阵迎敌！"

林轩感到胸口一紧，手心沁出冷汗。他知道，真正的考验，从此刻才刚刚开始。
"""


class TestChineseNLP(unittest.TestCase):
    def test_extract_potential_names(self):
        names = ChineseNLP.extract_potential_names(SAMPLE_NOVEL, min_freq=1)
        name_set = {n["name"] for n in names}
        self.assertIn("林轩", name_set)
        self.assertIn("掌门", name_set)

    def test_extract_speaker(self):
        speaker = ChineseNLP.extract_speaker("林轩说道")
        self.assertEqual(speaker, "林轩")
        speaker = ChineseNLP.extract_speaker("掌门问道")
        self.assertEqual(speaker, "掌门")
        speaker = ChineseNLP.extract_speaker_with_known_names("顾行舟点头：", {"顾行舟", "阿宁"})
        self.assertEqual(speaker, "顾行舟")

    def test_detect_emotion_words(self):
        emotions = ChineseNLP.detect_emotion_words("他感到一阵愤怒和恐惧")
        self.assertIn("愤怒", emotions)
        self.assertIn("恐惧", emotions)

    def test_segment(self):
        words = ChineseNLP.segment("林轩前来拜师")
        self.assertTrue(len(words) > 0)


class TestChapterExtraction(unittest.TestCase):
    def test_extract_chapters(self):
        chapters = extract_chapters(SAMPLE_NOVEL)
        self.assertEqual(len(chapters), 1)
        self.assertEqual(chapters[0]["title"], "第一章 初入宗门")

    def test_no_chapter_markers(self):
        chapters = extract_chapters("这是一段没有章节标记的文字。")
        self.assertEqual(len(chapters), 1)
        self.assertEqual(chapters[0]["title"], "全文")

    def test_multi_chapter(self):
        text = "第一章 开始\n内容一\n第二章 继续\n内容二\n第三章 结束\n内容三"
        chapters = extract_chapters(text)
        self.assertEqual(len(chapters), 3)


class TestSceneDetection(unittest.TestCase):
    def test_detect_scene_boundaries(self):
        text = SAMPLE_NOVEL
        paras = [p.strip() for p in re.split(r'\n\s*\n', text) if p.strip()]
        chars = ChineseNLP.extract_potential_names(text, min_freq=1)
        scenes = detect_scene_boundaries(paras, chars)
        self.assertTrue(len(scenes) >= 1)

    def test_detect_location(self):
        loc = detect_location("云雾缭绕的青云山脚下")
        self.assertTrue(loc is None or isinstance(loc, str))

    def test_detect_time(self):
        time = detect_time("清晨")
        self.assertEqual(time, "清晨")
        time = detect_time("黄昏时分")
        self.assertEqual(time, "黄昏")

    def test_classify_int_ext(self):
        indoor = classify_int_ext("大殿")
        self.assertEqual(indoor, "INT.")
        outdoor = classify_int_ext("山脚")
        self.assertEqual(outdoor, "EXT.")


class TestCharacterExtraction(unittest.TestCase):
    def test_extract_characters(self):
        chars = extract_characters(SAMPLE_NOVEL)
        names = [c["name"] for c in chars]
        self.assertIn("林轩", names)

    def test_manual_character_list(self):
        chars = extract_characters(
            "阿宁推开门。顾行舟点头。",
            {"character_list": "char_manual", "character_names": ["顾行舟"]},
        )
        names = [c["name"] for c in chars]
        self.assertEqual(names, ["顾行舟"])

    def test_extract_relationships(self):
        chars = extract_characters(SAMPLE_NOVEL)
        rels = extract_character_relationships(SAMPLE_NOVEL, chars)
        self.assertIsInstance(rels, list)

    def test_character_confidence_filters_non_novel_terms(self):
        chars = extract_characters("角色圣经用于输出配置。林轩说道：\"我回来了。\"林轩握紧飞剑。")
        names = [c["name"] for c in chars]
        self.assertIn("林轩", names)
        self.assertNotIn("角色圣经", names)
        self.assertTrue(all("confidence" in c for c in chars))

    def test_modern_title_names_are_cleaned(self):
        text = (
            '产品经理陈屿推了推眼镜："我批准的。"\n'
            '法务韩悦打断他："自动脚本不会自己跳过审核。"\n'
            '公关负责人许曼叹气："用户要的是解释。"'
        )
        chars = extract_characters(text, {"character_list": "char_all"})
        names = {c["name"] for c in chars}
        self.assertIn("陈屿", names)
        self.assertIn("韩悦", names)
        self.assertIn("许曼", names)
        self.assertNotIn("了推眼镜", names)
        self.assertNotIn("责人许曼", names)
        self.assertNotIn("如果我", names)


class TestLocationExtraction(unittest.TestCase):
    def test_extract_locations(self):
        locs = extract_locations(SAMPLE_NOVEL)
        self.assertTrue(len(locs) >= 1)

    def test_merge_locations(self):
        locs = [{"name": "青云山", "type": "EXT.", "indoor": False, "scenes": 0}]
        merged = merge_locations(locs)
        self.assertEqual(len(merged), 1)

    def test_location_confidence(self):
        locs = extract_locations("林轩来到青云山门前。配置模板用于说明字段。")
        names = [l["name"] for l in locs]
        self.assertTrue(any("山门" in name or "青云山" in name for name in names))
        self.assertTrue(all("confidence" in l for l in locs))

    def test_location_filters_people_and_departments(self):
        self.assertEqual(detect_location("夜雨落在青云山门前。林轩穿着青色长袍。"), "山门")
        self.assertEqual(detect_location("周一早晨，星河科技十八楼会议室。产品、法务和公关坐满两侧。"), "会议室")
        names = [l["name"] for l in extract_locations("产品、法务和公关坐满会议室。")]
        self.assertIn("会议室", names)
        self.assertNotIn("公关", names)


class TestInnerMonologueConversion(unittest.TestCase):
    def test_inner_action(self):
        config = {"inner_monologue": "inner_action"}
        result = convert_inner_monologue("他感到一阵恐惧，手心沁出冷汗。", config)
        self.assertNotEqual(result, "他感到一阵恐惧，手心沁出冷汗。")

    def test_inner_voiceover(self):
        config = {"inner_monologue": "inner_voiceover"}
        result = convert_inner_monologue("他心想，这下麻烦了。", config)
        self.assertIn("内心独白", result)

    def test_pain_conversion(self):
        result = convert_inner_monologue("他感到一阵剧痛。", {"inner_monologue": "inner_action"})
        self.assertTrue(len(result) > 0)


class TestDialogueProcessing(unittest.TestCase):
    def test_process_dialogue(self):
        config = {"dialogue_style": "dialogue_moderate"}
        result = process_dialogue_paragraph('林轩说道："你来做什么"', config)
        self.assertTrue(len(result) > 0)

    def test_speaker_extraction(self):
        config = {"dialogue_style": "dialogue_original"}
        result = process_dialogue_paragraph('掌门问道："你就是林轩？"', config)
        self.assertIn("掌门", result)

    def test_known_speaker_before_colon_action(self):
        config = DEFAULT_CONFIG.copy()
        result = process_dialogue_paragraph(
            '顾行舟点头："我要找一张旧地图。"',
            config,
            [{"name": "顾行舟"}, {"name": "阿宁"}],
        )
        self.assertIn("顾行舟", result)
        self.assertNotIn("行舟点头", result)

    def test_bilingual_dialogue_marks_english_cue(self):
        result = process_dialogue_paragraph(
            '林轩说道："为何如此？"',
            {"language_style": "lang_bilingual", "dialogue_style": "dialogue_original"},
        )
        self.assertIn("[EN cue pending]", result)

    def test_modern_dialogue_speakers_from_titles(self):
        chars = [
            {"name": "林乔", "gender": "female"},
            {"name": "陈屿", "gender": "male"},
            {"name": "韩悦", "gender": "female"},
            {"name": "许曼", "gender": "female"},
        ]
        result = process_dialogue_paragraph('产品经理陈屿推了推眼镜："我批准的。"', DEFAULT_CONFIG, chars)
        self.assertIn("陈屿", result)
        self.assertNotIn("了推眼镜", result)
        result = process_dialogue_paragraph('法务韩悦打断他："自动脚本不会自己跳过审核。"', DEFAULT_CONFIG, chars)
        self.assertIn("韩悦", result)
        self.assertNotIn("悦打断他", result)
        config = DEFAULT_CONFIG.copy()
        config["_speaker_hint"] = "林乔"
        result = process_dialogue_paragraph('"昨晚的更新是谁批准的？"她问。', config, chars)
        self.assertIn("林乔", result)


class TestEpisodePlanning(unittest.TestCase):
    def test_plan_episodes_beat(self):
        scenes = [
            {"id": "s1", "location": "山", "time": "晨", "paragraphs": ["a"]},
            {"id": "s2", "location": "殿", "time": "日", "paragraphs": ["b"]},
            {"id": "s3", "location": "山", "time": "夜", "paragraphs": ["c"]},
            {"id": "s4", "location": "殿", "time": "晨", "paragraphs": ["d"]},
            {"id": "s5", "location": "谷", "time": "日", "paragraphs": ["e"]},
            {"id": "s6", "location": "殿", "time": "夜", "paragraphs": ["f"]},
        ]
        config = {"target_episodes": 3, "splitting_strategy": "split_beat"}
        episodes = plan_episodes(scenes, config)
        self.assertEqual(len(episodes), 3)

    def test_plan_episodes_even(self):
        scenes = [{"id": f"s{i}", "paragraphs": ["x"]} for i in range(10)]
        config = {"target_episodes": 5, "splitting_strategy": "split_scene"}
        episodes = plan_episodes(scenes, config)
        self.assertTrue(len(episodes) <= 5)

    def test_cliffhanger_prefers_high_drama_scene(self):
        scenes = [
            {"id": "s1", "location": "山", "time": "晨", "paragraphs": ["平静赶路。"]},
            {"id": "s2", "location": "山", "time": "晨", "paragraphs": ["突然敌人攻上山门，众人震惊。"]},
            {"id": "s3", "location": "殿", "time": "晨", "paragraphs": ["短暂整理。"]},
            {"id": "s4", "location": "殿", "time": "夜", "paragraphs": ["发现秘密地图。"]},
            {"id": "s5", "location": "路", "time": "夜", "paragraphs": ["继续前行。"]},
            {"id": "s6", "location": "谷", "time": "夜", "paragraphs": ["新的危机出现。"]},
        ]
        episodes = split_with_cliffhanger(scenes, 3)
        self.assertEqual(episodes[0]["structure"]["cliffhanger"], "s2")


class TestScriptFormatting(unittest.TestCase):
    def setUp(self):
        self.config = DEFAULT_CONFIG.copy()
        self.episode = {
            "episode": 1,
            "scenes": [
                {"id": "s001", "location": "大殿", "time": "清晨",
                 "paragraphs": ["掌门端坐在太师椅上。", "\"你来了。\"掌门说道。"]},
                {"id": "s002", "location": "山脚", "time": "黄昏",
                 "paragraphs": ["林轩沿着石阶往下走。"]}
            ],
            "structure": {"hook": "s001", "cliffhanger": "s002"}
        }

    def test_format_standard(self):
        result = format_standard_script(self.episode, self.config)
        self.assertIn("第1集", result)
        self.assertIn("场景001", result)
        self.assertIn("场景002", result)
        # 默认 genre=xianxia，转场为"镜头转换：云海翻涌"；非 xianxia 才为"切至"
        self.assertTrue("镜头转换" in result or "切至" in result)

    def test_format_storyboard(self):
        result = format_storyboard_script(self.episode, self.config)
        self.assertIn("分镜脚本", result)
        self.assertIn("[001]", result)

    def test_format_play(self):
        result = format_play_script(self.episode, self.config)
        self.assertIn("对话剧本", result)
        self.assertIn("【大殿 — 清晨】", result)


class TestTimeline(unittest.TestCase):
    def test_extract_timeline(self):
        scenes = [
            {"id": "s001", "location": "青云山", "time": "清晨",
             "paragraphs": ["林轩来到山脚下。", "清晨的雾气还未散去。"], "characters": ["林轩"]},
        ]
        timeline = extract_timeline(scenes, SAMPLE_NOVEL)
        self.assertEqual(len(timeline), 1)
        self.assertEqual(timeline[0]["time_of_day"], "清晨")


class TestAIPrompt(unittest.TestCase):
    def test_generate_prompt(self):
        config = DEFAULT_CONFIG.copy()
        scene = {
            "id": "s001",
            "location": "大殿",
            "time": "夜",
            "paragraphs": ["昏暗的烛光下，掌门面色凝重地看着林轩。"]
        }
        prompt = generate_scene_prompt(scene, config)
        self.assertEqual(prompt["scene_id"], "s001")
        self.assertEqual(prompt["location"], "大殿")
        self.assertTrue(len(prompt["atmosphere"]) > 0)

    def test_prompt_lighting_detection(self):
        config = DEFAULT_CONFIG.copy()
        scene = {
            "id": "s002",
            "location": "地宫",
            "time": "夜",
            "paragraphs": ["四周一片漆黑，只有微弱的荧光从墙壁上渗出。"]
        }
        prompt = generate_scene_prompt(scene, config)
        self.assertIn("lighting", prompt)

    def test_layered_prompt_enhancements(self):
        config = DEFAULT_CONFIG.copy()
        config.update({
            "cultural_style": "culture_oriental_fantasy",
            "music_cues": "music_scene",
            "prompt_layers": "layers_full",
        })
        scene = {
            "id": "s003",
            "location": "山门",
            "time": "夜",
            "paragraphs": ["魔教攻上山门，林轩心中一紧，握紧飞剑。雷声轰鸣。"],
        }
        prompt = generate_scene_prompt(scene, config)
        self.assertIn("prompt_layers", prompt)
        self.assertIn("sound_prompt", prompt["prompt_layers"])
        self.assertEqual(prompt["cultural_style"]["id"], "culture_oriental_fantasy")
        self.assertTrue(len(prompt["performance_beats"]) > 0)
        self.assertIn("music_cue", prompt)
        self.assertIn("飞剑", prompt["props_costume"]["props"])
        self.assertIn("costume_prompt", prompt)
        self.assertIn("character_consistency_prompt", prompt)
        self.assertIn("art_direction_prompt", prompt)
        self.assertIn("worldbuilding_terms", prompt)


class TestAIDirectingEnhancements(unittest.TestCase):
    def test_performance_beats(self):
        beats = detect_performance_beats("他感到恐惧，手心沁出冷汗。", DEFAULT_CONFIG)
        self.assertTrue(any(b["beat"] == "恐惧" for b in beats))

    def test_music_cue(self):
        cue = detect_music_cue("魔教攻上山来，雷声轰鸣，众人拔剑迎敌。", DEFAULT_CONFIG)
        self.assertIn("bgm_mood", cue)
        self.assertTrue(len(cue["instrumentation"]) > 0)

    def test_continuity_report(self):
        episodes = [{
            "episode": 1,
            "scenes": [
                {"id": "s1", "location": "山门", "time": "夜", "characters": ["林轩"], "paragraphs": ["林轩握紧飞剑。"]},
                {"id": "s2", "location": "大殿", "time": "夜", "characters": ["林轩"], "paragraphs": ["林轩来到大殿。"]},
            ],
        }]
        report = build_continuity_report(episodes, DEFAULT_CONFIG)
        self.assertEqual(len(report), 2)
        self.assertTrue(any("上一场" in note for note in report[1]["continuity_notes"]))

    def test_character_bible_and_design_assets(self):
        chars = [{"name": "林轩", "type": "major", "mentions": 5, "gender": "male"}]
        scenes = [
            {"id": "s1", "location": "山门", "time": "夜", "characters": ["林轩"],
             "paragraphs": ["林轩穿着青色长袍，握紧飞剑，雷声轰鸣。"]},
        ]
        episodes = [{"episode": 1, "scenes": scenes}]
        bible = build_character_bible(chars, SAMPLE_NOVEL, scenes, DEFAULT_CONFIG)
        self.assertEqual(bible[0]["name"], "林轩")
        self.assertIn("dialogue_voice", bible[0])

        costume = build_costume_continuity(episodes, bible, DEFAULT_CONFIG)
        self.assertTrue(len(costume) > 0)
        self.assertIn("costume", costume[0])

        art = build_art_direction(scenes, [{"name": "山门", "type": "EXT"}], DEFAULT_CONFIG)
        self.assertEqual(art[0]["location"], "山门")
        self.assertIn("art_direction_prompt", art[0])

        props = build_prop_registry(episodes, DEFAULT_CONFIG)
        self.assertTrue(any(p["name"] == "飞剑" for p in props))

        action = build_action_continuity(episodes, DEFAULT_CONFIG)
        camera = build_camera_continuity(episodes, DEFAULT_CONFIG)
        self.assertEqual(action[0]["scene_id"], "s1")
        self.assertEqual(camera[0]["scene_id"], "s1")

        glossary = build_worldbuilding_glossary(SAMPLE_NOVEL, DEFAULT_CONFIG)
        self.assertIn("sects", glossary)

    def test_minimal_character_bible_and_worldbuilding(self):
        chars = [{"name": "林轩", "type": "major", "mentions": 5, "gender": "male"}]
        bible = build_character_bible(chars, SAMPLE_NOVEL, [], {"character_bible": "bible_minimal"})
        self.assertIn("appearance", bible[0])
        self.assertNotIn("signature_actions", bible[0])

        text = "青云门青云门青云门掌门弟子灵剑阵盘青云山洗剑池试炼殿藏经阁"
        glossary = build_worldbuilding_glossary(text, {"worldbuilding_glossary": "world_minimal"})
        self.assertLessEqual(len(glossary["places"]), 8)

    def test_quality_report(self):
        config = DEFAULT_CONFIG.copy()
        config.update({"target_episodes": 1})
        result = convert_novel(SAMPLE_NOVEL, config)
        report = build_quality_report(result)
        self.assertIn(report["status"], {"pass", "needs_review", "fail"})
        self.assertEqual(report["validation_level"], "normal")
        self.assertIn("overall_score", report)
        self.assertIn("thresholds", report)
        self.assertIn("character_confidence", report["scores"])
        self.assertIn("gate_failures", report)
        self.assertIn("review_items", report)
        self.assertIn("risks", report)

    def test_quality_report_flags_suspicious_names(self):
        result = {
            "config": DEFAULT_CONFIG.copy(),
            "characters": [{"name": "了推眼镜", "type": "major", "confidence": 0.9}],
            "locations": [{"name": "。林轩", "confidence": 0.9}],
            "episodes": [{"episode": 1, "scenes": [{"id": "s1", "location": "。林轩", "characters": ["了推眼镜"], "paragraphs": ["x"]}]}],
            "continuity": [],
        }
        report = build_quality_report(result)
        self.assertEqual(report["status"], "needs_review")
        self.assertTrue(any("异常角色名" in item for item in report["review_items"]))
        self.assertTrue(any("异常地点名" in item for item in report["review_items"]))

    def test_quality_thresholds_by_validation_level(self):
        normal = get_quality_thresholds("normal")
        strict = get_quality_thresholds("strict")
        self.assertGreater(strict["pass_score"], normal["pass_score"])
        self.assertGreater(strict["min_character_confidence"], normal["min_character_confidence"])

        poor_result = {
            "config": DEFAULT_CONFIG.copy(),
            "characters": [],
            "locations": [],
            "episodes": [],
            "continuity": [],
        }
        report = build_quality_report(poor_result)
        self.assertEqual(report["status"], "fail")
        self.assertTrue(report["gate_failures"])

    def test_adaptation_report_and_review_files(self):
        config = DEFAULT_CONFIG.copy()
        config.update({"target_episodes": 1})
        result = convert_novel(SAMPLE_NOVEL, config)

        adaptation = build_adaptation_report(result)
        self.assertIn("adaptation_score", adaptation)
        self.assertIn("conflict_progression", adaptation)
        self.assertIn("recommendations", adaptation)

        review_files = build_review_files(result)
        self.assertIn("characters", review_files)
        self.assertIn("locations", review_files)
        self.assertTrue(review_files["characters"]["items"])
        self.assertIn("suggested_action", review_files["characters"]["items"][0])


class TestValidation(unittest.TestCase):
    def test_validate_empty(self):
        result = {"config": DEFAULT_CONFIG, "characters": [], "episodes": [], "locations": []}
        issues = validate_output(result)
        self.assertTrue(len(issues) > 0)

    def test_validate_ok(self):
        result = {
            "config": DEFAULT_CONFIG,
            "characters": [{"name": "林轩", "type": "major"}],
            "episodes": [{"episode": 1, "scenes": [{"id": "s1", "paragraphs": ["a"]}]}],
            "locations": [{"name": "大殿", "indoor": True}],
        }
        issues = validate_output(result)
        ok = all(i["severity"] not in ("error", "warning") for i in issues)
        self.assertTrue(ok)


class TestOralize(unittest.TestCase):
    def test_oralize_moderate(self):
        result = oralize_moderate("此事为何？")
        self.assertIn("这件事", result)
        self.assertIn("为什么", result)

    def test_oralize_full(self):
        result = oralize_full("你莫要惊慌，此事颇为简单。")
        self.assertIn("别", result)
        self.assertIn("挺", result)


class TestIntegration(unittest.TestCase):
    def test_full_conversion(self):
        config = DEFAULT_CONFIG.copy()
        config.update({
            "target_episodes": 2,
            "inner_monologue": "inner_action",
            "output_format": "format_standard",
            "ai_prompts": "prompt_full",
        })
        result = convert_novel(SAMPLE_NOVEL, config)
        self.assertIn("characters", result)
        self.assertIn("episodes", result)
        self.assertIn("locations", result)
        self.assertIn("timeline", result)
        self.assertIn("relationships", result)
        self.assertTrue(len(result["episodes"]) > 0)
        self.assertTrue(len(result["characters"]) > 0)

    def test_output_writing(self):
        config = DEFAULT_CONFIG.copy()
        config.update({
            "target_episodes": 1,
            "ai_prompts": "prompt_full",
            "output_format": "format_standard",
        })
        result = convert_novel(SAMPLE_NOVEL, config)
        with tempfile.TemporaryDirectory() as tmpdir:
            write_output(result, tmpdir)
            self.assertTrue(os.path.exists(os.path.join(tmpdir, "script")))
            self.assertTrue(os.path.exists(os.path.join(tmpdir, "prompts")))
            self.assertTrue(os.path.exists(os.path.join(tmpdir, "characters.json")))
            self.assertTrue(os.path.exists(os.path.join(tmpdir, "locations.json")))
            self.assertTrue(os.path.exists(os.path.join(tmpdir, "timeline.json")))
            self.assertTrue(os.path.exists(os.path.join(tmpdir, "continuity.json")))
            self.assertTrue(os.path.exists(os.path.join(tmpdir, "character_bible.json")))
            self.assertTrue(os.path.exists(os.path.join(tmpdir, "costume_continuity.json")))
            self.assertTrue(os.path.exists(os.path.join(tmpdir, "art_direction.json")))
            self.assertTrue(os.path.exists(os.path.join(tmpdir, "prop_registry.json")))
            self.assertTrue(os.path.exists(os.path.join(tmpdir, "worldbuilding_glossary.json")))
            self.assertTrue(os.path.exists(os.path.join(tmpdir, "conversion_summary.json")))
            self.assertTrue(os.path.exists(os.path.join(tmpdir, "quality_report.json")))
            self.assertTrue(os.path.exists(os.path.join(tmpdir, "adaptation_report.json")))
            self.assertTrue(os.path.exists(os.path.join(tmpdir, "review", "characters_review.json")))
            self.assertTrue(os.path.exists(os.path.join(tmpdir, "review", "locations_review.json")))
            script_files = os.listdir(os.path.join(tmpdir, "script"))
            self.assertTrue(len(script_files) > 0)

            loaded = load_output_for_validation(tmpdir)
            self.assertTrue(len(loaded["episodes"]) > 0)
            self.assertTrue(len(loaded["characters"]) > 0)
            self.assertTrue(len(loaded["prompts"]) > 0)
            self.assertTrue(len(loaded["continuity"]) > 0)
            self.assertTrue(len(loaded["character_bible"]) > 0)
            self.assertTrue(len(loaded["art_direction"]) > 0)
            self.assertIn("counts", loaded["summary"])
            self.assertIn("overall_score", loaded["quality_report"])
            self.assertIn("adaptation_score", loaded["adaptation_report"])
            self.assertIn("characters", loaded["review_files"])
            self.assertIn("locations", loaded["review_files"])

            issues = validate_output(loaded)
            self.assertFalse(any("未读取到 Prompt" in i["message"] for i in issues))

    def test_prompt_none_does_not_write_prompt_dir(self):
        config = DEFAULT_CONFIG.copy()
        config.update({
            "target_episodes": 1,
            "ai_prompts": "prompt_none",
            "output_format": "format_standard",
        })
        result = convert_novel(SAMPLE_NOVEL, config)
        self.assertEqual(result["quality_report"]["scores"]["prompt_layer_coverage"], 1)
        with tempfile.TemporaryDirectory() as tmpdir:
            write_output(result, tmpdir)
            self.assertFalse(os.path.exists(os.path.join(tmpdir, "prompts")))


class TestGenrePresets(unittest.TestCase):
    def test_xianxia(self):
        self.assertIn("xianxia", GENRE_PRESETS)
        self.assertEqual(GENRE_PRESETS["xianxia"]["description"], "仙侠/修真")

    def test_genre_config_merge(self):
        config = DEFAULT_CONFIG.copy()
        config.update(GENRE_PRESETS["horror"]["config"])
        self.assertEqual(config["camera_notes"], "camera_all")
        self.assertEqual(config["atmosphere_handling"], "atmos_note")


class TestPresets(unittest.TestCase):
    def test_presets_exist(self):
        presets = get_presets()
        self.assertIn("quick_ai_video", presets)
        self.assertIn("feature_film", presets)
        self.assertIn("storyboard", presets)
        self.assertIn("audio_drama", presets)

    def test_presets_include_ai_directing_defaults(self):
        presets = get_presets()
        quick = presets["quick_ai_video"]["config"]
        self.assertEqual(quick["prompt_layers"], "layers_full")
        self.assertEqual(quick["performance_actions"], "actions_contextual")
        self.assertEqual(quick["continuity_check"], "continuity_basic")


class TestFixturesIntegration(unittest.TestCase):
    def test_realistic_fixtures_convert(self):
        fixture_names = [
            "sample_xianxia.txt",
            "sample_modern.txt",
            "sample_dialogue_heavy.txt",
            "sample_multi_chapter.txt",
            "sample_ensemble_cast.txt",
            "sample_first_person.txt",
            "sample_no_chapter_longform.txt",
            "sample_classic_titles.txt",
            "sample_modern_dialogue_dense.txt",
            "sample_fantasy_terms.txt",
        ]
        for fixture_name in fixture_names:
            text = (ROOT_DIR / "fixtures" / fixture_name).read_text(encoding="utf-8")
            config = DEFAULT_CONFIG.copy()
            config.update({"target_episodes": 2, "ai_prompts": "prompt_full"})
            result = convert_novel(text, config)
            self.assertTrue(len(result["episodes"]) > 0, fixture_name)
            self.assertTrue(len(result["characters"]) > 0, fixture_name)
            self.assertIn("quality_report", result)
            self.assertIn("adaptation_report", result)
            self.assertIn("review_files", result)
            self.assertGreaterEqual(result["quality_report"]["overall_score"], 0)
            self.assertIn(result["quality_report"]["status"], {"pass", "needs_review", "fail"})
            self.assertGreaterEqual(result["adaptation_report"]["adaptation_score"], 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
