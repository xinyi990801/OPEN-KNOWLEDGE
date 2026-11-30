import json
from functools import lru_cache

from django.conf import settings


CATALOGS = {
    "balcony-gardening": "阳台园艺作物",
    "ornamental-flowers": "观赏花卉",
    "farm-crops": "大田作物",
}


@lru_cache(maxsize=len(CATALOGS))
def catalog_keys(catalog):
    path = settings.BASE_DIR / "data" / f"catalog-{catalog}.json"
    return tuple(json.loads(path.read_text(encoding="utf-8")))


GARDENING_CATALOGS = {key: label for key, label in CATALOGS.items() if key != "farm-crops"}


@lru_cache(maxsize=1)
def gardening_scope():
    path = settings.BASE_DIR / "data" / "gardening-scope.json"
    return json.loads(path.read_text(encoding="utf-8"))




# Simple browse groups; no catalog/farm/ornamental layers.
CATEGORY_GROUPS = {
    "leafy": "叶菜类",
    "fruiting": "茄果类",
    "melon": "瓜类",
    "legume": "豆类",
    "root": "块茎类",
    "fruit": "水果类",
    "flower": "花卉类",
    "herb": "香草类",
    "other": "其他",
}
CATEGORY_GROUP_MEMBERS = {
    "leafy": {"叶菜类", "甘蓝及花菜类"},
    "fruiting": {"茄果类"},
    "melon": {"瓜类"},
    "legume": {"豆类"},
    "root": {"根茎薯芋类"},
    "fruit": {"水果类", "坚果作物"},
    "flower": {"草本花卉", "木本花卉", "藤本花卉", "观赏植物", "球根花卉", "兰科花卉", "观叶及多肉", "观赏水生植物"},
    "herb": {"葱蒜及香辛类"},
    "other": {"粮食作物", "油料作物", "纤维及糖料", "牧草及绿肥", "茶及饮料作物"},
}


FLOWER_GROUPS = {
    "herb": "草花",
    "woody": "木本花卉",
    "foliage": "观叶",
    "fruit": "观果",
    "whole": "全株",
}
FLOWER_FRUIT = {"calamondin", "kumquat"}
FLOWER_WHOLE = {"pickerelweed", "water-lily", "ornamental-lotus", "mimosa"}
FLOWERING_SUCCULENTS = {"kalanchoe", "holiday-cactus", "peace-lily"}
FLOWER_HERB_VINES = {"morning-glory", "black-eyed-susan-vine"}
FLOWER_WOODY_VINES = {"trumpet-vine", "honeysuckle", "wisteria", "clematis", "mandevilla"}


def flower_group_key(crop_key, category):
    if crop_key in FLOWER_FRUIT:
        return "fruit"
    if crop_key in FLOWER_WHOLE:
        return "whole"
    if crop_key in FLOWER_HERB_VINES or crop_key in FLOWERING_SUCCULENTS:
        return "herb"
    if crop_key in FLOWER_WOODY_VINES or category == "木本花卉":
        return "woody"
    if category == "观叶及多肉":
        return "foliage"
    return "herb"
