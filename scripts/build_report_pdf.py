"""Render docs/report/REPORT.md to docs/report/REPORT.pdf with headless Chrome (no network, no extra packages).

usage: python scripts/build_report_pdf.py [--out docs/report/REPORT.pdf] [--max-pages 10]

A small Markdown converter for the constructs the report uses (headings, paragraphs, tables, lists, code fences,
blockquotes, bold, inline code, links). It prints the page count and exits 1 when the PDF is over the page limit
(the assignment allows at most 10 pages, screenshots excluded).
"""

from __future__ import annotations

import argparse
import html
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = """
@page { size: A4; margin: 14mm 13mm; }
body { font-family: "DejaVu Sans", Arial, sans-serif; font-size: 8.6pt; line-height: 1.32; color: #111; }
h1 { font-size: 15pt; margin: 0 0 6pt; } h2 { font-size: 11.5pt; margin: 10pt 0 4pt; border-bottom: 1px solid #999; }
h3 { font-size: 9.6pt; margin: 8pt 0 3pt; } p { margin: 3pt 0; } ul, ol { margin: 3pt 0 3pt 14pt; padding: 0; }
code { font-family: "DejaVu Sans Mono", monospace; font-size: 7.6pt; background: #f1f1f1; padding: 0 2px; }
pre { background: #f4f4f4; padding: 4pt; font-size: 7.4pt; white-space: pre-wrap; margin: 4pt 0; }
pre code { background: none; padding: 0; } blockquote { margin: 4pt 0; padding: 2pt 8pt; border-left: 3px solid #bbb; color: #333; }
table { border-collapse: collapse; margin: 4pt 0; width: 100%; font-size: 7.6pt; }
th, td { border: 1px solid #aaa; padding: 1.5pt 3pt; vertical-align: top; } th { background: #eee; }
a { color: #0a3d91; text-decoration: none; } img { max-width: 100%; display: block; margin: 4pt auto; }
"""


BASE = ROOT / "docs" / "report"


def inline(text: str) -> str:
    text = html.escape(text, quote=False)
    text = re.sub(
        r"!\[([^\]]*)\]\(([^)\s]+)\)",
        lambda m: f'<img alt="{m.group(1)}" src="{(BASE / m.group(2)).as_uri()}">',
        text,
    )
    text = re.sub(r"`([^`]+)`", lambda m: f"<code>{m.group(1)}</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*([^*\s][^*]*)\*(?![\w*])", r"<em>\1</em>", text)
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2">\1</a>', text)
    return text


def cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def convert(markdown: str) -> str:
    out: list[str] = []
    lines = markdown.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            block = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                block.append(lines[i])
                i += 1
            out.append("<pre><code>" + html.escape("\n".join(block)) + "</code></pre>")
            i += 1
        elif re.match(r"^#{1,3} ", line):
            level = len(line) - len(line.lstrip("#"))
            out.append(f"<h{level}>{inline(line[level + 1 :])}</h{level}>")
            i += 1
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append(lines[i])
                i += 1
            head = cells(rows[0])
            body = [cells(r) for r in rows[2:]] if len(rows) > 1 else []
            t = "<table><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr>"
            for r in body:
                t += "<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>"
            out.append(t + "</table>")
        elif line.startswith("> "):
            quote = []
            while i < len(lines) and lines[i].startswith(">"):
                quote.append(lines[i].lstrip("> "))
                i += 1
            out.append("<blockquote>" + inline(" ".join(quote)) + "</blockquote>")
        elif re.match(r"^(- |\d+\. )", line):
            ordered = bool(re.match(r"^\d+\. ", line))
            tag = "ol" if ordered else "ul"
            items = []
            while i < len(lines) and re.match(r"^(- |\d+\. )", lines[i]):
                item = re.sub(r"^(- |\d+\. )", "", lines[i])
                i += 1
                while i < len(lines) and lines[i].startswith("  ") and lines[i].strip():
                    item += " " + lines[i].strip()
                    i += 1
                items.append(f"<li>{inline(item)}</li>")
            out.append(f"<{tag}>" + "".join(items) + f"</{tag}>")
        elif line.strip() == "":
            i += 1
        else:
            para = [line]
            i += 1
            while (
                i < len(lines)
                and lines[i].strip()
                and not re.match(r"^(#{1,3} |\||> |- |\d+\. |```)", lines[i])
            ):
                para.append(lines[i])
                i += 1
            out.append("<p>" + inline(" ".join(para)) + "</p>")
    return (
        "<!doctype html><meta charset=utf-8><title>Idea Generator with Go / No-Go: final report</title><style>"
        + CSS
        + "</style>"
        + "\n".join(out)
    )


def chrome() -> str:
    for name in ("google-chrome", "chromium", "chromium-browser"):
        path = shutil.which(name)
        if path:
            return path
    sys.exit("no Chrome or Chromium found")


def pages(pdf: Path) -> int:
    data = pdf.read_bytes()
    counts = [int(m) for m in re.findall(rb"/Type\s*/Pages[^>]*?/Count\s+(\d+)", data)]
    return max(counts) if counts else len(re.findall(rb"/Type\s*/Page[^s]", data))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=ROOT / "docs/report/REPORT.md")
    parser.add_argument("--out", type=Path, default=ROOT / "docs/report/REPORT.pdf")
    parser.add_argument("--max-pages", type=int, default=10)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "report.html"
        page.write_text(convert(args.source.read_text(encoding="utf-8")), encoding="utf-8")
        subprocess.run(
            [
                chrome(),
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--no-pdf-header-footer",
                f"--print-to-pdf={args.out}",
                page.as_uri(),
            ],
            check=True,
            capture_output=True,
            timeout=120,
        )
    n = pages(args.out)
    print(f"{args.out}: {n} pages (limit {args.max_pages})")
    return 0 if n <= args.max_pages else 1


if __name__ == "__main__":
    sys.exit(main())
