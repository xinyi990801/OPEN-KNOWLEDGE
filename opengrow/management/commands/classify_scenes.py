from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import OuterRef, Subquery

from opengrow.models import Protocol, Source, Version
from opengrow.protocols import home_gardening_conditions, production_conditions

# 大田场景（field）来源 key：露地/设施大田规程、粮食/经济作物、大田香草蔬菜标准
# 其余来源默认阳台/小院（balcony），不在此列。
FIELD_SOURCE_KEYS = {
    # 蔬菜露地/设施大田标准与指导
    "anhui-lettuce", "beijing-lettuce", "beijing-seedlings", "beijing-cucumber-spring",
    "beijing-fruiting-vegetables", "fumin-lettuce", "hebei-green-bean",
    "hubei-bok-choy-annual", "jilin-daikon", "shijiazhuang-napa", "anhui-water-spinach",
    "hz-db3301-1053-facility-protection", "weifang-kale", "nmg-kale-guide",
    "xiamen-cucumber-096", "xiamen-pepper-005", "xiamen-spinach", "xiamen-tomato-004",
    "zj-db33-2211-cherry-tomato", "zj-strawberry-2256",
    "r3-broccoli", "r3-cabbage", "r3-carrot", "r3-cauliflower", "r3-celery", "r3-garlic",
    "r3-garlic-chives", "r3-potato", "r3-pumpkin", "r3-stem-lettuce", "r3-sweet-pepper",
    "r3-welsh-onion", "r3-yardlong-bean",
    # 香草蔬菜大田露地标准（与阳台盆栽来源区分）
    "hlj-mint-db23-3035", "gz-mint-guide", "caas-basil", "jiangxi-cilantro",
    "hunan-perilla-hnz284", "hunan-perilla-db43-3052", "anhui-scallion-db34",
    "hubei-scallion-db42", "shanxi-cilantro-db14",
    # 粮食/经济作物
    "natesc-maize-soy-2026", "natesc-wheat-autumn-2025", "natesc-winter-rape-2026",
    "wuchang-rice-gb-2024", "moa-summer-vegetables-2024", "hubei-autumn-vegetables",
    "wuxi-autumn-vegetables",
    # 地理标志大田经济作物
    "korla-pear-clean-db65", "cnipa-zhangshugang-pepper",
}

# 门户平台来源：中性，归阳台/小院（平台主要服务家庭种植）
PORTAL_KEYS = {"agri-cn", "bj-floral-standards-index", "local-standards", "moa-crops", "samr"}


class Command(BaseCommand):
    help = "按场景（阳台/小院 vs 大田）分类来源与协议。"

    def add_arguments(self, parser):
        parser.add_argument("--protocols-only", action="store_true")

    @transaction.atomic
    def handle(self, *args, **options):
        if not options["protocols_only"]:
            field_sources = Source.objects.filter(key__in=FIELD_SOURCE_KEYS)
            field_sources.update(scene=Source.Scene.FIELD)
            Source.objects.exclude(key__in=FIELD_SOURCE_KEYS).update(scene=Source.Scene.BALCONY)

        latest_id = Version.objects.filter(protocol_id=OuterRef("protocol_id")).order_by("-number").values("pk")[:1]
        latest = Version.objects.filter(protocol__method_id="scientific", pk=Subquery(latest_id))
        garden_ids = latest.filter(home_gardening_conditions()).values("protocol_id")
        field_ids = latest.filter(production_conditions()).exclude(home_gardening_conditions()).values("protocol_id")
        garden_count = Protocol.objects.filter(pk__in=garden_ids).exclude(scene=Protocol.Scene.BALCONY).update(
            scene=Protocol.Scene.BALCONY,
        )
        field_count = Protocol.objects.filter(pk__in=field_ids).exclude(scene=Protocol.Scene.FIELD).update(
            scene=Protocol.Scene.FIELD,
        )
        unknown_ids = latest.exclude(protocol_id__in=garden_ids).exclude(protocol_id__in=field_ids).values("protocol_id")
        unknown_count = Protocol.objects.filter(pk__in=unknown_ids).exclude(scene="").update(scene="")
        self.stdout.write(
            f"更正场景：阳台／小院 {garden_count} 份，旧生产资料 {field_count} 份，待确认 {unknown_count} 份。"
        )
