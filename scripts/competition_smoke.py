import argparse
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
from urllib.parse import urlencode
from uuid import uuid4

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description="Run the OpenGrow contest walkthrough on a temporary SQLite copy.")
parser.add_argument("--database", type=Path, default=root / "opengrow.sqlite3")
database = parser.parse_args().database.resolve()
sys.path.insert(0, str(root))

with tempfile.TemporaryDirectory(prefix="opengrow-competition-") as tmp:
    shadow = Path(tmp) / "demo.sqlite3"
    with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True) as original, sqlite3.connect(shadow) as target:
        original.backup(target)
    os.environ.pop("DATABASE_URL", None)
    os.environ["OPENGROW_SQLITE"] = str(shadow)
    os.environ["DJANGO_SETTINGS_MODULE"] = "opengrow.settings"

    import django
    django.setup()
    from django.contrib.auth import get_user_model
    from django.test import Client
    from django.test.utils import setup_test_environment
    setup_test_environment()
    from django.urls import reverse
    from django.utils import timezone
    from opengrow.models import (Contribution, Crop, Evidence, GrowingCycle, GrowingOperation, GrowingSite,
                                 HarvestBatch, HarvestListing, HarvestOrder, Protocol, Source, Trial, Version)
    from opengrow.management.commands.seed_opengrow import DEMO_IDS

    original_counts = {m.__name__: m.objects.count() for m in (Crop, Source, Protocol, Version, Evidence, Trial,
                                                               Contribution, HarvestBatch, HarvestListing, HarvestOrder)}
    print("资料库快照", original_counts)
    tag = uuid4().hex[:8]
    users = get_user_model().objects
    grower = users.create_user(f"demo-grower-{tag}")
    buyer = users.create_user(f"demo-buyer-{tag}")
    reviewer = users.create_user(f"demo-review-{tag}", is_staff=True)
    nologin = Client(HTTP_HOST="localhost")
    farmer = Client(HTTP_HOST="localhost")
    customer = Client(HTTP_HOST="localhost")
    review = Client(HTTP_HOST="localhost")
    farmer.force_login(grower)
    customer.force_login(buyer)
    review.force_login(reviewer)
    trace = []

    def passed(label, detail):
        trace.append((label, detail))
        print("通过", label, detail)

    def response(client, url, data=None, status=200, contains=None):
        r = client.get(url) if data is None else client.post(url, data)
        assert r.status_code == status, (url, r.status_code, r.context["form"].errors.as_text() if r.context and "form" in r.context else r.text[:700])
        if contains:
            assert contains in r.text, (url, contains)
        return r

    def view(name, *args, **query):
        url = reverse(name, args=args)
        return f"{url}?{urlencode(query)}" if query else url

    response(nologin, view("home"), contains="选择阳台或农场")
    response(nologin, view("balcony", city="杭州", month=9, sun=6, goals="beauty", plan="strawberry"),
             contains="草莓 · 这套怎么种")
    response(nologin, view("balcony", city="杭州", month=9, sun=0), contains="没有匹配")
    passed("阳台地图选种", "杭州条件匹配草莓，低光条件显示无匹配。")

    base = Protocol.objects.get(pk=DEMO_IDS[0]).versions.get(number=1)
    assert base.evidence.filter(field="timing.sowing_window").exists()
    response(nologin, view("version", base.protocol_id, base.number), contains="北京市农业技术推广站")
    assert response(nologin, view("export", base.protocol_id, base.number, "json")).json()["protocol_id"] == str(base.protocol_id)
    passed("知识方案与出处", "打开京郊结球生菜 v1，核对字段证据并导出 OGP。")

    response(farmer, view("growing_site_new"), {"kind":"farm", "name":"演练一号地块", "province":"北京市",
                                                       "city":"北京市", "has_rain_shelter":"unknown"}, 302)
    site = GrowingSite.objects.get(owner=grower)
    response(farmer, view("growing_site", site.pk, crop="lettuce"), contains="复制并开始一茬")
    create = response(farmer, view("copy", base.protocol_id, base.number, growing_site=site.pk),
                      {"title":"演练生菜自种法", "region":"北京市", "description":"演练地块，非实际种植"}, 302)
    personal = Protocol.objects.get(owner=grower, method_id="personal")
    assert personal.parent_id == base.pk and personal.visibility == "private"
    version = personal.versions.first()
    today = timezone.localdate().isoformat()
    response(farmer, create["Location"], {"version":version.pk,"started_on":today}, 302)
    cycle = GrowingCycle.objects.get(site=site)
    response(nologin, view("version", personal.pk, version.number), status=404)
    passed("版本复制与种植周期", "个人 v1 绑定公开来源 v1、私密地块与本茬。")

    response(farmer, view("growing_operation_new", cycle.pk), {"practice":"compost", "occurred_on":today,
             "input_name":"演练用成熟堆肥", "observation":"演练，非真实投入"}, 302)
    response(farmer, view("growing_operation_new", cycle.pk), {"practice":"chemical","occurred_on":today},
             contains="请按实际产品标签填写")
    response(farmer, view("trial", personal.pk, version.number, cycle=cycle.pk),
             {"date":today,"outcome":"mixed","observation":"演练：记录了批次结果，未进行真实试种。"}, 302)
    trial = Trial.objects.get(cycle=cycle)
    assert GrowingOperation.objects.filter(cycle=cycle).count() == 1
    passed("农事与实践", "堆肥记录和实践绑定本茬，缺登记信息的化学防治记录被拒绝。")

    change = "顺义、大兴、通州等京郊中南部平原区"
    response(farmer, view("supplement", base.protocol_id, base.number),
             {"field":"region.regional_description","value":json.dumps(change, ensure_ascii=False),
              "reason":"演练：按原文二、茬口安排明确地域范围。"}, 302)
    item = Contribution.objects.get(author=grower)
    assert item.base_id == base.pk and item.status == "pending"
    response(review, view("review", item.pk), {"decision":"accept","note":"演练：原文支持地域描述。",
             "source":"beijing-lettuce","locator":"二、茬口安排"}, 302)
    item.refresh_from_db()
    assert item.status == "accepted" and item.result.previous_id == base.pk
    assert item.result.number == base.number + 1 and item.result.document["region"]["regional_description"] == change
    assert item.result.document["verification"]["verification_status"] == "unverified"
    response(nologin, view("version", base.protocol_id, base.number), contains="顺义、大兴、通州等")
    response(nologin, view("version", base.protocol_id, item.result.number), contains="与 v1 的差异")
    passed("社区反馈与版本迭代", "审核采纳补充生成 v2，原 v1 仍可读，v2 继续待专业审核、未实践验证。")

    url = view("new_harvest", trial.pk)
    token = uuid4()
    response(farmer, url, {"submission":token,"date":today,"quantity":4,"unit":"bag","harvested":True}, 302)
    batch = HarvestBatch.objects.get(trial=trial)
    response(farmer, view("new_listing", batch.pk),
             {"title":"演练采收批次","region":"北京市","quantity":3,"unit_price":"5.50"}, 302)
    listing = HarvestListing.objects.get(batch=batch)
    payload = {"submission":uuid4(),"quantity":2,"contact":"演练联系字段，无真实联系方式"}
    checkout = view("listing_checkout", listing.pk)
    placed = response(customer, checkout, payload, 302)
    assert response(customer, checkout, payload, 302)["Location"] == placed["Location"]
    response(customer, checkout, {**payload,"submission":uuid4()}, 400, "库存不足")
    order = HarvestOrder.objects.get(listing=listing)
    assert str(order.total) == "11.00"
    response(nologin, view("listing", listing.pk))
    response(farmer, view("harvest_order_action", order.pk), {"action":"confirm","handover":"演练：自提"}, 302)
    response(farmer, view("harvest_order_action", order.pk), {"action":"complete"}, 302)
    order.refresh_from_db()
    listing.refresh_from_db()
    assert order.status == "completed" and listing.remaining == 1
    passed("真实批次结构与订单演练", "4 袋采收、上架 3 袋、演练下单 2 袋并完成交付，库存余 1 袋。没有支付。")
    assert len(trace) == 6
