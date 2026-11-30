from pathlib import Path
from PIL import Image, ImageOps
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "submission/screenshots"
OUT = ROOT / "submission/知耕-OpenGrow-路演-20261130.pptx"
TMP = Path("/tmp/opengrow-deck")
TMP.mkdir(parents=True, exist_ok=True)

BG = RGBColor(0xF6, 0xF4, 0xE9); SURFACE = RGBColor(0xFB, 0xFA, 0xF2)
FOREST = RGBColor(0x23, 0x46, 0x30); INK = RGBColor(0x26, 0x3B, 0x30)
MUTED = RGBColor(0x62, 0x76, 0x5E); GOLD = RGBColor(0xBF, 0x9B, 0x61)
LINE = RGBColor(0xD1, 0xD8, 0xC4)
FONT = "PingFang SC"; SERIF = "PingFang SC"

prs = Presentation(); prs.slide_width = Inches(13.333); prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]


def bg(slide):
    f = slide.background.fill; f.solid(); f.fore_color.rgb = BG
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(0.045))
    bar.fill.solid(); bar.fill.fore_color.rgb = FOREST; bar.line.fill.background()


def txt(slide, value, left, top, width, height, size=16, color=INK, bold=False,
        align=PP_ALIGN.LEFT, spacing=1.0):
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame; tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]; p.alignment = align; p.line_spacing = spacing
    r = p.add_run(); r.text = value; r.font.size = Pt(size); r.font.bold = bold
    r.font.color.rgb = color; r.font.name = FONT
    return box


def kicker(s, v):
    txt(s, v, .8, .48, 9.5, .28, 10, GOLD, True)


def title(s, v, size=28):
    txt(s, v, .8, .8, 11.9, .65, size, FOREST, True, spacing=1.0)


def footer(s, n):
    txt(s, "知耕 OpenGrow  ·  数字乡建黑客松·大理站  ·  社区经济", .8, 7.12, 9, .2, 8, MUTED)
    txt(s, f"{n:02d}", 12.3, 7.08, .4, .2, 8, GOLD, True, PP_ALIGN.RIGHT)


def notes(s, v):
    s.notes_slide.notes_text_frame.text = v


def card(s, x, y, w, h):
    sh = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.adjustments[0] = .05; sh.fill.solid(); sh.fill.fore_color.rgb = SURFACE
    sh.line.color.rgb = LINE; sh.line.width = Pt(.8); return sh


def pic(s, name, x, y, w, h):
    src = SHOTS / name; out = TMP / f"{name}-{int(w*100)}x{int(h*100)}.jpg"
    with Image.open(src) as im:
        im = im.convert("RGB")
        im = ImageOps.fit(im, (int(w * 180), int(h * 180)), method=Image.Resampling.LANCZOS)
        im.save(out, quality=94)
    card(s, x, y, w, h)
    s.shapes.add_picture(str(out), Inches(x), Inches(y), Inches(w), Inches(h))


# 1
s = prs.slides.add_slide(BLANK); bg(s)
txt(s, "数字乡建黑客松 · 大理站  /  社区经济", .8, .65, 8, .3, 11, GOLD, True)
txt(s, "知耕\nOpenGrow", .8, 1.2, 6.2, 2.1, 40, FOREST, True, spacing=.95)
txt(s, "从一块地，到一茬作物。", .8, 3.5, 6.3, .5, 23, INK, False, spacing=1.0)
txt(s, "面向社区菜园、家庭小院和城市阳台的\n开放种植知识库与新手种植向导。", .8, 4.1, 6.1, .9, 13, MUTED, spacing=1.5)
txt(s, "2026.11.30  ·  提交版", .8, 6.55, 4, .3, 9, MUTED)
pic(s, "ppt-home.png", 7.1, 1.15, 5.4, 3.55)
txt(s, "身土不二，因地适种。", 7.1, 4.95, 5.2, .4, 15, FOREST, False)
notes(s, "开场：知耕不是又一个种植百科，而是把一块具体的土地，带到一茬具体的作物上。")

# 2
s = prs.slides.add_slide(BLANK); bg(s); footer(s, 2)
kicker(s, "WHY NOW  /  问题"); title(s, "种得下，却不知道下一步。")
for i, (n, h, b) in enumerate([("01", "知识碎", "标准、论文、短视频、\n农人经验各说各的，\n新手接不住。"), ("02", "场景混", "阳台、小院、社区菜园\n被当成同一件事。"), ("03", "记录断", "种完就散，下一次\n又从零开始。")]):
    x = .8 + i * 4.05; card(s, x, 1.7, 3.75, 2.6)
    txt(s, n, x + .25, 1.95, .4, .25, 9, GOLD, True)
    txt(s, h, x + .25, 2.3, 3.1, .4, 20, FOREST, True)
    txt(s, b, x + .25, 2.9, 3.1, 1.0, 11, MUTED, spacing=1.5)
txt(s, "知耕只做一件事：把「选地方 → 选作物 → 种下去 → 记下来」接成一条路。", .8, 5.15, 11.8, .5, 18, FOREST, False)
txt(s, "知识库、地图、堆肥、记录、社区，都是为这条路服务。", .8, 5.72, 11.8, .35, 11, MUTED)
notes(s, "三个问题：知识碎、场景混、记录断。知耕的答案是一条具体路径，不是更多内容。")

# 3
s = prs.slides.add_slide(BLANK); bg(s); footer(s, 3)
kicker(s, "PRODUCT  /  一条路径"); title(s, "一块地，六步走完一茬。")
for i, (n, h, b) in enumerate([("01", "地点", "先看你在哪种\n气候、光照、空间"), ("02", "作物", "按场景和季节\n给出可执行推荐"), ("03", "条件", "盆 / 槽 / 地栽\n规模与光照"), ("04", "种法", "选一套，不混着做\n可改成自己的"), ("05", "堆肥", "先养土\n成熟堆肥、少量用"), ("06", "记录", "日历、照片\n留下这一茬")]):
    x = .8 + (i % 3) * 4.0; y = 1.8 + (i // 3) * 2.15
    card(s, x, y, 3.65, 1.7)
    txt(s, n, x + .25, y + .18, .4, .25, 9, GOLD, True)
    txt(s, h, x + .25, y + .5, 2.8, .4, 18, FOREST, True)
    txt(s, b, x + .25, y + .98, 3.0, .55, 10, MUTED, spacing=1.4)
txt(s, "默认一条线，不把用户丢进功能菜单。", .8, 6.2, 11.8, .4, 15, FOREST, False)
notes(s, "六步：地点、作物、条件、种法、堆肥、记录。每一步只回答一个问题。")

# 4
s = prs.slides.add_slide(BLANK); bg(s); footer(s, 4)
kicker(s, "SCENES  /  两个场景"); title(s, "阳台不是缩小版的小院。")
txt(s, "同一条流程，两种空间逻辑。", .8, 1.45, 6, .35, 14, MUTED)
txt(s, "维度", .8, 1.9, 1.0, .3, 9, GOLD, True); txt(s, "阳台", 2.0, 1.9, 2.2, .3, 9, GOLD, True); txt(s, "小院 / 社区", 4.3, 1.9, 2.6, .3, 9, GOLD, True)
for i, (a, b, c) in enumerate([("空间", "窗台、阳台、露台", "菜床、地栽、藤架、水景"), ("光照", "2–5 小时常见", "按朝向和遮挡判断"), ("容器", "盆、槽、轻质土", "菜床、地栽、固定种植位"), ("规模", "几盆到十几盆", "几平米到一整块小院"), ("作物", "矮生、耐阴、好移动", "番茄、瓜类、果树、藤本")]):
    y = 2.3 + i * .72
    line = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(.8), Inches(y - .08), Inches(6.3), Pt(.7)); line.fill.solid(); line.fill.fore_color.rgb = LINE; line.line.fill.background()
    txt(s, a, .8, y, .9, .3, 10, FOREST, True); txt(s, b, 2.0, y, 2.2, .4, 9, MUTED); txt(s, c, 4.3, y, 2.6, .4, 9, MUTED)
txt(s, "新增：小院 / 社区推荐 50 种，按室外月均温过滤；地图和快速流程都能切。", .8, 6.15, 6.2, .4, 12, FOREST, True)
pic(s, "ppt-quick-yard.png", 7.35, 1.55, 5.2, 3.35)
notes(s, "重点讲差异：阳台看承重、移动、半阴；小院看菜床、地栽、藤架、越冬。新增 50 种小院/社区推荐，默认仍是阳台。")

# 5
s = prs.slides.add_slide(BLANK); bg(s); footer(s, 5)
kicker(s, "KNOWLEDGE  /  六类知识"); title(s, "知识不是堆出来的，是按问题排的。")
cats = [("作物图鉴", "认识作物、分类、季节与种法"), ("土壤与肥力", "先判断土，再谈施肥"), ("种植技术", "播种、间苗、浇水、采收"), ("堆肥与循环", "碳氮比、材料、熟化"), ("农时与环境", "地方气候、窗口与风险"), ("病虫与养护", "先物理、生物、自制")]
for i, (h, b) in enumerate(cats):
    x = .8 + (i % 3) * 3.95; y = 1.65 + (i // 3) * 1.9
    card(s, x, y, 3.65, 1.55)
    txt(s, f"{i+1:02d}", x + .25, y + .16, .4, .25, 8, GOLD, True)
    txt(s, h, x + .25, y + .48, 2.7, .35, 15, FOREST, True)
    txt(s, b, x + .25, y + .95, 3.0, .35, 9, MUTED)
txt(s, "每一类都保留来源、适用地区与「待审核」边界。", .8, 5.8, 11.6, .4, 12, FOREST, False)
notes(s, "六类知识：作物、土壤、技术、堆肥、农时、病虫。内容来自标准、科研、农人经验，不假装全部已审核。")

# 6
s = prs.slides.add_slide(BLANK); bg(s); footer(s, 6)
kicker(s, "CROP ATLAS  /  253 种作物"); title(s, "253 种作物，一套可信的图鉴资源。")
for i, (n, b) in enumerate([("253", "种作物唯一 ID"), ("248", "张独立水彩草稿"), ("0", "明确待补"), ("5", "形态/学名退回")]):
    x = .8 + i * 2.95; txt(s, n, x, 1.6, 1.1, .55, 26, FOREST, True); txt(s, b, x + 1.15, 1.75, 1.6, .35, 9, MUTED)
pic(s, "ppt-catalog.png", 7.1, 2.55, 5.4, 3.4)
txt(s, "有图就用对应物种；没图就写「插画待补」。\n不用别的物种或通用幼苗冒充。", .8, 2.75, 5.8, .85, 15, INK, False, spacing=1.45)
txt(s, "朱槿、木槿、木芙蓉学名已按中国植物志核对修正。", .8, 4.05, 5.8, .4, 10, MUTED)
txt(s, "长期维护：manifest + 批次导入脚本 + 重建 CSS。", .8, 4.55, 5.8, .4, 10, MUTED)
notes(s, "253 种作物都有唯一 ID；245 张已交付，0 种待补，8 张因形态/学名问题退回。没有图不冒充。")

# 7
s = prs.slides.add_slide(BLANK); bg(s); footer(s, 7)
kicker(s, "FLOW  /  从推荐到方案"); title(s, "推荐只是起点，方案才是结果。")
pic(s, "ppt-quick-balcony.png", .8, 1.55, 5.5, 3.45)
txt(s, "选一个作物，接着只回答三个问题：\n种在哪、多少、光照。", 6.8, 1.65, 5.6, 1.0, 16, INK, False, spacing=1.5)
for i, (h, b) in enumerate([("条件", "盆 / 种植槽 / 地栽，规模，光照"), ("种法", "选一套，不混着做；可改自己的"), ("堆肥", "成熟堆肥少量用，不买化肥"), ("结果", "一页方案 + 图片导出 + 记录入口")]):
    y = 2.95 + i * .8
    txt(s, f"{i+1:02d}", 6.8, y + .04, .4, .25, 8, GOLD, True)
    txt(s, h, 7.3, y, .8, .3, 12, FOREST, True); txt(s, b, 8.15, y, 4.2, .35, 9, MUTED)
txt(s, "阳台和小院共用同一条流程，默认不增加认知负担。", 6.8, 6.3, 5.8, .4, 11, FOREST, False)
notes(s, "演示从推荐卡到条件、种法、堆肥、结果，一页方案；小院可选种植槽或地栽。")

# 8
s = prs.slides.add_slide(BLANK); bg(s); footer(s, 8)
kicker(s, "ECOLOGY  /  土、肥、病虫"); title(s, "先养土，再种；先物理生物，再谈药。")
pic(s, "ppt-compost.png", .8, 1.6, 5.55, 3.55); pic(s, "ppt-pest.png", 6.85, 1.6, 5.55, 3.55)
txt(s, "堆肥：碳氮比、材料、熟化时间轴、自制液体肥。", .8, 5.35, 5.7, .35, 10, FOREST, True)
txt(s, "病虫：隔离、观察、记录；物理、生物、自制低风险喷液。", 6.85, 5.35, 5.7, .35, 10, FOREST, True)
notes(s, "堆肥和病虫是生态种植的核心：不用化学农药做卖点，先教判断。")

# 9
s = prs.slides.add_slide(BLANK); bg(s); footer(s, 9)
kicker(s, "RECORD & COMMUNITY  /  留下来"); title(s, "把一茬留下来，也把经验留在社区。")
pic(s, "ppt-diary.png", .8, 1.55, 4.2, 4.7)
txt(s, "农事记录", 5.35, 1.65, 2.2, .35, 16, FOREST, True)
txt(s, "单月日历、快捷记录、照片；\n一张表看这一茬什么时候该做什么。", 5.35, 2.05, 3.1, .8, 10, MUTED, spacing=1.5)
txt(s, "知识共创", 5.35, 3.0, 2.2, .35, 16, FOREST, True)
txt(s, "农友问答、有用回答 +10 互动积分；\n保留 DAO 稻米映射位。", 5.35, 3.4, 3.1, .8, 10, MUTED, spacing=1.5)
txt(s, "乡建 DAO", 5.35, 4.35, 2.2, .35, 16, FOREST, True)
txt(s, "OAuth 身份 + 发帖已真实联调；\nRice 积分支付尚未接入。", 5.35, 4.75, 3.1, .8, 10, MUTED, spacing=1.5)
pic(s, "ppt-community.png", 9.05, 1.55, 3.45, 3.55)
txt(s, "已成功发布一条乡建社区帖", 9.05, 5.25, 3.4, .3, 9, FOREST, True)
notes(s, "记录与社区：日历、照片、问答、互动积分；xjdao OAuth 和发帖真实跑通，Rice 积分仍在本地演示。")

# 10 close
s = prs.slides.add_slide(BLANK); bg(s); footer(s, 10)
kicker(s, "DEMO  /  5 分钟"); title(s, "明天早上，先看这条线。")
for i, item in enumerate(["首页 → 知识库六类", "地图 → 切小院/社区", "选番茄 → 条件 → 种法", "堆肥 → 方案 → 保存图片", "记录 → 问答 → 发乡建 DAO"]):
    y = 1.65 + i * .72
    txt(s, f"{i+1:02d}", .8, y + .04, .5, .3, 9, GOLD, True)
    txt(s, item, 1.35, y, 7.4, .38, 14, INK, False)
txt(s, "知耕不是要把所有答案给完，\n而是让第一次种的人知道下一步做什么。", 9.1, 1.65, 3.4, 1.2, 15, FOREST, False, spacing=1.5)
txt(s, "OpenGrow  ·  身土不二，因地适种。", .8, 6.25, 8, .4, 14, FOREST, True)
txt(s, "作品链接、GitHub、Logo、截图见提交页", 8.2, 6.62, 4.3, .25, 8, MUTED)
notes(s, "5 分钟路线：首页、知识库、地图切场景、番茄流程、堆肥/方案、记录/社区/DAO。收尾一句话。")

prs.save(OUT)
print("saved", OUT, "slides", len(prs.slides))
