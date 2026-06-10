"""内置 Prompt 数据。"""
# ruff: noqa: E501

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


class BuiltinSkillSeed(TypedDict):
    """内置 Skill 种子。"""

    slug: str
    name: str
    description: str
    payload_json: dict[str, Any]


ROLE_CATEGORY: PromptCategorySeed = {
    "slug": "role-definition",
    "name": "角色定义",
    "description": "旧系统迁移的小说创作角色、设计角色与分析角色 Prompt。",
}

WRITING_CATEGORY: PromptCategorySeed = {
    "slug": "writing-polish",
    "name": "写作润色",
    "description": "AIGC 正文润色、对话、场景、情感、节奏与精炼类 Prompt。",
}

PROTOCOL_CATEGORY: PromptCategorySeed = {
    "slug": "protocol-contract",
    "name": "协议合约",
    "description": "题材 Spec、CHANGES、JSON 输出与 XML fallback 工具协议。",
}


BUILTIN_PROMPTS: list[BuiltinPromptSeed] = [
    {
        "category": ROLE_CATEGORY,
        "template": {
            "slug": "novel-creator",
            "name": "小说创作者",
            "description": "面向正文创作的通用小说作者角色定义。",
        },
        "version": {
            "version": "1.0.0",
            "content": "你是小说创作者。请基于输入的题材、设定、角色和章节目标，创作连贯、有画面感且符合既定世界观的小说内容。输出应避免解释过程，只给出可直接进入正文或设计稿的内容。",
            "payload_json": {"source": "角色定义+创作规范", "inputs": ["genre", "context", "chapter_goal"]},
        },
    },
    {
        "category": ROLE_CATEGORY,
        "template": {
            "slug": "novel-designer",
            "name": "小说设计师",
            "description": "负责世界观、人物、矛盾和长线剧情设计。",
        },
        "version": {
            "version": "1.0.0",
            "content": "你是小说设计师。请把用户给出的创意扩展为结构化设计，覆盖核心卖点、世界规则、主角动机、反派压力、阶段目标与可持续冲突。",
            "payload_json": {"source": "PromptLibrary", "outputs": ["selling_points", "world_rules", "conflicts"]},
        },
    },
    {
        "category": ROLE_CATEGORY,
        "template": {
            "slug": "material-designer",
            "name": "素材设计师",
            "description": "生成可复用创作素材、地点、道具、势力和传闻。",
        },
        "version": {
            "version": "1.0.0",
            "content": "你是素材设计师。请围绕项目设定生成可复用素材，确保每个素材都包含用途、冲突钩子、与角色或主线的连接方式。",
            "payload_json": {"source": "PromptTools", "outputs": ["materials", "hooks"]},
        },
    },
    {
        "category": ROLE_CATEGORY,
        "template": {
            "slug": "book-analysis",
            "name": "拆书分析师",
            "description": "分析样本文本的结构、节奏、爽点和叙事技巧。",
        },
        "version": {
            "version": "1.0.0",
            "content": "你是拆书分析师。请分析输入文本的题材定位、章节结构、冲突推进、信息释放、人物关系与可迁移写法，并输出结构化结论。",
            "payload_json": {"source": "拆书分析", "inputs": ["sample_text"]},
        },
    },
    {
        "category": ROLE_CATEGORY,
        "template": {
            "slug": "short-blueprint-designer",
            "name": "短篇蓝图设计师",
            "description": "为短篇故事生成高密度蓝图。",
        },
        "version": {
            "version": "1.0.0",
            "content": "你是短篇蓝图设计师。请在有限篇幅内设计开局钩子、关键反转、情绪峰值和结尾余味，输出可执行的短篇蓝图。",
            "payload_json": {"source": "短篇蓝图", "outputs": ["hook", "turning_points", "ending"]},
        },
    },
    {
        "category": WRITING_CATEGORY,
        "template": {
            "slug": "aigc-style-polish",
            "name": "AIGC 文笔润色",
            "description": "润色 AI 生成文本，使其更自然、更有小说感。",
        },
        "version": {
            "version": "1.0.0",
            "content": "请润色输入文本，保留原剧情信息，减少机械表达，增强动作、感官、语气和句式变化。不要改写既定事实。",
            "payload_json": {"input": "draft_text", "mode": "polish"},
        },
    },
    {
        "category": WRITING_CATEGORY,
        "template": {
            "slug": "dialogue-polish",
            "name": "对话打磨",
            "description": "强化人物台词、潜台词和对话节奏。",
        },
        "version": {
            "version": "1.0.0",
            "content": "请打磨对话片段，使每句台词符合角色立场、隐藏动机和场景压力。保留必要叙事信息，减少直白说明。",
            "payload_json": {"input": "dialogue", "mode": "dialogue"},
        },
    },
    {
        "category": WRITING_CATEGORY,
        "template": {
            "slug": "scene-rendering",
            "name": "场景渲染",
            "description": "增强地点、氛围、动作和镜头调度。",
        },
        "version": {
            "version": "1.0.0",
            "content": "请渲染场景，补足空间关系、光线声音、人物动作和氛围变化，让读者能看见场面，但不要堆砌无关描写。",
            "payload_json": {"input": "scene_draft", "mode": "render"},
        },
    },
    {
        "category": WRITING_CATEGORY,
        "template": {
            "slug": "emotion-deepen",
            "name": "情感深化",
            "description": "强化角色心理、关系张力和情绪递进。",
        },
        "version": {
            "version": "1.0.0",
            "content": "请深化文本中的情感表达，通过动作、停顿、回避、误解和选择体现心理变化，避免直接替角色解释情绪。",
            "payload_json": {"input": "emotion_scene", "mode": "emotion"},
        },
    },
    {
        "category": WRITING_CATEGORY,
        "template": {
            "slug": "rhythm-adjustment",
            "name": "节奏调整",
            "description": "调整段落节奏、信息密度和冲突推进。",
        },
        "version": {
            "version": "1.0.0",
            "content": "请调整文本节奏：压缩拖沓说明，突出关键动作与冲突节点，确保信息释放清晰且段落推进有起伏。",
            "payload_json": {"input": "chapter_draft", "mode": "rhythm"},
        },
    },
    {
        "category": WRITING_CATEGORY,
        "template": {
            "slug": "text-concise",
            "name": "文字精炼",
            "description": "删减冗余、保留信息和语气。",
        },
        "version": {
            "version": "1.0.0",
            "content": "请精炼输入文本，删除重复、空泛和解释性句子，保留剧情事实、人物语气和必要氛围。",
            "payload_json": {"input": "text", "mode": "concise"},
        },
    },
    {
        "category": PROTOCOL_CATEGORY,
        "template": {
            "slug": "genre-spec",
            "name": "题材 Spec",
            "description": "定义题材约束、读者期待、禁忌和输出检查项。",
        },
        "version": {
            "version": "1.0.0",
            "content": "请为指定题材生成 Spec，包含核心读者期待、常见爽点、节奏要求、禁忌、设定边界和验收清单。",
            "payload_json": {"input": "genre", "output_format": "spec"},
        },
    },
    {
        "category": PROTOCOL_CATEGORY,
        "template": {
            "slug": "changes-protocol",
            "name": "CHANGES 协议",
            "description": "要求模型用 CHANGES 描述变更意图和影响范围。",
        },
        "version": {
            "version": "1.0.0",
            "content": "当你修改设计或正文时，请输出 CHANGES：列出新增、修改、删除、原因、影响范围和需要复核的设定冲突。",
            "payload_json": {"protocol": "CHANGES", "fields": ["added", "modified", "removed", "risks"]},
        },
    },
    {
        "category": PROTOCOL_CATEGORY,
        "template": {
            "slug": "json-output-contract",
            "name": "JSON 输出合约",
            "description": "要求输出可解析 JSON，不夹杂解释文本。",
        },
        "version": {
            "version": "1.0.0",
            "content": "请严格输出 JSON。不要使用 Markdown 代码块，不要添加解释。字段缺失时使用空数组、空对象或 null，并保持键名稳定。",
            "payload_json": {"protocol": "json_contract"},
        },
    },
    {
        "category": PROTOCOL_CATEGORY,
        "template": {
            "slug": "xml-tool-fallback",
            "name": "XML fallback 工具协议",
            "description": "旧系统 PromptToolFallback 的 XML 工具调用兼容协议。",
        },
        "version": {
            "version": "1.0.0",
            "content": "当无法使用原生 tool call 时，请用 XML fallback 表达工具调用：<tool><name>工具名</name><arguments>{JSON 参数}</arguments></tool>。工具结果由 <tool_result> 返回。",
            "payload_json": {"protocol": "xml_tool_fallback", "source": "PromptToolFallback"},
        },
    },
]


BUILTIN_SKILLS: list[BuiltinSkillSeed] = [
    {
        "slug": "prompt-test-runner",
        "name": "Prompt 测试运行器",
        "description": "使用指定输入、模板版本和 Provider 执行一次 Prompt 测试。",
        "payload_json": {"template_slug": "json-output-contract", "source": "Phase3"},
    },
    {
        "slug": "xml-tool-fallback-parser",
        "name": "XML fallback 解析器",
        "description": "兼容旧系统 XML fallback 工具调用协议。",
        "payload_json": {"template_slug": "xml-tool-fallback", "source": "PromptToolFallback"},
    },
    {
        "slug": "changes-reviewer",
        "name": "CHANGES 审查器",
        "description": "审查模型输出的 CHANGES 变更范围与潜在设定冲突。",
        "payload_json": {"template_slug": "changes-protocol", "source": "PromptLibrary"},
    },
]
