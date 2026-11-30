"""Create a small, idempotent farmer Q&A demo for the community page."""
from datetime import date

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from opengrow.models import (CommunityHelpReply, CommunityHelpRequest, ContributorLedger,
                             Crop, Trial, Version)


QUESTION = "番茄叶子发黄，叶背有一层小白虫，叶子还黏黏的，怎么办？我只有阳台盆栽，不想一上来就喷药。"
ANSWER = (
    "先别整片喷药，按这个顺序试：\n"
    "1. 把这盆移开，和其他菜隔开，拍整株、叶背和嫩梢。\n"
    "2. 黄板插在盆边，湿布或棉签把叶背的虫擦掉；剪掉最严重的虫叶，装袋扔掉。\n"
    "3. 通风、降低湿度，暂时别追氮肥；连续 3–5 天早上检查一次。\n"
    "4. 如果还在扩散，再确认是蚜虫、白粉虱还是红蜘蛛，核对产品标签是否登记番茄和这个虫，按采收安全间隔用。\n"
    "5. 把照片和处理过程发回社区，别人也能判断。"
)


class Command(BaseCommand):
    help = "Create a farmer question, a helpful reply, and interaction points (idempotent)."

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        farmer, _ = User.objects.get_or_create(
            username="nongyou-alan", defaults={"first_name": "农友阿兰", "email": ""})
        helper, _ = User.objects.get_or_create(
            username="laozhou-help", defaults={"first_name": "老周", "email": ""})
        crop = Crop.objects.filter(pk="tomato").first() or Crop.objects.first()
        if not crop:
            self.stderr.write("No crops found; run seed_opengrow first.")
            return
        version = Version.objects.filter(protocol__crop=crop).first()
        if not version:
            self.stderr.write(f"No protocol version for {crop.pk}; run seed_opengrow first.")
            return
        trial, _ = Trial.objects.get_or_create(
            author=farmer, version=version, date=timezone.localdate(),
            defaults={"observation_items": ["leaf-damage"],
                      "observation": "阳台盆栽番茄，叶背有小白虫，叶片发黄、发黏。"})
        request, _ = CommunityHelpRequest.objects.get_or_create(
            trial=trial, defaults={"question": QUESTION})
        if request.question != QUESTION:
            request.question = QUESTION
            request.save(update_fields=["question"])
        reply, _ = CommunityHelpReply.objects.get_or_create(
            help_request=request, author=helper, defaults={"message": ANSWER})
        if reply.message != ANSWER:
            reply.message = ANSWER
            reply.save(update_fields=["message"])
        if not reply.is_helpful:
            reply.is_helpful = True
            reply.save(update_fields=["is_helpful"])
        ContributorLedger.objects.get_or_create(
            user=helper, action=ContributorLedger.Action.CONTRIBUTION,
            target_kind="community_reply", target_id=str(reply.pk),
            defaults={"points": 10, "note": "农友问答被标记有用"})
        self.stdout.write(self.style.SUCCESS(
            f"Demo ready: question #{request.pk}, reply #{reply.pk}, +10 points for {helper.first_name}."))
