from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class Paper:
    arxiv_id: str
    version: str
    title: str
    authors: list[str]
    summary: str
    categories: list[str]
    published: datetime
    updated: datetime
    abs_url: str
    pdf_url: str
    official_urls: list[str] = field(default_factory=list)
    code_urls: list[str] = field(default_factory=list)
    primary_category: str = ""


@dataclass
class RankedPaper:
    paper: Paper
    rule_score: float
    llm_score: float | None = None
    reasons: list[str] = field(default_factory=list)
    summary_md: str | None = None

    @property
    def final_score(self) -> float:
        if self.llm_score is None:
            return self.rule_score
        return self.llm_score * 2 + self.rule_score * 0.25
