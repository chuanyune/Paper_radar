from __future__ import annotations

import argparse
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .arxiv_client import fetch_papers_for_date
from .config import load_config
from .llm import enrich_with_llm
from .ranking import rank_by_rules
from .report import write_daily_report
from .storage import Store
from .topic import keywords_for_topic
from .visualize import build_dashboard


def main() -> None:
    parser = argparse.ArgumentParser(description="Configurable arXiv paper radar")
    parser.add_argument("command", choices=["run", "visualize"], help="Command to run")
    parser.add_argument(
        "--config",
        default=str(Path(__file__).resolve().parents[2] / "config.yaml"),
        help="Path to config.yaml",
    )
    parser.add_argument(
        "--date",
        help="arXiv submission date to fetch, formatted as YYYY-MM-DD. Defaults to today.",
    )
    parser.add_argument(
        "--profile",
        help="Profile name from config.yaml. Defaults to default_profile.",
    )
    parser.add_argument(
        "--topic",
        help="Research direction. Chinese or English is accepted; it will be converted into arXiv keywords.",
    )
    parser.add_argument(
        "--keyword",
        action="append",
        default=[],
        help="Extra English keyword or phrase for arXiv search. Can be repeated.",
    )
    args = parser.parse_args()

    if args.command == "run":
        run(args.config, args.date, args.profile, args.topic, args.keyword)
    elif args.command == "visualize":
        visualize(args.config)


def run(
    config_path: str,
    target_date_text: str | None,
    profile_name: str | None,
    topic: str | None,
    extra_keywords: list[str],
) -> None:
    config = load_config(config_path)
    config.output.report_dir.mkdir(parents=True, exist_ok=True)
    target_date = _parse_target_date(target_date_text, config.output.timezone)
    base_profile = config.get_profile(profile_name)
    keywords = keywords_for_topic(topic, base_profile.keywords, extra_keywords)
    profile = replace(base_profile, keywords=keywords)

    print(f"Fetching arXiv papers for {target_date.isoformat()}...")
    print(f"Profile: {profile.slug} ({profile.display_name})")
    print(f"Research topic: {topic or profile.display_name}")
    print(f"Search keywords: {', '.join(keywords)}")
    notes: list[str] = []
    try:
        papers = fetch_papers_for_date(
            profile.categories,
            keywords,
            target_date,
            config.output.timezone,
            profile.max_results,
        )
    except Exception as exc:
        papers = []
        notes.append(f"arXiv 抓取失败: {exc!r}")
        print(notes[-1])
    print(f"Fetched {len(papers)} papers for {target_date.isoformat()}.")

    store = Store(config.output.database_path)
    try:
        store.upsert_papers(papers)
        ranked = rank_by_rules(
            papers,
            profile,
            config.ranking,
        )
        enriched = enrich_with_llm(ranked, config.llm, profile)
        top = sorted(enriched, key=lambda item: item.final_score, reverse=True)[: config.ranking.top_k]
        report_path = write_daily_report(
            config.output.report_dir,
            config.output.timezone,
            target_date,
            topic or profile.display_name,
            profile.slug,
            keywords,
            enriched,
            config.ranking.top_k,
            notes=notes,
        )
        store.record_run(target_date.isoformat(), top)
    finally:
        store.close()

    print(f"Wrote report: {report_path}")


def visualize(config_path: str) -> None:
    config = load_config(config_path)
    output_path = build_dashboard(config.output.report_dir)
    print(f"Wrote dashboard: {output_path}")


def _parse_target_date(value: str | None, timezone: str) -> date:
    if value:
        return date.fromisoformat(value)
    return datetime.now(ZoneInfo(timezone)).date()


if __name__ == "__main__":
    main()
