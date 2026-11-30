"""把知识库里的园艺指南 Markdown 安全地渲染为页面 HTML（不引入额外依赖）。"""
from __future__ import annotations

import html
import re

LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^\s)]+)\)")
BOLD_RE = re.compile(r"\*\*([^*]+)\*\*")
CODE_RE = re.compile(r"`([^`]+)`")
WIKI_RE = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")


def _inline(text: str) -> str:
    text = html.escape(text, quote=False)
    text = LINK_RE.sub(lambda m: f'<a href="{html.escape(m.group(2))}" target="_blank" rel="noopener">{m.group(1)}</a>', text)
    text = WIKI_RE.sub(lambda m: m.group(2) or m.group(1).split("/")[-1], text)
    text = BOLD_RE.sub(r"<strong>\1</strong>", text)
    text = CODE_RE.sub(r"<code>\1</code>", text)
    return text


def _table(lines: list[str]) -> str:
    rows = []
    for index, line in enumerate(lines):
        if index == 1 and re.match(r"^\|?[\s:|-]+\|?$", line):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        rows.append(cells)
    if not rows:
        return ""
    head, body = rows[0], rows[1:]
    out = ["<table><thead><tr>", *[f"<th>{_inline(cell)}</th>" for cell in head], "</tr></thead><tbody>"]
    for row in body:
        out.append("<tr>" + "".join(f"<td>{_inline(cell)}</td>" for cell in row) + "</tr>")
    out.append("</tbody></table>")
    return "".join(out)


def render_markdown(markdown: str) -> str:
    lines = markdown.splitlines()
    blocks: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
            index += 1
            continue
        if stripped.startswith("|"):
            table_lines = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                table_lines.append(lines[index])
                index += 1
            blocks.append(_table(table_lines))
            continue
        heading = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if heading:
            level = min(len(heading.group(1)) + 1, 6)
            blocks.append(f"<h{level}>{_inline(heading.group(2))}</h{level}>")
            index += 1
            continue
        if stripped.startswith(">"):
            quote = []
            while index < len(lines) and lines[index].strip().startswith(">"):
                quote.append(lines[index].strip().lstrip("> ").strip())
                index += 1
            blocks.append("<blockquote>" + _inline(" ".join(quote)) + "</blockquote>")
            continue
        if re.match(r"^[-*]\s+", stripped):
            items = []
            while index < len(lines) and re.match(r"^[-*]\s+", lines[index].strip()):
                items.append(_inline(re.sub(r"^[-*]\s+", "", lines[index].strip())))
                index += 1
            blocks.append("<ul>" + "".join(f"<li>{item}</li>" for item in items) + "</ul>")
            continue
        if re.match(r"^\d+[.、]\s+", stripped):
            items = []
            while index < len(lines) and re.match(r"^\d+[.、]\s+", lines[index].strip()):
                items.append(_inline(re.sub(r"^\d+[.、]\s+", "", lines[index].strip())))
                index += 1
            blocks.append("<ol>" + "".join(f"<li>{item}</li>" for item in items) + "</ol>")
            continue
        if stripped in {"---", "***"}:
            blocks.append("<hr>")
            index += 1
            continue
        paragraph = [stripped]
        index += 1
        while index < len(lines) and lines[index].strip() and not re.match(
                r"^(#{1,6}\s|\||>|[-*]\s|\d+[.、]\s|---$)", lines[index].strip()):
            paragraph.append(lines[index].strip())
            index += 1
        blocks.append("<p>" + _inline(" ".join(paragraph)) + "</p>")
    return "\n".join(blocks)
