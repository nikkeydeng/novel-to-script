# 输出契约参考

## 场景标题格式

```text
INT./EXT. 地点 — 时间

[氛围：关键词]
[光线：描述]
[音效：描述（可选）]
[文化风格：风格名｜视觉原则]
[音乐：BGM情绪｜乐器｜进入点]
[表演动作：情绪/意图｜可见动作]

动作描述段落。

　　角色名
　　（表演指示）
　　对白内容。
```

## 产出目录结构

```text
output/
├── script/
│   ├── episode_01.txt
│   ├── episode_02.txt
│   └── ...
├── prompts/
│   ├── episode_01_prompts.json
│   └── ...
├── characters.json
├── character_bible.json
├── costume_continuity.json
├── art_direction.json
├── prop_registry.json
├── action_continuity.json
├── camera_continuity.json
├── makeup_status.json
├── worldbuilding_glossary.json
├── quality_report.json
├── adaptation_report.json
├── review/
│   ├── characters_review.json
│   └── locations_review.json
├── locations.json
├── timeline.json
└── continuity.json
```

## 剧本文件示例

```text
第1集

场景1  INT. 洗骨殿 — 夜

[氛围：压抑、冰冷、血腥]
[光线：昏暗药灯，顶光，铜器反光]

药灯摇晃。昏黄的光晕照亮石台四周的铜制器具。

她缓缓睁眼。瞳孔在昏黄灯光下收缩成针尖大小。

　　少女
　　（声音沙哑）
　　这里是……哪？
```

## AI Prompt JSON 结构

```json
{
  "episode": 1,
  "scene_id": 1,
  "location": "洗骨殿",
  "time": "夜",
  "style": "暗黑奇幻，电影级光影",
  "lighting": "单点药灯顶光，昏黄，金属反光",
  "color_palette": ["暗红", "铜绿", "黑", "暖黄"],
  "camera": "缓慢推进，从药锅特写拉至人物全景",
  "atmosphere": ["压抑", "神秘", "冰冷", "疼痛"],
  "reference_mood": "中国志怪美学，电影级光效",
  "music_cue": {
    "bgm_mood": "悬疑压迫",
    "instrumentation": ["古琴", "低鼓", "人声吟唱"],
    "sound_design": ["金属摩擦", "角色呼吸"],
    "music_cue": "低频铺底先入，关键动作前短暂停顿"
  },
  "prompt_layers": {
    "visual_prompt": "场景、风格、光线和文化美术",
    "character_prompt": "人物动作节拍和表演提示",
    "camera_prompt": "景别和运镜",
    "lighting_prompt": "光线方案",
    "sound_prompt": "音乐和音效",
    "costume_prompt": "服饰、颜色、材质、配饰和破损状态",
    "character_consistency_prompt": "角色外观、发型、身形、服饰识别点一致",
    "art_direction_prompt": "场景建筑、陈设、色彩和光线一致",
    "prop_prompt": "道具归属和状态一致",
    "dialogue_style_prompt": "台词称谓、句长和语气一致",
    "action_continuity_prompt": "站位、持物、受伤和动作衔接一致",
    "camera_continuity_prompt": "景别、运镜、视线方向和转场一致",
    "makeup_status_prompt": "妆容、伤痕、血迹、泪痕和疲惫状态一致",
    "negative_prompt": "避免错时代服装、字幕、水印、肢体错位"
  }
}
```
