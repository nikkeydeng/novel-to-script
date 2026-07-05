"""
io_utils.py — 文件读写工具函数
"""

import json
import os

from .constants import DEFAULT_CONFIG


def load_json(path):
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_json(data, path):
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def read_text(path):
    with open(path, 'r', encoding='utf-8-sig') as f:
        return f.read()


def load_config(path):
    base = DEFAULT_CONFIG.copy()
    if path:
        user = load_json(path)
        base.update(user)
    return base
