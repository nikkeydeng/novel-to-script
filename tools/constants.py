"""
constants.py — 全局常量、默认配置、查找表和轻量检测函数
"""

import re
from collections import defaultdict

VERSION = "2.0.0"

# ─── 常量 ────────────────────────────────────────────────────────────────────

LOCATION_SUFFIXES = ["殿", "宫", "城", "府", "山", "谷", "林", "原", "湖", "河",
                     "海", "岛", "楼", "阁", "亭", "台", "院", "宅", "洞", "窟",
                     "墓", "塔", "庙", "寺", "观", "关", "寨", "堡", "营", "帐",
                     "厅", "室", "房", "屋", "轩", "斋", "堂", "坪", "坡", "岭",
                     "峰", "崖", "渊", "池", "涧", "溪", "潭", "桥", "道", "街",
                     "巷", "市", "村", "庄", "店", "铺", "坊", "厂", "场", "馆",
                     "巅", "顶", "脉", "畔", "滨", "岸", "渡", "隘", "驿",
                     "司", "署", "局", "所", "站", "廊", "仓", "口", "院区",
                     "公司", "医院", "码头", "渡口", "粮仓", "走廊", "会议室"]

INDOOR_SUFFIXES = {"殿", "宫", "楼", "阁", "亭", "台", "院", "宅", "厅", "室",
                   "房", "屋", "轩", "斋", "堂", "馆", "坊", "铺", "店", "洞",
                   "窟", "墓", "塔", "庙", "寺", "观", "堡", "帐", "城",
                   "司", "署", "局", "所", "站", "廊", "仓", "公司", "医院",
                   "走廊", "会议室"}

LOCATION_REGEX_SUFFIXES = [
    "巡捕司", "御史台", "护士站", "会议室", "急诊走廊", "走廊",
    "粮仓", "码头", "渡口", "医院", "公司", "灵墟", "碎星台",
    "殿外", "殿内", "侯府", "王府", "宗门", "山门",
    "司", "署", "局", "所", "站", "仓", "厅", "室", "台", "阁", "府", "殿",
]

TIME_KEYWORDS = {
    "清晨": "清晨", "早晨": "早晨", "上午": "上午", "正午": "正午",
    "午后": "午后", "黄昏": "黄昏", "傍晚": "傍晚", "夜晚": "夜晚",
    "深夜": "深夜", "午夜": "午夜", "凌晨": "凌晨", "夜": "夜",
    "天亮": "清晨", "日出": "清晨", "拂晓": "清晨", "破晓": "清晨",
    "黎明": "清晨", "早上": "早晨", "中午": "正午", "下午": "午后",
    "日落": "黄昏", "天黑": "夜", "入夜": "夜", "半夜": "午夜",
    "子时": "深夜", "丑时": "深夜", "寅时": "凌晨", "卯时": "清晨",
    "辰时": "早晨", "巳时": "上午", "午时": "正午", "未时": "午后",
    "申时": "午后", "酉时": "黄昏", "戌时": "夜", "亥时": "夜"
}

TIME_TRANSITIONS = [
    "片刻后", "过了一会儿", "不久", "很快", "与此同时",
    "与此同时", "另一边", "同一时间", "就在这时",
    "一天后", "次日", "第二天", "翌日", "隔日",
    "三天后", "数日后", "几日后", "几日后", "半月后",
    "一个月后", "一年后", "三年后",
    "春去秋来", "转眼间", "时光飞逝", "不知过了多久",
    "当天", "当夜", "当天夜里", "当夜"
]

INNER_MONOLOGUE_PATTERNS = [
    (r'我(感到|觉得|感觉|认为|想|知道|明白|意识到|发现|记得|想起|忘记|怀疑|猜想|相信|希望|害怕|担心|焦虑|紧张|不安)', 'emotion'),
    (r'他(感到|觉得|感觉|认为|想|知道|明白|意识到|发现|记得|想起|忘记|怀疑|猜想|相信|希望|害怕|担心|焦虑|紧张|不安)', 'emotion'),
    (r'她(感到|觉得|感觉|认为|想|知道|明白|意识到|发现|记得|想起|忘记|怀疑|猜想|相信|希望|害怕|担心|焦虑|紧张|不安)', 'emotion'),
    (r'(?:[\u4e00-\u9fff]{2,4})(?:不由|不禁|忍不住)?(?:感到|觉得|感觉)[\u4e00-\u9fff]{0,12}[，。]', 'emotion'),
    (r'(?:心生|满心|平添几分|顿生)[\u4e00-\u9fff]{2,6}[，。]', 'emotion'),
    (r'心想', 'thought'),
    (r'暗暗想', 'thought'),
    (r'暗自', 'thought'),
    (r'暗暗(?:下定决心|决定|打定主意|发誓|起誓)', 'thought'),
    (r'心中(一紧|一沉|一暖|一酸|一震|一惊|一荡|一动)', 'reaction'),
    (r'心中(?:一阵|不禁|不由|暗自|暗暗)?[\u4e00-\u9fff\u3000\s]{2,8}(?:，|\.|。|！|？|$)','emotion'),
    (r'心头(一紧|一沉|一暖|一酸|一震|一惊|一荡)', 'reaction'),
    (r'胸口(一紧|一暖|一痛|发闷|发堵)', 'reaction'),
    (r'想道', 'thought'),
    (r'回忆道', 'flashback'),
    (r'回忆起', 'flashback'),
    (r'想到', 'thought'),
    (r'陷入了沉思', 'thought'),
    (r'脑海中(浮现|闪过|涌出)', 'flashback'),
    (r'眼前(浮现|闪过|出现)', 'flashback'),
    (r'(?:怒不可遏|勃然大怒|怒火中烧|愤然|愠怒)', 'emotion'),
    (r'(?:毛骨悚然|不寒而栗|胆战心惊|心惊肉跳)', 'emotion'),
    (r'(?:欣喜若狂|眉开眼笑|喜不自胜|乐不可支)', 'emotion'),
    (r'(?:心如刀绞|肝肠寸断|痛不欲生|悲痛欲绝)', 'emotion'),
    (r'(?:目瞪口呆|难以置信|怔怔|错愕|讶然)', 'emotion'),
    (r'(?:热血沸腾|心潮澎湃|激动难平|振奋不已)', 'emotion'),
    (r'(?:如释重负|松了口气|宽慰|心安|释然)', 'emotion'),
    (r'(?:忐忑不安|心神不宁|坐立不安|如坐针毡)', 'emotion'),
    (r'(?:不屑|鄙夷|嗤笑|冷然)', 'emotion'),
    (r'(?:委屈|憋屈|郁闷|压抑|不忿)', 'emotion'),
]

PAIN_CONVERSION = {
    '疼': '咬牙，眉头紧皱',
    '痛': '蜷缩身体，额头沁出冷汗',
    '酸痛': '活动关节，面露不适',
    '剧痛': '身体猛地一颤，牙关紧咬',
    '麻木': '活动僵硬的身体，动作迟缓',
    '冰冷': '抱紧双臂，呼出的气凝成白雾',
    '滚烫': '绷紧脊背，皮肤泛红',
    '晕眩': '摇晃身体，扶住旁边的物体',
    '恶心': '脸色发白，捂住嘴',
    '疲惫': '步伐沉重，双眼无神',
}

CHARACTER_BLACKLIST = {
    "什么", "这个", "那个", "怎么", "这样", "那样", "自己", "这里", "那里",
    "先生", "小姐", "夫人", "大人", "姑娘", "公子", "老爷", "婆婆",
    "师傅", "师父", "弟子", "晚辈", "在下", "阁下", "殿下",
    "不是", "就是", "只是", "但是", "可是", "还是", "或是", "要是",
    "如果", "因为", "所以", "虽然", "而且", "然后", "不过", "或者",
    "没有", "可以", "不能", "应该", "必须", "需要", "能够", "可能",
    "已经", "正在", "将要", "开始", "继续", "结束", "完成",
    "你们", "他们", "她们", "咱们", "大家", "各位", "诸位",
    "小子", "奴才", "奴婢", "属下", "末将", "微臣", "寡人", "朕",
    "一道", "一说", "一笑", "一看", "一听", "一想", "一叹", "一喜",
    "角色", "角色圣经", "确认", "改编策略", "输出设定", "辅助文件",
    "连续性", "场景地图", "时间线", "世界观", "动作", "镜头",
}

CHARACTER_CONTEXT_VERBS = (
    "说道", "道", "说", "问", "答", "喊", "叫", "骂", "笑", "叹", "劝", "喝",
    "斥", "应", "呼", "开口", "出声", "插嘴", "接话", "喃喃自语", "低声道",
    "沉声道", "冷声道"
)

GENRE_PRESETS = {
    "xianxia": {
        "description": "仙侠/修真",
        "config": {
            "scene_description": "scene_visual",
            "atmosphere_handling": "atmos_note",
            "action_handling": "action_detailed",
            "language_style": "lang_mainland",
            "fidelity": "fidelity_medium",
            "dialogue_style": "dialogue_moderate",
        }
    },
    "wuxia": {
        "description": "武侠",
        "config": {
            "scene_description": "scene_concise",
            "atmosphere_handling": "atmos_camera",
            "action_handling": "action_detailed",
            "language_style": "lang_mainland",
            "fidelity": "fidelity_high",
            "dialogue_style": "dialogue_original",
        }
    },
    "romance": {
        "description": "言情/都市",
        "config": {
            "scene_description": "scene_visual",
            "atmosphere_handling": "atmos_condense",
            "action_handling": "action_mixed",
            "language_style": "lang_mainland",
            "fidelity": "fidelity_medium",
            "dialogue_style": "dialogue_moderate",
            "inner_monologue": "inner_action",
        }
    },
    "horror": {
        "description": "悬疑/恐怖",
        "config": {
            "scene_description": "scene_visual",
            "atmosphere_handling": "atmos_note",
            "action_handling": "action_atmosphere",
            "language_style": "lang_mainland",
            "fidelity": "fidelity_high",
            "dialogue_style": "dialogue_original",
            "camera_notes": "camera_all",
        }
    },
    "modern": {
        "description": "现代/都市生活",
        "config": {
            "scene_description": "scene_concise",
            "atmosphere_handling": "atmos_condense",
            "action_handling": "action_rhythm",
            "language_style": "lang_mainland",
            "fidelity": "fidelity_medium",
            "dialogue_style": "dialogue_full",
        }
    },
    "animation": {
        "description": "动画/动漫",
        "config": {
            "scene_description": "scene_visual",
            "atmosphere_handling": "atmos_note",
            "action_handling": "action_detailed",
            "language_style": "lang_free",
            "fidelity": "fidelity_loose",
            "dialogue_style": "dialogue_moderate",
            "camera_notes": "camera_all",
            "ai_prompts": "prompt_full",
        }
    }
}

# ─── 默认配置 ─────────────────────────────────────────────────────────────────

DEFAULT_CONFIG = {
    "output_format": "format_standard",
    "use_case": "use_ai_video",
    "language_style": "lang_mainland",
    "script_scale": "scale_short_drama",
    "target_episodes": 8,
    "fidelity": "fidelity_medium",
    "episode_length": "ep_len_medium",
    "target_pages_per_ep": 10,
    "splitting_strategy": "split_beat",
    "time_marking": "time_subtitle",
    "inner_monologue": "inner_action",
    "narrative_pov": "pov_original",
    "scene_description": "scene_visual",
    "action_handling": "action_detailed",
    "dialogue_style": "dialogue_moderate",
    "atmosphere_handling": "atmos_note",
    "camera_notes": "camera_flexible",
    "ai_prompts": "prompt_full",
    "prompt_layers": "layers_full",
    "performance_actions": "actions_contextual",
    "cultural_style": "culture_eastern_classic",
    "music_cues": "music_scene",
    "continuity_check": "continuity_basic",
    "character_bible": "bible_auto",
    "costume_tracking": "costume_scene",
    "art_direction": "art_scene",
    "prop_tracking": "props_scene",
    "dialogue_voice": "voice_character",
    "action_continuity": "action_scene",
    "camera_continuity": "camera_scene",
    "makeup_status": "makeup_scene",
    "worldbuilding_glossary": "world_terms",
    "adaptation_report": "adaptation_full",
    "review_exports": "review_confidence",
    "auxiliary_files": ["aux_all"],
    "character_list": "char_semi_auto",
    "location_management": "loc_merge",
    "genre": "xianxia",
    "validation_level": "normal",
}

# ─── 静态常量（供格式化函数复用） ─────────────────────────────────────────────

GENRE_ATMOSPHERE = {
    "xianxia": "仙侠意境，云雾缥缈，光影流转，水墨留白",
    "wuxia": "武侠质感，冷峻凌厉，刀光剑影，古风写实",
    "romance": "柔光暖调，唯美朦胧，浅景深虚化，清新色调",
    "horror": "暗调冷光，明暗对比强烈，压迫感构图，去饱和色彩",
    "modern": "自然光线，生活化场景，真实质感，无滤镜",
    "animation": "色彩饱和鲜艳，光影明快，二次元渲染，高对比度",
}

COLOR_KEYWORDS = {
    '朱砂·胭脂': ['红', '赤', '血', '朱', '丹', '绛'],
    '石青·翠绿': ['绿', '翠', '碧'],
    '靛蓝·天青': ['蓝', '苍', '靛'],
    '藤黄·赭石': ['金', '黄', '橙', '煌'],
    '蛤白·月白': ['白', '雪', '素', '银'],
    '玄青·墨色': ['黑', '暗', '玄', '墨', '乌', '黛'],
    '紫檀·绛色': ['紫', '绛'],
    '火红·焰色': ['火', '焰', '炬'],
}

GENRE_STYLE_MAP = {
    "xianxia": "仙侠奇幻，云雾缭绕，光影流转，水墨意境",
    "wuxia": "武侠江湖，刀光剑影，古风写实，冷峻凌厉",
    "romance": "都市情感，柔光暖调，唯美浪漫，清新自然",
    "horror": "悬疑惊悚，暗调冷光，压抑氛围，明暗对比强烈",
    "modern": "现代写实，生活化自然光，真实质感",
    "animation": "动画风格，色彩鲜艳，光影明快，二次元渲染",
}

CULTURAL_STYLE_MAP = {
    "culture_eastern_classic": {
        "label": "中式古典",
        "visual": "礼制秩序、木石建筑、节气意象、含蓄留白",
        "costume": "宽袍、发冠、玉佩、素雅纹样",
        "props": ["玉佩", "竹简", "香炉", "屏风", "宫灯"],
        "music": ["古琴", "箫", "埙", "低鼓"],
        "negative": ["现代塑料", "西式霓虹招牌", "拉链外套"],
    },
    "culture_oriental_fantasy": {
        "label": "东方玄幻",
        "visual": "宗门、灵力流光、法阵、云海、灵兽与山门奇观",
        "costume": "宗门服、护腕、法器配饰、灵纹织物",
        "props": ["飞剑", "符箓", "丹炉", "阵盘", "灵石"],
        "music": ["古筝", "大鼓", "人声吟唱", "低频合成器"],
        "negative": ["现代电线", "科幻枪械", "街头潮牌"],
    },
    "culture_cyber_east": {
        "label": "赛博东方",
        "visual": "霓虹雨夜、义体、数据符箓、全息牌匾、金属与朱砂并置",
        "costume": "机能长袍、发光纹样、义体接口、暗色皮革",
        "props": ["全息符", "义眼", "数据剑", "神经线", "电子香炉"],
        "music": ["合成器", "电子鼓", "低频脉冲", "采样古琴"],
        "negative": ["纯古装布景", "欧式城堡", "低清监控质感"],
    },
    "culture_modern_chinese": {
        "label": "新中式都市",
        "visual": "现代生活空间、传统仪式、家族伦理、新中式室内陈设",
        "costume": "现代服装、改良中式外套、素色首饰",
        "props": ["茶具", "手机", "家族照片", "木质餐桌", "门禁卡"],
        "music": ["钢琴", "弦乐", "轻电子", "箫点缀"],
        "negative": ["古代宫殿误入", "玄幻法术", "夸张舞台妆"],
    },
    "culture_east_west_fantasy": {
        "label": "中西融合奇幻",
        "visual": "东方灵脉与西式圣殿并置、骑士铠甲与符文法阵融合",
        "costume": "轻甲、披风、东方纹样、金属护具",
        "props": ["长剑", "圣徽", "符文卷轴", "灵晶", "地图"],
        "music": ["管弦乐", "战鼓", "合唱", "笛"],
        "negative": ["单一现代都市风", "廉价游戏UI", "错乱时代服装"],
    },
}

ACTION_BEAT_LIBRARY = {
    "fear": ("恐惧", "呼吸变浅，肩膀微缩，视线不断寻找退路", "声音压低，句尾发虚"),
    "anger": ("愤怒", "下颌绷紧，指节攥白，动作比平时更硬", "压着火气，停顿更短"),
    "grief": ("悲伤", "眼睫颤动，喉结滚动，手指无意识抓住衣料", "气息不稳，尾音轻"),
    "joy": ("喜悦", "嘴角压不住上扬，眼神亮起，步伐变轻", "语速略快，带笑意"),
    "tension": ("紧张", "背脊绷直，手心出汗，目光避开正面冲突", "短句，停顿多"),
    "deception": ("隐瞒", "先移开视线，又很快补上直视，手指轻敲衣袖", "回答过快，刻意平稳"),
    "pressure": ("压迫", "站位逼近，对视时间拉长，动作放慢", "低声，字字落重"),
    "romance": ("心动", "视线停留半拍，手指收紧又松开，身体微微前倾", "声音放轻，留出空白"),
    "resolve": ("决意", "深吸一口气，挺直脊背，目光稳定下来", "语速放慢，句子收紧"),
    "combat": ("战斗", "重心压低，肩肘先动，攻击前有短促蓄力", "对白减少，以呼吸和动作推进"),
}

GARMENT_KEYWORDS = {
    "袍": "长袍", "衣": "衣衫", "裙": "长裙", "衫": "短衫", "甲": "护甲",
    "披风": "披风", "斗篷": "斗篷", "冠": "发冠", "簪": "发簪", "带": "腰带",
    "靴": "长靴", "鞋": "布鞋", "纱": "轻纱", "袖": "宽袖",
}

MATERIAL_KEYWORDS = {
    "锦": "锦缎", "绸": "绸缎", "绢": "绢布", "纱": "轻纱", "麻": "麻布",
    "皮": "皮革", "铁": "铁甲", "铜": "铜饰", "银": "银饰", "玉": "玉饰",
}

MAKEUP_STATUS_KEYWORDS = {
    "血": "血迹", "伤": "伤痕", "冷汗": "冷汗", "泪": "泪痕", "脸色发白": "脸色苍白",
    "面色苍白": "脸色苍白", "尘土": "尘土污渍", "狼狈": "衣发凌乱", "疲惫": "疲惫状态",
}

NON_NOVEL_TERMS = {
    "技能", "配置", "输出", "确认", "阶段", "模板", "默认", "字段", "生成",
    "提示词", "脚本", "剧本", "格式", "辅助", "文件", "问题", "选项",
}

# GAP4: 对白引号兼容——支持「」""（大陆常用）和 "..." 三种引号风格
DIALOGUE_SPLIT_PATTERN = r'([「『][^」』]+[」』]|\u201c[^\u201d]+\u201d|"[^"]+")'
DIALOGUE_OPEN_CHARS = '「『\u201c"'


# ─── 轻量检测函数（无项目内依赖，放此避免循环导入） ────────────────────────────

def classify_int_ext(location):
    """判断室内/室外"""
    for suffix in INDOOR_SUFFIXES:
        if location.endswith(suffix):
            return "INT."
    return "EXT."


def detect_lighting(text):
    """从文本中检测光线描述"""
    lighting_patterns = [
        (r'(昏暗|黑暗|漆黑|伸手不见五指|不见天日|无光)', "昏暗光线，几乎不可视物"),
        (r'(?:烛光|烛火|灯火|灯[火光盏笼]|火把|油灯|灯芯)', "烛火/暖色人工光源"),
        (r'(月光|月色|月华|月影|冷月|明月)', "冷调月光"),
        (r'(阳光|日光|朝阳|夕阳|斜阳|旭日|烈日|光束|光柱|光芒万丈)', "自然日光"),
        (r'(荧光|幽光|微光|磷光|萤火|荧荧)', "微弱幽光"),
        (r'(闪电|雷光|电光|霹雳)', "闪电光源，忽明忽暗"),
        (r'(篝火|火堆|炉火|炭火|灶火)', "暖色火光"),
        (r'(明亮|光明|光亮|通明|亮如白昼|灯火辉煌)', "明亮光线"),
        (r'(昏暗|昏黄|朦胧|氤氲|迷蒙)', "昏暗/朦胧光线"),
        (r'(晨光|晨曦|曙光|破晓)', "清晨微光"),
    ]
    for pattern, desc in lighting_patterns:
        if re.search(pattern, text):
            return desc
    return "自然光线，明暗适中"


def get_cultural_profile(config):
    """返回文化风格配置，供剧本标注和 AI Prompt 复用"""
    style_id = config.get("cultural_style", "culture_eastern_classic")
    profile = CULTURAL_STYLE_MAP.get(style_id, CULTURAL_STYLE_MAP["culture_eastern_classic"]).copy()
    profile["id"] = style_id
    return profile


def extract_scene_props(text, config=None):
    """提取服化道/关键物件，供连续性和 Prompt 使用"""
    common_props = [
        "飞剑", "长剑", "短剑", "佩剑", "玉佩", "符箓", "丹炉", "阵盘", "灵石",
        "令牌", "宫灯", "香炉", "竹简", "茶具", "全息符", "义眼", "数据剑",
    ]
    prop_pattern = re.compile(r'([\u4e00-\u9fff]{1,4}(?:剑|刀|杖|珠|丹|符|玉|令|书|信|杯|壶|琴|箫|笛|镜|灯|炉|佩|袍|冠|甲|铃|石|盘|门|椅))')
    props = [p for p in common_props if p in text]
    props.extend(prop for prop in prop_pattern.findall(text) if prop not in props)
    profile = get_cultural_profile(config or DEFAULT_CONFIG)
    for item in profile.get("props", []):
        if item in text and item not in props:
            props.append(item)
    return props[:8]


def detect_sound_effects(text):
    """从文本中检测音效"""
    sound_patterns = [
        (r'(雷|雷鸣|轰隆|霹雳|雷霆)', "雷声轰鸣"),
        (r'(风[声]?|呼啸|呜咽|风声鹤唳)', "风声呼啸"),
        (r'(雨[声]?|雨滴|雨点|暴雨|细雨|滂沱|淅沥)', "雨声"),
        (r'(剑|刀|刃|兵刃|兵器)(?:出鞘|碰撞|交击|破空|铮|鸣)', "兵器碰撞声"),
        (r'(脚步|脚步声|步履|跫音|足音)', "脚步声"),
        (r'(门|窗)(?:开|关|推|拉|敲|叩|响|吱呀)', "门窗声"),
        (r'(钟|鼓|锣|号角|号声|鸣金)', "钟鼓号角声"),
        (r'(鸟鸣|鸟叫|啼|莺|雀|雁)', "鸟鸣声"),
        (r'(水声|流水|溪|涧|瀑布|滴水|滴答|泉)', "流水声"),
        (r'(笑|笑声|大笑|冷笑|嗤笑|苦笑)', "笑声"),
        (r'(哭|哭声|泣|呜咽|啜泣|嚎哭|啼哭)', "哭泣声"),
        (r'(呐喊|吼|咆哮|嘶吼|怒吼|长啸|啸)', "呐喊/咆哮声"),
        (r'(铃|铃铛|铎|风铃|银铃)', "铃声"),
        (r'(琴|瑟|笛|箫|琵琶|古筝|筝|胡)', "乐器声"),
        (r'(爆炸|爆破|爆炸声|炸裂)', "爆炸声"),
        (r'(寂静|无声|静谧|万籁俱寂|鸦雀无声|落针可闻)', "寂静，无声"),
    ]
    sounds = []
    for pattern, desc in sound_patterns:
        if re.search(pattern, text):
            if desc not in sounds:
                sounds.append(desc)
    return sounds


def detect_camera(text):
    """从文本中检测推荐镜头/运镜"""
    shots = suggest_camera_shot(text)
    return shots[0] if shots else "标准镜头"


def suggest_camera_shot(text):
    """根据场景内容语义分析推荐景别和运镜（增强版）"""
    shot_scores = defaultdict(float)

    keyword_rules = [
        (["全景", "远眺", "一望无际", "辽阔", "宏伟", "壮观"], "全景镜头", 3.0),
        (["特写", "细看", "仔细端详", "细节", "纹理", "纹路", "刻纹"], "特写镜头", 3.0),
        (["打斗", "战斗", "交手", "对决", "厮杀", "激战", "搏杀", "混战"], "快速跟拍镜头", 3.0),
        (["缓缓", "慢慢", "逐渐", "渐渐", "一步一步", "徐徐"], "缓慢推镜头", 2.0),
        (["环顾", "四周", "周围", "四望", "扫视", "张望"], "环绕摇镜头", 2.0),
        (["仰头", "抬头", "仰望", "瞻仰", "仰视"], "仰拍镜头", 2.0),
        (["俯视", "俯瞰", "低头看", "向下望"], "俯拍镜头", 2.0),
        (["回忆", "往事", "曾经", "那时", "想起", "记得", "恍惚间"], "叠化转场", 2.0),
    ]
    for keywords, shot, weight in keyword_rules:
        if any(w in text for w in keywords):
            shot_scores[shot] += weight

    emotion_words_high = ['震怒', '狂喜', '惊恐', '绝望', '崩溃', '嚎哭', '暴怒', '惊骇', '痛不欲生']
    emotion_words_mid = ['愤怒', '悲伤', '恐惧', '惊讶', '紧张', '焦虑', '不安', '激动']
    if any(w in text for w in emotion_words_high):
        shot_scores["面部特写镜头"] += 2.5
    elif any(w in text for w in emotion_words_mid):
        shot_scores["近景镜头"] += 1.5

    face_details = ['眼眶', '眼泪', '泪珠', '嘴唇', '眉头', '眼神', '目光', '瞳孔', '面色', '表情',
                    '手指颤', '嘴角', '咬唇', '皱眉', '眯眼']
    face_count = sum(1 for w in face_details if w in text)
    if face_count >= 2:
        shot_scores["面部特写镜头"] += 2.0
    elif face_count == 1:
        shot_scores["近景镜头"] += 1.0

    dialogue_count = text.count('「') + text.count('『')
    if dialogue_count >= 3:
        shot_scores["正反打镜头"] += 2.0
        shot_scores["中景镜头"] += 1.0
    elif dialogue_count >= 1:
        shot_scores["中景镜头"] += 1.5
        shot_scores["正反打镜头"] += 0.5

    group_words = ['众人', '弟子们', '百官', '所有人', '一群人', '双方', '两派', '数人', '大家']
    if any(w in text for w in group_words):
        shot_scores["全景镜头"] += 1.5
        shot_scores["中远景镜头"] += 1.0

    indoor_words = ['殿内', '室内', '房中', '帐内', '密室', '暗室', '小屋', '书房']
    outdoor_words = ['山顶', '天空', '旷野', '原野', '天际', '云端', '江面', '湖面', '海面']
    if any(w in text for w in indoor_words):
        shot_scores["中景镜头"] += 1.0
    if any(w in text for w in outdoor_words):
        shot_scores["全景镜头"] += 1.5

    tension_words = ['突然', '骤然', '猛地', '霍然', '倏地', '杀气', '寒气', '危机', '杀意', '不妙']
    if any(w in text for w in tension_words):
        shot_scores["缓慢推镜头"] += 1.5
        shot_scores["低角度镜头"] += 1.0

    quiet_words = ['寂静', '安静', '静谧', '沉默', '无声', '月光下', '烛光', '深夜']
    if sum(1 for w in quiet_words if w in text) >= 2:
        shot_scores["浅景深特写"] += 2.0

    movement_words = ['追', '逃', '奔跑', '疾驰', '飞掠', '纵身', '跃起', '穿梭']
    if any(w in text for w in movement_words):
        shot_scores["运动跟拍镜头"] += 2.0

    arrival_words = ['来到', '抵达', '出现在', '走进', '踏入', '进入']
    departure_words = ['离去', '消失', '远去', '转身离开', '背影']
    if any(w in text for w in arrival_words):
        shot_scores["远景建立镜头"] += 1.5
    if any(w in text for w in departure_words):
        shot_scores["远景跟拍镜头"] += 1.5

    if not shot_scores:
        return ["标准中景镜头"]
    ranked = sorted(shot_scores.items(), key=lambda x: x[1], reverse=True)
    return [shot for shot, _ in ranked[:2]]
