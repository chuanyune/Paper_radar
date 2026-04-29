from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class ProfileConfig:
    slug: str
    display_name: str
    categories: list[str]
    keywords: list[str]
    exclude_keywords: list[str]
    max_results: int
    domain_boosts: dict[str, float]
    reproducibility_boosts: dict[str, float]
    weak_signal_penalties: dict[str, float]
    llm_system_prompt: str
    llm_user_instructions: str


@dataclass(frozen=True)
class RankingConfig:
    top_k: int
    candidate_pool: int
    keyword_weight: float
    category_weight: float
    exclude_penalty: float


@dataclass(frozen=True)
class LlmConfig:
    enabled: bool
    provider: str
    base_url: str
    model: str
    api_key_env: str
    timeout_seconds: int


@dataclass(frozen=True)
class OutputConfig:
    report_dir: Path
    database_path: Path
    timezone: str


@dataclass(frozen=True)
class AppConfig:
    default_profile: str
    profiles: dict[str, ProfileConfig]
    ranking: RankingConfig
    llm: LlmConfig
    output: OutputConfig

    def get_profile(self, name: str | None = None) -> ProfileConfig:
        profile_name = name or self.default_profile
        if profile_name not in self.profiles:
            available = ", ".join(sorted(self.profiles))
            raise ValueError(f"Unknown profile '{profile_name}'. Available profiles: {available}")
        return self.profiles[profile_name]


def load_config(path: str | Path) -> AppConfig:
    config_path = Path(path).expanduser()
    with config_path.open("r", encoding="utf-8") as file:
        raw: dict[str, Any] = yaml.safe_load(file) or {}

    profiles_raw = raw.get("profiles")
    query = raw.get("query", {})
    ranking = raw.get("ranking", {})
    llm = raw.get("llm", {})
    output = raw.get("output", {})
    profiles = _load_profiles(raw, profiles_raw, query)
    default_profile = str(raw.get("default_profile") or next(iter(profiles)))
    base_dir = config_path.parent

    return AppConfig(
        default_profile=default_profile,
        profiles=profiles,
        ranking=RankingConfig(
            top_k=int(ranking.get("top_k", 5)),
            candidate_pool=int(ranking.get("candidate_pool", 20)),
            keyword_weight=float(ranking.get("keyword_weight", 2.0)),
            category_weight=float(ranking.get("category_weight", 1.0)),
            exclude_penalty=float(ranking.get("exclude_penalty", 4.0)),
        ),
        llm=LlmConfig(
            enabled=bool(llm.get("enabled", False)),
            provider=str(llm.get("provider", "openai-compatible")),
            base_url=str(llm.get("base_url", "https://api.openai.com/v1")).rstrip("/"),
            model=str(llm.get("model", "gpt-4o-mini")),
            api_key_env=str(llm.get("api_key_env", "OPENAI_API_KEY")),
            timeout_seconds=int(llm.get("timeout_seconds", 60)),
        ),
        output=OutputConfig(
            report_dir=_resolve_path(base_dir, output.get("report_dir", "reports")),
            database_path=_resolve_path(base_dir, output.get("database_path", "paper_radar.sqlite")),
            timezone=str(output.get("timezone", "Asia/Shanghai")),
        ),
    )


def _load_profiles(
    raw: dict[str, Any],
    profiles_raw: dict[str, Any] | None,
    legacy_query: dict[str, Any],
) -> dict[str, ProfileConfig]:
    if not profiles_raw:
        profiles_raw = {
            "default": {
                "display_name": "Default",
                **legacy_query,
            }
        }
    return {
        slug: _load_profile(slug, dict(profile_raw or {}), raw)
        for slug, profile_raw in profiles_raw.items()
    }


def _load_profile(slug: str, raw: dict[str, Any], root: dict[str, Any]) -> ProfileConfig:
    ranking_weights = raw.get("ranking_weights", {})
    llm_judge = raw.get("llm_judge", {})
    return ProfileConfig(
        slug=slug,
        display_name=str(raw.get("display_name", slug)),
        categories=list(raw.get("categories", [])),
        keywords=list(raw.get("keywords", [])),
        exclude_keywords=list(raw.get("exclude_keywords", [])),
        max_results=int(raw.get("max_results", root.get("query", {}).get("max_results", 80))),
        domain_boosts=_float_map(ranking_weights.get("domain_boosts", {})),
        reproducibility_boosts=_float_map(ranking_weights.get("reproducibility_boosts", {})),
        weak_signal_penalties=_float_map(ranking_weights.get("weak_signal_penalties", {})),
        llm_system_prompt=str(llm_judge.get("system_prompt", "")),
        llm_user_instructions=str(llm_judge.get("user_instructions", "")),
    )


def _float_map(raw: dict[str, Any]) -> dict[str, float]:
    return {str(key).lower(): float(value) for key, value in raw.items()}


def _resolve_path(base_dir: Path, value: Any) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else base_dir / path
