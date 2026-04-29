from __future__ import annotations

import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .config import LlmConfig, ProfileConfig
from .models import RankedPaper


DEFAULT_SYSTEM_PROMPT = """你是严格的论文筛选助手。只根据给定的 arXiv 元数据判断，不要编造论文中没有的信息。
你必须输出一行 `LLM Score: x.x`，分数范围 0-20。输出中文 Markdown，聚焦: 是否符合当前研究方向、为什么值得读、核心技术、实验/benchmark、实现路线、开源/项目链接、局限。"""


def enrich_with_llm(
    ranked_papers: list[RankedPaper],
    config: LlmConfig,
    profile: ProfileConfig,
) -> list[RankedPaper]:
    if not config.enabled:
        for ranked in ranked_papers:
            ranked.summary_md = fallback_summary(ranked)
        return ranked_papers

    api_key = os.environ.get(config.api_key_env)
    if not api_key:
        for ranked in ranked_papers:
            ranked.reasons.append(f"未设置环境变量 {config.api_key_env}，已使用规则摘要")
            ranked.summary_md = fallback_summary(ranked)
        return ranked_papers

    for ranked in ranked_papers:
        try:
            content = _chat_completion(config, api_key, profile, _build_user_prompt(ranked, profile))
            ranked.summary_md = content
            ranked.llm_score = _extract_score(content)
            if ranked.llm_score is not None:
                ranked.reasons.append(f"LLM profile 相关性评分: {ranked.llm_score:.1f}/20")
        except (HTTPError, URLError, TimeoutError, ValueError) as exc:
            ranked.reasons.append(f"LLM 调用失败: {exc}")
            ranked.summary_md = fallback_summary(ranked)
    ranked_papers.sort(key=lambda item: item.final_score, reverse=True)
    return ranked_papers


def fallback_summary(ranked: RankedPaper) -> str:
    paper = ranked.paper
    authors = ", ".join(paper.authors[:6])
    if len(paper.authors) > 6:
        authors += " et al."
    return (
        f"- **一句话结论**: {paper.title}\n"
        f"- **作者**: {authors}\n"
        f"- **为什么进入候选**: {'; '.join(ranked.reasons)}\n"
        f"- **官方网址/项目页**: {_format_plain_links(paper.official_urls)}\n"
        f"- **开源代码**: {_format_plain_links(paper.code_urls)}\n"
        f"- **核心摘要**: {paper.summary}\n"
        "- **技术细节**: 未启用 LLM，仅基于标题和摘要保留原始信息。\n"
        "- **实现线索**: 阅读 PDF 后确认模型、数据、训练/评测设置和是否开源。\n"
        "- **相关工作比较**: 需要结合论文 Related Work 或本地文献库进一步比较。\n"
        "- **局限**: 当前结论只来自 arXiv metadata，不能替代全文阅读。\n"
    )


def _chat_completion(
    config: LlmConfig,
    api_key: str,
    profile: ProfileConfig,
    user_prompt: str,
) -> str:
    system_prompt = profile.llm_system_prompt.strip() or DEFAULT_SYSTEM_PROMPT
    payload = {
        "model": config.model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.2,
    }
    request = Request(
        f"{config.base_url}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urlopen(request, timeout=config.timeout_seconds) as response:
        data = json.loads(response.read().decode("utf-8"))
    return str(data["choices"][0]["message"]["content"]).strip()


def _build_user_prompt(ranked: RankedPaper, profile: ProfileConfig) -> str:
    paper = ranked.paper
    return f"""请判断这篇 arXiv 论文是否适合 profile `{profile.display_name}`，并给出 0-20 的阅读优先级分数，格式必须包含一行 `LLM Score: x.x`。

Profile 关键词: {", ".join(profile.keywords)}
Profile 排除词: {", ".join(profile.exclude_keywords)}

额外评审标准:
{profile.llm_user_instructions.strip() or "按当前 profile 的关键词、排除词、实验强度和可复现性评分。"}

标题: {paper.title}
arXiv: {paper.arxiv_id}{paper.version}
类别: {", ".join(paper.categories)}
作者: {", ".join(paper.authors)}
摘要: {paper.summary}
规则评分: {ranked.rule_score}
规则理由: {"; ".join(ranked.reasons)}
链接: {paper.abs_url}
官方网址/项目页: {", ".join(paper.official_urls) or "未发现"}
开源代码: {", ".join(paper.code_urls) or "未发现"}

请使用这个输出结构:
LLM Score: x.x

## 结论
[是否值得读，是否符合当前 profile]

## 技术细节
- 任务:
- 方法:
- 实验/benchmark:
- 复现线索:

## 排除风险
[如果不够相关，明确说为什么]
"""


def _extract_score(content: str) -> float | None:
    for line in content.splitlines():
        if "LLM Score:" not in line:
            continue
        raw_score = line.split("LLM Score:", 1)[1].strip().split()[0]
        try:
            return float(raw_score)
        except ValueError:
            return None
    return None


def _format_plain_links(urls: list[str]) -> str:
    return ", ".join(urls) if urls else "未在 arXiv 摘要中发现"
