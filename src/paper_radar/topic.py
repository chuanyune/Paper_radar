from __future__ import annotations

import re


TERM_MAP: dict[str, list[str]] = {
    "大语言模型": ["large language model", "llm"],
    "语言模型": ["language model"],
    "智能体": ["agent", "autonomous agents"],
    "代理": ["agent"],
    "多智能体": ["multi-agent", "multi agent systems"],
    "推理": ["reasoning"],
    "规划": ["planning"],
    "记忆": ["memory"],
    "工具调用": ["tool use", "function calling"],
    "检索增强": ["retrieval augmented generation", "rag"],
    "检索": ["retrieval"],
    "强化学习": ["reinforcement learning"],
    "对齐": ["alignment"],
    "安全": ["safety"],
    "评测": ["evaluation", "benchmark"],
    "基准": ["benchmark", "benchmark suite", "maniskill", "robosuite", "metaworld", "rlbench"],
    "基准测试": ["benchmark", "benchmark suite", "maniskill", "robosuite", "metaworld", "rlbench"],
    "代码生成": ["code generation"],
    "多模态": ["multimodal"],
    "视觉语言": ["vision language model"],
    "机器人": ["robotics", "robot learning"],
    "机器人操作": ["robot manipulation", "robotic manipulation", "manipulation benchmark"],
    "机械臂": ["robot arm", "manipulator"],
    "灵巧操作": ["dexterous manipulation"],
    "移动操作": ["mobile manipulation"],
    "具身智能": ["embodied AI", "embodied agents"],
    "具身": ["embodied AI"],
    "仿真": ["simulation", "simulator", "sim-to-real", "mujoco", "isaac sim", "sapien"],
    "仿真环境": ["simulation environment", "simulator", "mujoco", "isaac sim", "sapien"],
    "模拟器": ["simulator", "mujoco", "isaac sim", "sapien"],
    "模仿学习": ["imitation learning", "behavior cloning"],
    "策略学习": ["policy learning"],
    "抓取": ["grasping", "robot grasping"],
    "操作基准": ["manipulation benchmark", "benchmark suite"],
    "世界模型": ["world model"],
    "微调": ["fine-tuning"],
    "偏好学习": ["preference learning"],
    "奖励模型": ["reward model"],
    "上下文学习": ["in-context learning"],
}

STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "for",
    "in",
    "of",
    "on",
    "or",
    "the",
    "to",
    "with",
}


def keywords_for_topic(topic: str | None, fallback_keywords: list[str], extra_keywords: list[str]) -> list[str]:
    if not topic:
        return _dedupe([*fallback_keywords, *extra_keywords])

    extracted: list[str] = []
    lower_topic = topic.lower()
    for source, mapped in TERM_MAP.items():
        if source in topic:
            extracted.extend(mapped)

    extracted.extend(_english_phrases(lower_topic))
    extracted.extend(extra_keywords)

    if not extracted:
        extracted.extend(fallback_keywords)

    return _dedupe(extracted)[:18]


def _english_phrases(text: str) -> list[str]:
    words = re.findall(r"[a-z][a-z0-9-]+", text)
    useful = [word for word in words if len(word) > 2 and word not in STOPWORDS]
    phrases: list[str] = []
    phrases.extend(useful)
    phrases.extend(" ".join(useful[index : index + 2]) for index in range(len(useful) - 1))
    return phrases


def _dedupe(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        normalized = " ".join(value.strip().lower().split())
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        result.append(normalized)
    return result
