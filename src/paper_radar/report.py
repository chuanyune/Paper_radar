from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .models import RankedPaper


def write_daily_report(
    report_dir: Path,
    timezone: str,
    target_date: date,
    topic: str | None,
    profile_slug: str,
    keywords: list[str],
    ranked_papers: list[RankedPaper],
    top_k: int,
    notes: list[str] | None = None,
) -> Path:
    profile_dir = report_dir / profile_slug
    profile_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.now(ZoneInfo(timezone))
    report_path = profile_dir / f"{target_date.isoformat()}.md"
    top = sorted(ranked_papers, key=lambda item: item.final_score, reverse=True)[:top_k]
    candidates = sorted(ranked_papers, key=lambda item: item.final_score, reverse=True)[top_k:]

    lines: list[str] = [
        f"# arXiv Paper Radar - {target_date.isoformat()}",
        "",
        f"目标日期: {target_date.isoformat()}",
        f"Profile: {profile_slug}",
        f"研究方向: {topic or '使用 config.yaml 默认方向'}",
        f"检索关键词: {', '.join(keywords)}",
        f"生成时间: {now.isoformat(timespec='seconds')}",
        "",
    ]

    if notes:
        lines.extend(["## 运行提示", ""])
        lines.extend(f"- {note}" for note in notes)
        lines.append("")

    lines.extend([
        "## 今日推荐",
        "",
    ])

    if not top:
        lines.extend(["这个日期没有匹配到论文。", ""])
    for index, ranked in enumerate(top, start=1):
        lines.extend(_render_ranked(index, ranked))

    if candidates:
        lines.extend(["## 低优先级候选", ""])
        for ranked in candidates:
            paper = ranked.paper
            lines.append(
                f"- **{paper.title}** "
                f"([{paper.arxiv_id}{paper.version}]({paper.abs_url})) "
                f"score={ranked.final_score:.2f}; reasons={'; '.join(ranked.reasons)}"
            )
        lines.append("")

    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path


def _render_ranked(index: int, ranked: RankedPaper) -> list[str]:
    paper = ranked.paper
    authors = ", ".join(paper.authors[:8])
    if len(paper.authors) > 8:
        authors += " et al."
    return [
        f"### {index}. {paper.title}",
        "",
        f"- arXiv: [{paper.arxiv_id}{paper.version}]({paper.abs_url})",
        f"- PDF: {paper.pdf_url or 'N/A'}",
        f"- 官方网址/项目页: {_format_links(paper.official_urls)}",
        f"- 开源代码: {_format_links(paper.code_urls)}",
        f"- 作者: {authors}",
        f"- 类别: {', '.join(paper.categories)}",
        f"- 分数: {ranked.final_score:.2f} "
        f"(rule={ranked.rule_score:.2f}, llm={ranked.llm_score if ranked.llm_score is not None else 'N/A'})",
        f"- 入选理由: {'; '.join(ranked.reasons)}",
        "",
        ranked.summary_md or "",
        "",
    ]


def _format_links(urls: list[str]) -> str:
    if not urls:
        return "未在 arXiv 摘要中发现"
    return ", ".join(f"[link {index}]({url})" for index, url in enumerate(urls, start=1))
