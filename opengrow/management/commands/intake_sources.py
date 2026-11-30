from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from opengrow.intake import MAX_BYTES, parse_document, register_document
from opengrow.models import Intake, Source


class Command(BaseCommand):
    help = "Queue local agricultural source documents or process pending and failed jobs."

    def add_arguments(self, parser):
        parser.add_argument("files", type=Path, nargs="*")
        parser.add_argument("--source")
        parser.add_argument("--authorized", action="store_true")
        parser.add_argument("--parse", action="store_true")
        parser.add_argument("--retry", action="store_true")

    def handle(self, *args, **options):
        if options["files"]:
            if not options["source"] or not options["authorized"]:
                raise CommandError("提供来源标识，并以 --authorized 确认有权保存原文。")
            source = Source.objects.filter(pk=options["source"]).exclude(kind="portal").first()
            if not source:
                raise CommandError("资料索引不存在或是门户。")
            for path in options["files"]:
                try:
                    with path.open("rb") as handle:
                        job = register_document(source, path.name, handle.read(MAX_BYTES + 1))
                    self.stdout.write(f"{job.pk} · {job.name} · {job.phase}")
                except (OSError, ValidationError) as error:
                    raise CommandError(f"{path} · {error}") from error
        if options["parse"] or options["retry"]:
            states = ["received", "failed"] if options["retry"] else ["received"]
            jobs = Intake.objects.filter(phase__in=states).order_by("pk").values_list("pk", flat=True)
            failed = False
            for pk in list(jobs):
                job = parse_document(pk)
                self.stdout.write(f"{job.pk} · {job.phase} · {job.error}")
                failed |= job.phase == "failed"
            if failed:
                raise CommandError("部分资料解析失败，记录可在后台查阅。")
