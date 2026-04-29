from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from html import escape
from pathlib import Path
import re


LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")


@dataclass
class PaperCard:
    title: str
    arxiv: str = ""
    pdf: str = ""
    official: str = ""
    code: str = ""
    authors: str = ""
    categories: str = ""
    score: str = ""
    reasons: str = ""
    summary: str = ""


@dataclass
class ReportData:
    date: str
    profile: str = ""
    topic: str = ""
    keywords: str = ""
    generated_at: str = ""
    papers: list[PaperCard] = field(default_factory=list)


def build_dashboard(report_dir: Path, output_path: Path | None = None) -> Path:
    report_dir.mkdir(parents=True, exist_ok=True)
    reports = [
        _parse_report(path)
        for path in sorted(report_dir.glob("*/*.md"), reverse=True)
    ]
    reports = [report for report in reports if report.papers]
    output = output_path or report_dir / "index.html"
    output.write_text(_render_html(reports), encoding="utf-8")
    return output


def _parse_report(path: Path) -> ReportData:
    lines = path.read_text(encoding="utf-8").splitlines()
    data = ReportData(date=path.stem)
    current: PaperCard | None = None

    for line in lines:
        if line.startswith("目标日期:"):
            data.date = line.split(":", 1)[1].strip()
        elif line.startswith("Profile:"):
            data.profile = line.split(":", 1)[1].strip()
        elif line.startswith("研究方向:"):
            data.topic = line.split(":", 1)[1].strip()
        elif line.startswith("检索关键词:"):
            data.keywords = line.split(":", 1)[1].strip()
        elif line.startswith("生成时间:"):
            data.generated_at = line.split(":", 1)[1].strip()
        elif line.startswith("### "):
            if current:
                data.papers.append(current)
            title = line.split(". ", 1)[1] if ". " in line else line.removeprefix("### ").strip()
            current = PaperCard(title=title)
        elif current and line.startswith("- arXiv:"):
            current.arxiv = _link_or_text(line.split(":", 1)[1].strip())
        elif current and line.startswith("- PDF:"):
            current.pdf = line.split(":", 1)[1].strip()
        elif current and line.startswith("- 官方网址/项目页:"):
            current.official = line.split(":", 1)[1].strip()
        elif current and line.startswith("- 开源代码:"):
            current.code = line.split(":", 1)[1].strip()
        elif current and line.startswith("- 作者:"):
            current.authors = line.split(":", 1)[1].strip()
        elif current and line.startswith("- 类别:"):
            current.categories = line.split(":", 1)[1].strip()
        elif current and line.startswith("- 分数:"):
            current.score = line.split(":", 1)[1].strip()
        elif current and line.startswith("- 入选理由:"):
            current.reasons = line.split(":", 1)[1].strip()
        elif current and line.startswith("- **核心摘要**:"):
            current.summary = line.split(":", 1)[1].strip()

    if current:
        data.papers.append(current)
    return data


def _link_or_text(value: str) -> str:
    match = LINK_RE.search(value)
    if not match:
        return value
    return f'<a href="{escape(match.group(2))}">{escape(match.group(1))}</a>'


def _render_html(reports: list[ReportData]) -> str:
    latest = reports[0] if reports else ReportData(date="N/A")
    total_papers = sum(len(report.papers) for report in reports)
    open_code_count = sum(
        1
        for report in reports
        for paper in report.papers
        if "未在 arXiv 摘要中发现" not in paper.code
    )
    generated_at = datetime.now().isoformat(timespec="seconds")

    report_sections = "\n".join(_render_report(report) for report in reports)
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Paper Radar Dashboard</title>
  <style>
    :root {{
      color-scheme: light dark;
      --bg: #f7f7f4;
      --panel: #ffffff;
      --text: #1f2933;
      --muted: #667085;
      --line: #d8d8d2;
      --accent: #2458a6;
      --chip: #edf2f7;
    }}
    @media (prefers-color-scheme: dark) {{
      :root {{
        --bg: #111315;
        --panel: #181b1f;
        --text: #f1f5f9;
        --muted: #aab4c0;
        --line: #30363d;
        --accent: #8ab4f8;
        --chip: #222832;
      }}
    }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: var(--bg);
      color: var(--text);
    }}
    main {{
      max-width: 1120px;
      margin: 0 auto;
      padding: 40px 20px 64px;
    }}
    header {{
      margin-bottom: 28px;
    }}
    h1 {{
      margin: 0 0 10px;
      font-size: 30px;
      letter-spacing: -0.03em;
    }}
    h2 {{
      margin: 34px 0 14px;
      font-size: 22px;
    }}
    h3 {{
      margin: 0 0 12px;
      font-size: 18px;
      line-height: 1.35;
    }}
    a {{
      color: var(--accent);
      text-decoration: none;
    }}
    a:hover {{
      text-decoration: underline;
    }}
    .subtitle {{
      color: var(--muted);
      max-width: 760px;
      line-height: 1.6;
    }}
    .stats {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 12px;
      margin: 24px 0 8px;
    }}
    .stat {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 14px;
      padding: 16px;
    }}
    .stat strong {{
      display: block;
      font-size: 24px;
      margin-bottom: 4px;
    }}
    .stat span {{
      color: var(--muted);
      font-size: 13px;
    }}
    .report-meta {{
      color: var(--muted);
      font-size: 14px;
      line-height: 1.6;
      margin-bottom: 16px;
    }}
    .paper-grid {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 16px;
    }}
    .paper {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 16px;
      padding: 18px;
    }}
    .paper-meta, .links {{
      color: var(--muted);
      font-size: 13px;
      line-height: 1.6;
    }}
    .score {{
      display: inline-block;
      margin: 4px 0 10px;
      padding: 4px 9px;
      border-radius: 999px;
      background: var(--chip);
      font-size: 13px;
      color: var(--text);
    }}
    .reason {{
      margin-top: 12px;
      font-size: 14px;
      line-height: 1.55;
    }}
    .summary {{
      color: var(--muted);
      font-size: 14px;
      line-height: 1.65;
      margin-top: 10px;
    }}
    @media (max-width: 820px) {{
      .stats, .paper-grid {{
        grid-template-columns: 1fr;
      }}
    }}
  </style>
</head>
<body>
  <main>
    <header>
      <h1>Paper Radar</h1>
      <p class="subtitle">按日期抓取 arXiv 指定研究方向论文，展示分数、入选理由、项目页、开源代码和摘要。当前内容由你的 config.yaml profile 决定。</p>
      <section class="stats">
        <div class="stat"><strong>{escape(str(len(reports)))}</strong><span>报告数</span></div>
        <div class="stat"><strong>{escape(str(total_papers))}</strong><span>推荐论文</span></div>
        <div class="stat"><strong>{escape(str(open_code_count))}</strong><span>发现代码链接</span></div>
        <div class="stat"><strong>{escape(latest.date)}</strong><span>最新报告</span></div>
      </section>
      <p class="report-meta">Dashboard generated at {escape(generated_at)}</p>
    </header>
    {report_sections or '<p class="subtitle">No reports found. Run the radar first.</p>'}
  </main>
</body>
</html>
"""


def _render_report(report: ReportData) -> str:
    cards = "\n".join(_render_paper(paper) for paper in report.papers)
    return f"""<section>
  <h2>{escape(report.date)} · {escape(report.profile or "default")}</h2>
  <div class="report-meta">
    <div><strong>Profile:</strong> {escape(report.profile or "default")}</div>
    <div><strong>研究方向:</strong> {escape(report.topic)}</div>
    <div><strong>关键词:</strong> {escape(report.keywords)}</div>
    <div><strong>生成时间:</strong> {escape(report.generated_at)}</div>
  </div>
  <div class="paper-grid">
    {cards}
  </div>
</section>"""


def _render_paper(paper: PaperCard) -> str:
    return f"""<article class="paper">
  <h3>{escape(paper.title)}</h3>
  <div class="score">{escape(paper.score)}</div>
  <div class="paper-meta">
    <div><strong>arXiv:</strong> {paper.arxiv}</div>
    <div><strong>PDF:</strong> {_render_url(paper.pdf)}</div>
    <div><strong>作者:</strong> {escape(paper.authors)}</div>
    <div><strong>类别:</strong> {escape(paper.categories)}</div>
  </div>
  <div class="links">
    <div><strong>项目页:</strong> {_render_markdown_links(paper.official)}</div>
    <div><strong>代码:</strong> {_render_markdown_links(paper.code)}</div>
  </div>
  <div class="reason"><strong>入选理由:</strong> {escape(paper.reasons)}</div>
  <div class="summary">{escape(_truncate(paper.summary, 520))}</div>
</article>"""


def _render_url(url: str) -> str:
    if not url or url == "N/A":
        return "N/A"
    return f'<a href="{escape(url)}">{escape(url)}</a>'


def _render_markdown_links(value: str) -> str:
    if not value:
        return ""
    if "未在 arXiv 摘要中发现" in value:
        return escape(value)
    rendered = escape(value)
    for label, url in LINK_RE.findall(value):
        rendered = rendered.replace(
            escape(f"[{label}]({url})"),
            f'<a href="{escape(url)}">{escape(label)}</a>',
        )
    return rendered


def _truncate(value: str, limit: int) -> str:
    if len(value) <= limit:
        return value
    return value[: limit - 1].rstrip() + "..."
