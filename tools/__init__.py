"""
novel-to-script 包入口 — re-export 所有公共 API，保持向后兼容
"""

from .constants import *          # noqa: F401,F403
from .constants import (         # noqa: F401  显式导出命名符号
    VERSION, DEFAULT_CONFIG, GENRE_PRESETS,
    LOCATION_SUFFIXES, INDOOR_SUFFIXES, LOCATION_REGEX_SUFFIXES,
    TIME_KEYWORDS, TIME_TRANSITIONS, INNER_MONOLOGUE_PATTERNS,
    PAIN_CONVERSION, CHARACTER_BLACKLIST, CHARACTER_CONTEXT_VERBS,
    GENRE_ATMOSPHERE, COLOR_KEYWORDS, GENRE_STYLE_MAP,
    CULTURAL_STYLE_MAP, ACTION_BEAT_LIBRARY,
    GARMENT_KEYWORDS, MATERIAL_KEYWORDS, MAKEUP_STATUS_KEYWORDS,
    NON_NOVEL_TERMS, DIALOGUE_SPLIT_PATTERN, DIALOGUE_OPEN_CHARS,
    classify_int_ext, detect_lighting, get_cultural_profile,
    extract_scene_props, detect_sound_effects, detect_camera,
    suggest_camera_shot,
)

from .nlp_utils import ChineseNLP                                  # noqa: F401

from .io_utils import load_json, save_json, read_text, load_config # noqa: F401

from .chapter_scene import (                                       # noqa: F401
    extract_chapters, detect_scene_boundaries,
    detect_location, extract_regex_location_candidates,
    detect_time, detect_characters_in_para,
)

from .characters import (                                          # noqa: F401
    score_character_candidate, extract_characters,
    infer_genders, extract_character_relationships,
    infer_relationship,
)

from .locations import (                                           # noqa: F401
    extract_locations, score_location_candidate, merge_locations,
)

from .episodes import (                                            # noqa: F401
    plan_episodes, split_evenly, split_by_chapter,
    split_by_dramatic_beat, split_with_cliffhanger, build_episode,
    score_scene_drama,
)

from .monologue import (                                           # noqa: F401
    analyze_situation, detect_intensity,
    generate_contextual_action, generate_thought_action,
    generate_emotion_action, generate_reaction_action,
    generate_flashback_action, convert_inner_monologue,
)

from .detection import (                                           # noqa: F401
    detect_performance_beats, detect_music_cue,
    is_key_ai_directing_moment, should_emit_music_cue,
    should_emit_performance_actions,
    detect_costume_elements, infer_character_visual_profile,
    infer_dialogue_voice,
)

from .dialogue import (                                            # noqa: F401
    process_dialogue_paragraph, extract_stage_direction,
    oralize_full, oralize_moderate, convert_paragraph,
)

from .timeline import (                                            # noqa: F401
    extract_timeline, build_continuity_report,
    build_character_bible, build_costume_continuity,
    build_art_direction, build_prop_registry,
    build_action_continuity, build_camera_continuity,
    build_makeup_status_report, build_worldbuilding_glossary,
)

from .rendering import (                                           # noqa: F401
    format_scene_header, format_atmosphere_block,
    format_camera_notes, get_pov_characters,
    format_standard_script, format_storyboard_script,
    format_play_script, format_comparison_script,
)

from .prompts import generate_scene_prompt                         # noqa: F401

from .output import write_output, build_conversion_summary         # noqa: F401

from .quality import (                                             # noqa: F401
    get_quality_thresholds, build_quality_report,
    build_review_files, build_adaptation_report,
    load_output_for_validation, validate_output,
)

def normalize_config(*args, **kwargs):                             # noqa: F401
    from .pipeline import normalize_config as _normalize_config
    return _normalize_config(*args, **kwargs)


def convert_novel(*args, **kwargs):                                # noqa: F401
    from .pipeline import convert_novel as _convert_novel
    return _convert_novel(*args, **kwargs)


def run_interactive_setup(*args, **kwargs):                        # noqa: F401
    from .pipeline import run_interactive_setup as _run_interactive_setup
    return _run_interactive_setup(*args, **kwargs)


def get_presets(*args, **kwargs):                                  # noqa: F401
    from .pipeline import get_presets as _get_presets
    return _get_presets(*args, **kwargs)


def list_configs(*args, **kwargs):                                 # noqa: F401
    from .pipeline import list_configs as _list_configs
    return _list_configs(*args, **kwargs)


def glob_scripts(*args, **kwargs):                                 # noqa: F401
    from .pipeline import glob_scripts as _glob_scripts
    return _glob_scripts(*args, **kwargs)


def main(*args, **kwargs):                                         # noqa: F401
    from .pipeline import main as _main
    return _main(*args, **kwargs)
