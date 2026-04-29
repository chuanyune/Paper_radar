from __future__ import annotations

from pathlib import Path
import json
import sqlite3

from .models import Paper, RankedPaper


SCHEMA = """
CREATE TABLE IF NOT EXISTS papers (
    arxiv_id TEXT PRIMARY KEY,
    version TEXT NOT NULL,
    title TEXT NOT NULL,
    authors_json TEXT NOT NULL,
    summary TEXT NOT NULL,
    categories_json TEXT NOT NULL,
    published TEXT NOT NULL,
    updated TEXT NOT NULL,
    abs_url TEXT NOT NULL,
    pdf_url TEXT NOT NULL,
    official_urls_json TEXT NOT NULL DEFAULT '[]',
    code_urls_json TEXT NOT NULL DEFAULT '[]',
    primary_category TEXT NOT NULL,
    first_seen_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_seen_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS paper_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_date TEXT NOT NULL,
    arxiv_id TEXT NOT NULL,
    rule_score REAL NOT NULL,
    llm_score REAL,
    final_score REAL NOT NULL,
    reasons_json TEXT NOT NULL,
    summary_md TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


class Store:
    def __init__(self, database_path: Path):
        database_path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(database_path)
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.executescript(SCHEMA)
        self._ensure_columns()

    def close(self) -> None:
        self.connection.close()

    def upsert_papers(self, papers: list[Paper]) -> None:
        rows = [
            (
                paper.arxiv_id,
                paper.version,
                paper.title,
                json.dumps(paper.authors, ensure_ascii=False),
                paper.summary,
                json.dumps(paper.categories, ensure_ascii=False),
                paper.published.isoformat(),
                paper.updated.isoformat(),
                paper.abs_url,
                paper.pdf_url,
                json.dumps(paper.official_urls, ensure_ascii=False),
                json.dumps(paper.code_urls, ensure_ascii=False),
                paper.primary_category,
            )
            for paper in papers
        ]
        self.connection.executemany(
            """
            INSERT INTO papers (
                arxiv_id, version, title, authors_json, summary, categories_json,
                published, updated, abs_url, pdf_url, official_urls_json, code_urls_json, primary_category
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(arxiv_id) DO UPDATE SET
                version = excluded.version,
                title = excluded.title,
                authors_json = excluded.authors_json,
                summary = excluded.summary,
                categories_json = excluded.categories_json,
                published = excluded.published,
                updated = excluded.updated,
                abs_url = excluded.abs_url,
                pdf_url = excluded.pdf_url,
                official_urls_json = excluded.official_urls_json,
                code_urls_json = excluded.code_urls_json,
                primary_category = excluded.primary_category,
                last_seen_at = CURRENT_TIMESTAMP
            """,
            rows,
        )
        self.connection.commit()

    def _ensure_columns(self) -> None:
        existing = {
            row[1]
            for row in self.connection.execute("PRAGMA table_info(papers)").fetchall()
        }
        if "official_urls_json" not in existing:
            self.connection.execute("ALTER TABLE papers ADD COLUMN official_urls_json TEXT NOT NULL DEFAULT '[]'")
        if "code_urls_json" not in existing:
            self.connection.execute("ALTER TABLE papers ADD COLUMN code_urls_json TEXT NOT NULL DEFAULT '[]'")
        self.connection.commit()

    def record_run(self, run_date: str, ranked_papers: list[RankedPaper]) -> None:
        rows = [
            (
                run_date,
                ranked.paper.arxiv_id,
                ranked.rule_score,
                ranked.llm_score,
                ranked.final_score,
                json.dumps(ranked.reasons, ensure_ascii=False),
                ranked.summary_md,
            )
            for ranked in ranked_papers
        ]
        self.connection.executemany(
            """
            INSERT INTO paper_runs (
                run_date, arxiv_id, rule_score, llm_score, final_score, reasons_json, summary_md
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        self.connection.commit()
