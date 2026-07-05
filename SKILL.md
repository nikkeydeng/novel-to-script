---
name: novel-to-script
description: 通用小说转剧本技能。用于把小说、网文、短篇故事或章节文本改编为影视剧本、短剧分集、分镜脚本、对话剧本和 AI 视频生成输入；支持角色/地点/时间线提取、心理描写可视化、动作节拍、音乐音效、分层 Prompt、连续性检查、角色圣经、质量报告和人工确认文件。
---

# Novel to Script Skill

## 开发定位

本项目维护可复用的 Codex skill 源码与资源，并保持源码、模板、样例和参考文档自洽。

- `SKILL.md`：只保留触发条件、按需读取路线和最小工作流。
- `tools/`：模块化 Python 包，提供确定性的本地转换、验证和批处理能力。
- `template/project/setup_script_conversion.json`：通用的 5 阶段 35 问配置模板。
- `fixtures/`：小说样例，用于回归验证。
- `references/`：长规则与输出规范，只有相关任务需要时才读取。

## Token 读取原则

默认只读本文件。不要一次性加载整个项目或整个 `tools/` 包。

- 转换小说：读 `references/workflow.md`，再按输入/输出需要读取 `tools/pipeline.py`、`tools/output.py`。
- 询问参数或交互设定：读 `template/project/setup_script_conversion.json`。
- 修改剧本格式：读 `tools/rendering.py`、`tools/constants.py`、`references/output_contract.md`。
- 修改对白/口语化：读 `tools/dialogue.py`、`tools/constants.py`。
- 修改心理描写转换：读 `tools/monologue.py`、`references/adaptation_rules.md`、`tools/constants.py`。
- 修改角色/地点提取：读 `tools/characters.py` 或 `tools/locations.py`，必要时读 `tools/nlp_utils.py`。
- 修改分集逻辑：读 `tools/episodes.py`。
- 修改 AI Prompt：读 `tools/prompts.py`、`tools/detection.py`、`references/output_contract.md`。
- 修改质量报告/验证：读 `tools/quality.py`、`references/adaptation_rules.md`。
- 修改输出文件结构：读 `tools/output.py`、`tools/quality.py`、`references/output_contract.md`。
- 修改配置/常量/预设：读 `tools/constants.py`。
- 修改 CLI/交互模式：读 `tools/pipeline.py`。
- 跑测试：读 `tools/test_novel_to_script.py`。

## 模块地图

| 任务领域 | 需要读取的文件 | 说明 |
|---|---|---|
| 全局常量/配置/轻量检测 | `tools/constants.py` | DEFAULT_CONFIG、GENRE_PRESETS、灯光/镜头/服化道检测 |
| 中文 NLP | `tools/nlp_utils.py` | 分词、人名、情绪 |
| 文件读写 | `tools/io_utils.py` | JSON 和文本读写 |
| 分集规划 | `tools/episodes.py` | 按章节、节拍、尾钩切分 |
| 章节/场景解析 | `tools/chapter_scene.py` | 章节、场景、地点、时间 |
| 角色提取/关系 | `tools/characters.py` | 角色候选、性别、关系 |
| 地点提取/合并 | `tools/locations.py` | 地点候选和合并 |
| 心理描写转换 | `tools/monologue.py` | 内心独白转动作/表情/闪回 |
| 对白处理 | `tools/dialogue.py` | 舞台指示、口语化、段落转换 |
| AI 导演检测 | `tools/detection.py` | 动作、音乐、服饰、台词风格 |
| 时间线/连续性 | `tools/timeline.py` | 时间线、角色圣经、服饰/道具/镜头连续性 |
| 剧本渲染 | `tools/rendering.py` | 标准剧本、分镜、对话剧本、对照表 |
| AI Prompt | `tools/prompts.py` | 场景级分层 Prompt |
| 质量报告 | `tools/quality.py` | 质量门禁、改编报告、人工确认 |
| 输出写入 | `tools/output.py` | 文件组织和汇总 |
| 主管线/CLI | `tools/pipeline.py` | convert_novel、交互配置、命令行入口 |
| 包入口 | `tools/__init__.py` | 向后兼容 re-export；测试会全量导入 |

## 适用场景

当用户提出以下需求时使用本技能：

- 将已完成的小说转换为影视剧本、短剧、网剧、电影剧本、分镜脚本或对白剧本。
- 为小说生成 AI 视频生成可用的剧本输入和场景 Prompt。
- 将长篇小说切分为适合影视化的分集结构。
- 提取角色表、场景表、时间线、连续性报告、角色圣经或质量报告。

## 最小工作流

1. 判断用户任务类型：转换、分集、参数调整、快速转换、完整工作流或代码维护。
2. 如果设定不足，按 `template/project/setup_script_conversion.json` 分阶段确认参数。
3. 读取小说或用户指定文本。
4. 解析章节、段落、对白、心理描写和场景信息。
5. 提取角色、地点、时间线。
6. 按设定转换剧本，并按需生成 Prompt、连续性资料、人工确认文件和质量报告。
7. 输出文件结构和字段必须遵守 `references/output_contract.md`。
8. 改编规则和禁止事项遵守 `references/adaptation_rules.md`。

## 质量底线

- 场景标题规范，动作描述与对白分离清晰。
- 心理描写尽量转化为外部可见动作、表情、声音或闪回。
- 每集/每场有明确戏剧功能，长对白和抽象叙述需要被质量报告标出。
- AI 视频附件包含足够的视觉、人物、镜头、光线、声音、服饰和负面提示信息。
- 角色、地点、服饰、道具、动作、镜头、妆容和世界观术语可跨场景回溯。

## 改编禁忌

- 不要保留大量不可拍摄的心理描写、抽象文学化动作、混乱场景标题或无区分度对白。
