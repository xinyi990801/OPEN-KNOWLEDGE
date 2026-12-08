"""A small, explicitly-labelled 'try one bed' experience.

This is not a farming simulator and its output is not a real harvest record.
It reuses the product's crop facts to walk a first-time visitor through the
seven decisions that matter in a real planting cycle. Every page links back to
the source-backed crop page before the user can start a real plan.
"""
from __future__ import annotations

SIM_CROPS = {
    "lettuce": {
        "name": "生菜", "category": "叶菜类", "art": "field-atlas/watercolor/lettuce.webp",
        "intro": "最像‘第一次种菜’的作物：出苗快，可以摘外叶，失败也容易重来。",
        "seed": "把种子撒在湿润土面，覆土 0.3–0.5cm；不要埋深，保持散光。",
        "compost": "用完全腐熟的堆肥，占盆土约 10–20%，和土拌匀，不直接贴着根。",
        "dig": "盆/槽先排水；地栽按株距 15–20cm 整地，不把土压成硬块。",
        "plant": "带土坨定植，心叶露出土面；不要埋住生长点。",
        "water": "一次浇透，等表土稍干再浇；不是每天只喷叶面。",
        "observe": "看新叶颜色、叶背虫、土面干湿；别只看它有没有长高。",
        "harvest": "外叶长到合适大小就分批摘，留中心继续长；不要连根拔光。",
        "spacing": "15–20cm",
        "check": "生菜浅播、心叶不能埋；夏季高温容易抽薹。",
    },
    "bok-choy": {
        "name": "小白菜", "category": "叶菜类", "art": "field-atlas/watercolor/bok-choy.webp",
        "intro": "出苗快、采收快，适合先体验一次完整的‘播种到收菜’。",
        "seed": "直播或育苗都行；覆土约 0.5–1cm，出苗前保持湿润。",
        "compost": "成熟堆肥翻入 10–15cm 土层，或用少量作盆面覆盖。",
        "dig": "盆/槽先排水；地栽按株距 15–20cm 整地，不要积水。",
        "plant": "定植时心叶露出土面，根颈不要被埋住。",
        "water": "保持土壤微湿，但不积水；雨后要排水。",
        "observe": "看叶背虫、心叶和土面；发现烂心先查积水和密度。",
        "harvest": "整株或摘外叶都可以；别等抽薹开花才收。",
        "spacing": "15–20cm",
        "check": "小白菜怕积水；盆底必须有排水孔。",
    },
    "cherry-radish": {
        "name": "樱桃萝卜", "category": "根茎薯芋类", "art": "field-atlas/watercolor/cherry-radish.webp",
        "intro": "二十多天就能看到肉质根，是体验‘挖坑、间苗、收成’最直观的一种。",
        "seed": "直播，覆土约 1cm；不要催得太密，出苗后要间苗。",
        "compost": "用成熟堆肥，和土拌匀；根茎类不要施太多氮。",
        "dig": "土壤要疏松；容器至少 15cm 深，别用板结土。",
        "plant": "间苗到株距 4–5cm，给肉质根留膨大空间。",
        "water": "保持均匀水分，忽干忽湿容易裂根。",
        "observe": "看根部是否露出土面、叶片是否过密；不要只看叶子。",
        "harvest": "肉质根长到品种大小就收；太晚容易空心或辣。",
        "spacing": "4–5cm",
        "check": "樱桃萝卜是直播、间苗，不是移栽。",
    },
    "tomato": {
        "name": "番茄", "category": "茄果类", "art": "field-atlas/watercolor/tomato.webp",
        "intro": "从育苗、搭架到等果实转色，能体验果菜里最完整的一条生长链。",
        "seed": "先育苗，覆土约 0.5cm；出苗后给足光，避免徒长。",
        "compost": "定植穴里用成熟堆肥，和土拌匀；不要用未腐熟肥料贴根。",
        "dig": "盆至少 25–30cm 深；地栽按株距 35–40cm 挖定植穴，并准备支架。",
        "plant": "可适当深栽到子叶下方；嫁接口必须露出土面，别埋住。",
        "water": "定植浇透，之后见干见湿；结果期不要忽干忽湿。",
        "observe": "看新叶、花穗、叶背和果实；裂果/脐腐要记录。",
        "harvest": "果实转色后再收；不要为了‘早’摘青果。",
        "spacing": "35–40cm",
        "check": "番茄需要支架；盆小、光照不足会徒长落花。",
    },
    "basil": {
        "name": "罗勒", "category": "葱蒜及香辛类", "art": "field-atlas/watercolor/basil.webp",
        "intro": "香草入门：播种浅、长得快，摘心就能不断收叶。",
        "seed": "撒播或点播，覆土很薄；出苗前保持湿润，不要埋深。",
        "compost": "上盆时拌少量成熟堆肥；香草不需要浓肥。",
        "dig": "标准盆 18–22cm，底部排水；每盆留 1–3 棵。",
        "plant": "苗高 10–15cm 摘心，促分枝；不要把所有叶片一次摘光。",
        "water": "土面干了再浇，别积水；香草怕涝。",
        "observe": "看顶端花苞、叶背虫和土面湿度；见花苞就摘。",
        "harvest": "从顶端剪嫩梢，留 2–3 对叶；持续采收。",
        "spacing": "每盆 1–3 棵",
        "check": "罗勒浅播、怕积水；开花后叶片会变老。",
    },
    "marigold": {
        "name": "万寿菊", "category": "观赏植物", "art": "field-atlas/watercolor/marigold.webp",
        "intro": "花也可以种：从播种、定植到摘残花，体验一茬花的完整过程。",
        "seed": "撒播/点播，覆土约 0.5cm；出苗后间苗，给足光。",
        "compost": "用成熟堆肥拌土；不要用未腐熟材料。",
        "dig": "盆 18–22cm 或地栽按株距 20–30cm 整地，保证排水。",
        "plant": "带土坨定植，茎基部不要埋太深；定植后浇透。",
        "water": "见干见湿；花前不要长期干旱，也不要积水。",
        "observe": "看花苞、叶背虫和残花；及时摘残花。",
        "harvest": "花开放后剪下或摘残花；留种要等种子成熟。",
        "spacing": "20–30cm",
        "check": "万寿菊需要阳光；盆土积水容易烂根。",
    },
}

STAGES = [
    ("seed", "育苗 / 播种", "先决定种子怎么下土。"),
    ("compost", "堆肥", "给土加肥，但先判断材料是否腐熟。"),
    ("dig", "整地 / 挖坑", "决定种在什么容器或地块，留多少空间。"),
    ("plant", "定植 / 间苗", "把苗或种子放到正确深度，别埋住生长点。"),
    ("water", "浇水", "第一次浇水决定根能不能扎下去。"),
    ("observe", "观察", "接下来几天要看什么，而不是只看长高。"),
    ("harvest", "收成", "什么时候收，决定这一茬是不是白种。"),
]


def _option(text, ok, feedback):
    return {"text": text, "ok": ok, "feedback": feedback}


def stage_options(key, stage):
    crop = SIM_CROPS[key]
    if stage == "seed":
        return [
            _option(crop["seed"], True, "对。浅播/正确深度，出苗才有机会。"),
            _option("把种子埋到 5cm 深，再浇一大桶水。", False, "太深、太湿，很多小种子会闷坏或冲走。"),
            _option("干土直接撒在表面，不覆土也不保湿。", False, "种子需要合适的水分和覆盖；先看作物页的播种深度。"),
        ]
    if stage == "compost":
        return [
            _option(crop["compost"], True, "对。先腐熟、再少量、和土拌匀。"),
            _option("把没腐熟的厨余直接埋到根旁。", False, "未腐熟材料会发热、招虫，也可能伤根。"),
            _option("不判断材料，越肥越多越好。", False, "肥不是越多越好；先看作物和容器。"),
        ]
    if stage == "dig":
        return [
            _option(crop["dig"], True, "对。空间、排水和土壤结构先安排好。"),
            _option("不整地，把苗直接塞进硬土里。", False, "根展不开，水也排不顺；先整地或换盆。"),
            _option("株距越密越好，能多收几棵。", False, "过密会争光、争水、通风差；按作物株距留空间。"),
        ]
    if stage == "plant":
        return [
            _option(crop["plant"], True, "对。深度和生长点都处理对了。"),
            _option("把苗心/嫁接口埋进土里，压得很实。", False, "生长点或嫁接口被埋住，容易烂或长不好。"),
            _option("不间苗/不定植，让苗一直挤在一起。", False, "该间苗的作物需要空间；先看品种和密度。"),
        ]
    if stage == "water":
        return [
            _option(crop["water"], True, "对。浇透后给根呼吸的空间。"),
            _option("每天只喷一点叶面水，土一直是干的。", False, "叶面水不等于根吸水；要看土，不是看叶子。"),
            _option("每天浇很多，盆底一直积水。", False, "积水会烂根；排水和干湿循环同样重要。"),
        ]
    if stage == "observe":
        return [
            _option(crop["observe"], True, "对。先看叶背、土面和变化，再决定做什么。"),
            _option("只看它长高没有，其他都不看。", False, "长高不等于健康；虫、黄叶、积水都要看。"),
            _option("一有问题就马上加肥、喷药。", False, "先判断原因；乱加肥/用药可能更糟。"),
        ]
    return [
        _option(crop["harvest"], True, "对。按成熟度和用途收，不抢早。"),
        _option("越早越好，全部拔掉。", False, "没到成熟度就收，产量和品质都差；分批更稳。"),
        _option("一直不收，等它自己老。", False, "过熟会空心、抽薹或烂；看品种窗口。"),
    ]


def public_crops():
    return [{"key": key, **value} for key, value in SIM_CROPS.items()]
