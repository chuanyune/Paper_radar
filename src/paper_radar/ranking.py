from __future__ import annotations

from .config import ProfileConfig, RankingConfig
from .models import Paper, RankedPaper


def rank_by_rules(
    papers: list[Paper],
    profile: ProfileConfig,
    config: RankingConfig,
) -> list[RankedPaper]:
    ranked = [
        _score_paper(paper, profile, config)
        for paper in papers
    ]
    ranked.sort(key=lambda item: item.final_score, reverse=True)
    return ranked[: config.candidate_pool]


def _score_paper(
    paper: Paper,
    profile: ProfileConfig,
    config: RankingConfig,
) -> RankedPaper:
    title = paper.title.lower()
    summary = paper.summary.lower()
    haystack = f"{title}\n{summary}"
    score = 0.0
    reasons: list[str] = []

    matched_keywords = [keyword for keyword in profile.keywords if keyword.lower() in haystack]
    if matched_keywords:
        title_hits = [keyword for keyword in matched_keywords if keyword.lower() in title]
        summary_hits = [keyword for keyword in matched_keywords if keyword.lower() in summary]
        score += len(title_hits) * config.keyword_weight * 1.8
        score += len(summary_hits) * config.keyword_weight
        reasons.append("关键词命中: " + ", ".join(matched_keywords[:8]))
        if title_hits:
            reasons.append("标题强命中: " + ", ".join(title_hits[:5]))

    matched_categories = [category for category in paper.categories if category in profile.categories]
    if matched_categories:
        score += len(matched_categories) * config.category_weight
        reasons.append("类别匹配: " + ", ".join(matched_categories))

    matched_excludes = [keyword for keyword in profile.exclude_keywords if keyword.lower() in haystack]
    if matched_excludes:
        score -= len(matched_excludes) * config.exclude_penalty
        reasons.append("排除词命中: " + ", ".join(matched_excludes))

    domain_hits = _weighted_hits(haystack, profile.domain_boosts)
    if domain_hits:
        score += sum(weight for _, weight in domain_hits)
        reasons.append("profile 加权信号: " + ", ".join(term for term, _ in domain_hits[:8]))

    reproducibility_hits = _weighted_hits(haystack, profile.reproducibility_boosts)
    if reproducibility_hits:
        score += sum(weight for _, weight in reproducibility_hits)
        reasons.append("复现/评测信号: " + ", ".join(term for term, _ in reproducibility_hits[:6]))

    if paper.code_urls:
        score += 2.0
        reasons.append("发现开源代码链接")
    if paper.official_urls:
        score += 0.75
        reasons.append("发现官方网址/项目页")

    weak_hits = _weighted_hits(haystack, profile.weak_signal_penalties)
    if weak_hits:
        score -= sum(weight for _, weight in weak_hits)
        reasons.append("弱实证信号扣分: " + ", ".join(term for term, _ in weak_hits[:6]))

    if paper.pdf_url:
        score += 0.25
    if paper.version and paper.version != "v1":
        score += 0.25
        reasons.append(f"检测到修订版本 {paper.version}")

    if not reasons:
        reasons.append("按 arXiv 最新提交进入候选池")

    return RankedPaper(paper=paper, rule_score=score, reasons=reasons)


def _weighted_hits(text: str, weights: dict[str, float]) -> list[tuple[str, float]]:
    return [(term, weight) for term, weight in weights.items() if term in text]
