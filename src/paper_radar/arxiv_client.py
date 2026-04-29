from __future__ import annotations

from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo
from urllib.parse import quote, urlencode
from urllib.request import urlopen
import re
import xml.etree.ElementTree as ET

from .models import Paper


ATOM_NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
API_URL = "https://export.arxiv.org/api/query"
URL_RE = re.compile(r"https?://[^\s)\]}>,;]+")
CODE_HOSTS = ("github.com", "gitlab.com", "bitbucket.org", "huggingface.co")


def fetch_papers_for_date(
    categories: list[str],
    keywords: list[str],
    target_date: date,
    timezone: str,
    max_results: int,
) -> list[Paper]:
    start_utc, end_utc = _date_window_utc(target_date, timezone)
    query = _build_query(categories, keywords, start_utc, end_utc)
    params = urlencode(
        {
            "search_query": query,
            "start": 0,
            "max_results": max_results,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
        }
    )
    with urlopen(f"{API_URL}?{params}", timeout=30) as response:
        body = response.read()

    papers = [_parse_entry(entry) for entry in ET.fromstring(body).findall("atom:entry", ATOM_NS)]
    local_zone = ZoneInfo(timezone)
    return [paper for paper in papers if paper.published.astimezone(local_zone).date() == target_date]


def _build_query(
    categories: list[str],
    keywords: list[str],
    start_utc: datetime,
    end_utc: datetime,
) -> str:
    parts: list[str] = []
    if categories:
        parts.append("(" + " OR ".join(f"cat:{category}" for category in categories) + ")")
    if keywords:
        keyword_parts = [f'all:"{keyword}"' if " " in keyword else f"all:{keyword}" for keyword in keywords]
        parts.append("(" + " OR ".join(keyword_parts) + ")")
    date_range = f"submittedDate:[{start_utc:%Y%m%d%H%M} TO {end_utc:%Y%m%d%H%M}]"
    parts.append(date_range)
    return " AND ".join(parts) if parts else "all:*"


def _date_window_utc(target_date: date, timezone: str) -> tuple[datetime, datetime]:
    local_zone = ZoneInfo(timezone)
    start = datetime.combine(target_date, time.min, tzinfo=local_zone)
    end = datetime.combine(target_date, time.max, tzinfo=local_zone)
    return start.astimezone(UTC), end.astimezone(UTC)


def _parse_entry(entry: ET.Element) -> Paper:
    raw_id = _text(entry, "atom:id")
    arxiv_id_with_version = raw_id.rsplit("/", 1)[-1]
    arxiv_id, version = _split_version(arxiv_id_with_version)
    links = entry.findall("atom:link", ATOM_NS)
    pdf_url = next((link.attrib["href"] for link in links if link.attrib.get("title") == "pdf"), "")
    categories = [category.attrib["term"] for category in entry.findall("atom:category", ATOM_NS)]
    primary = entry.find("arxiv:primary_category", ATOM_NS)
    summary = _clean(_text(entry, "atom:summary"))
    official_urls, code_urls = _extract_external_urls(summary)

    return Paper(
        arxiv_id=arxiv_id,
        version=version,
        title=_clean(_text(entry, "atom:title")),
        authors=[_clean(_text(author, "atom:name")) for author in entry.findall("atom:author", ATOM_NS)],
        summary=summary,
        categories=categories,
        published=_parse_time(_text(entry, "atom:published")),
        updated=_parse_time(_text(entry, "atom:updated")),
        abs_url=f"https://arxiv.org/abs/{quote(arxiv_id_with_version)}",
        pdf_url=pdf_url,
        official_urls=official_urls,
        code_urls=code_urls,
        primary_category=primary.attrib.get("term", "") if primary is not None else "",
    )


def _split_version(arxiv_id_with_version: str) -> tuple[str, str]:
    if "v" not in arxiv_id_with_version:
        return arxiv_id_with_version, ""
    base, version = arxiv_id_with_version.rsplit("v", 1)
    return base, f"v{version}"


def _parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _text(element: ET.Element, path: str) -> str:
    child = element.find(path, ATOM_NS)
    return child.text or "" if child is not None else ""


def _clean(value: str) -> str:
    return " ".join(value.split())


def _extract_external_urls(text: str) -> tuple[list[str], list[str]]:
    official_urls: list[str] = []
    code_urls: list[str] = []
    for raw_url in URL_RE.findall(text):
        url = raw_url.rstrip(".")
        if "arxiv.org" in url:
            continue
        target = code_urls if any(host in url.lower() for host in CODE_HOSTS) else official_urls
        if url not in target:
            target.append(url)
    return official_urls, code_urls
