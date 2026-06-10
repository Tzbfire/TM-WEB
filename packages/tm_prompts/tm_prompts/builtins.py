"""内置 Prompt 数据。"""

from typing import Any, TypedDict


class PromptCategorySeed(TypedDict):
    """内置 Prompt 分类种子。"""

    slug: str
    name: str
    description: str


class PromptTemplateSeed(TypedDict):
    """内置 Prompt 模板种子。"""

    slug: str
    name: str
    description: str


class PromptVersionSeed(TypedDict):
    """内置 Prompt 版本种子。"""

    version: str
    content: str
    payload_json: dict[str, Any]


class BuiltinPromptSeed(TypedDict):
    """内置 Prompt 种子。"""

    category: PromptCategorySeed
    template: PromptTemplateSeed
    version: PromptVersionSeed


BUILTIN_PROMPTS: list[BuiltinPromptSeed] = [
    {
        "category": {
            "slug": "world-building",
            "name": "世界观",
            "description": "世界规则、势力与地点设定相关 Prompt。",
        },
        "template": {
            "slug": "world-rule-expand",
            "name": "世界规则扩写",
            "description": "把简短世界规则扩写为可落库的结构化设定。",
        },
        "version": {
            "version": "1.0.0",
            "content": "请基于输入的世界规则草稿，扩写为包含限制、冲突与剧情用途的结构化设定。",
            "payload_json": {"input": "world_rule_draft"},
        },
    },
    {
        "category": {
            "slug": "character",
            "name": "角色",
            "description": "角色设定、动机与关系相关 Prompt。",
        },
        "template": {
            "slug": "character-profile",
            "name": "角色档案生成",
            "description": "根据角色关键词生成角色档案。",
        },
        "version": {
            "version": "1.0.0",
            "content": "请生成角色档案，包含外在目标、内在动机、弱点、关系钩子与成长弧线。",
            "payload_json": {"input": "character_keywords"},
        },
    },
]
