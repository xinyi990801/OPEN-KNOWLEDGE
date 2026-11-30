import hashlib
import io
from pathlib import Path

from bs4 import BeautifulSoup
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from pypdf import PdfReader

from .models import Intake

MAX_BYTES = 10 * 1024 * 1024


def register_document(source, name, raw):
    if source.access == "restricted":
        raise ValidationError("授权受限资料只保留索引。")
    if not raw or len(raw) > MAX_BYTES:
        raise ValidationError("文件必须介于 1 字节和 10 MB 之间。")
    if Path(name).suffix.lower() not in {".html", ".htm", ".pdf", ".txt", ".md"}:
        raise ValidationError("支持 HTML、PDF、TXT 和 Markdown。")
    return Intake.objects.get_or_create(source=source, digest=hashlib.sha256(raw).hexdigest(),
                                        defaults={"name": Path(name).name[:255], "raw": raw})[0]


def segments(name, raw):
    suffix = Path(name).suffix.lower()
    if suffix == ".pdf":
        pdf = PdfReader(io.BytesIO(raw))
        if pdf.is_encrypted:
            raise ValueError("该 PDF 需要授权解密。")
        if len(pdf.pages) > 250:
            raise ValueError("请将文档拆分为最多 250 页的文件。")
        result = [{"locator": f"第 {index} 页", "text": (page.extract_text() or "").strip()[:16000]}
                  for index, page in enumerate(pdf.pages, 1)]
    elif suffix in {".html", ".htm"}:
        html = BeautifulSoup(raw, "html.parser")
        for element in html.select("script, style, nav, header, footer, noscript, form"):
            element.decompose()
        content = html.select_one("article, main, .TRS_Editor, #zoom") or html
        result = [{"locator": f"段落 {index}", "text": line[:16000]} for index, line in
                  enumerate(content.stripped_strings, 1) if line.strip()]
    else:
        result = [{"locator": f"行 {index}", "text": line.strip()[:16000]} for index, line in
                  enumerate(raw.decode("utf-8-sig").splitlines(), 1) if line.strip()]
    if not any(part["text"] for part in result):
        raise ValueError("没有可提取文本。扫描 PDF 需要先提供合法取得的 OCR 文本。")
    return result[:5000]


@transaction.atomic
def parse_document(record_id):
    record = Intake.objects.select_for_update().get(pk=record_id)
    if record.phase == "parsed":
        return record
    record.attempts += 1
    try:
        record.parsed = segments(record.name, bytes(record.raw))
        record.phase, record.error = "parsed", ""
    except Exception as error:
        record.phase, record.error = "failed", str(error)[:2000]
    record.history = [*record.history, {"time": timezone.now().isoformat(), "phase": record.phase,
                                        "error": record.error, "attempt": record.attempts}]
    record.save(update_fields=["attempts", "parsed", "phase", "error", "history"])
    return record
