from pathlib import Path
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

OUT = Path(__file__).resolve().parent.parent / "submission/知耕-OpenGrow-一页纸.docx"
FOREST = RGBColor(0x23, 0x46, 0x30)
INK = RGBColor(0x26, 0x3B, 0x30)
MUTED = RGBColor(0x62, 0x76, 0x5E)
GOLD = RGBColor(0xBF, 0x9B, 0x61)


def font(run, size=10, color=INK, bold=False, name="PingFang SC"):
    run.font.size = Pt(size); run.font.bold = bold
    run.font.color.rgb = color; run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)


def para(doc, value, size=10, color=INK, bold=False, after=2, before=0, align=None, spacing=1.1):
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.line_spacing = spacing
    font(p.add_run(value), size, color, bold)
    return p


def rule(doc):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.space_before = Pt(4)
    pPr = p._p.get_or_add_pPr()
    from docx.oxml import OxmlElement
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single"); bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:space"), "1"); bottom.set(qn("w:color"), "D1D8C4")
    pbdr.append(bottom); pPr.append(pbdr)


doc = Document()
section = doc.sections[0]
section.page_width = Cm(21); section.page_height = Cm(29.7)
for side in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
    setattr(section, side, Cm(1.45))

para(doc, "数字乡建黑客松 · 大理站  /  社区经济", 8, GOLD, True, after=2)
para(doc, "知耕 OpenGrow", 25, FOREST, True, after=0)
para(doc, "从一块地，到一茬作物。", 14, INK, False, after=2)
para(doc, "面向社区菜园、家庭小院和城市阳台的开放种植知识库与新手种植向导。", 9.5, MUTED, after=5)
rule(doc)

para(doc, "问题", 11, FOREST, True, after=2, before=2)
para(doc, "知识碎：标准、科研、短视频、农人经验各说各的，新手接不住。场景混：阳台、小院、社区菜园被当成同一件事。记录断：种完就散，下一次又从零开始。", 9, INK, after=3)
para(doc, "产品", 11, FOREST, True, after=2, before=2)
para(doc, "一条路径，两个场景：地点 → 作物 → 条件 → 种法 → 堆肥 → 方案 → 记录 → 社区。", 9, INK, True, after=2)
para(doc, "知识库六类：作物图鉴、土壤与肥力、种植技术、堆肥与循环、农时与环境、病虫与养护。", 9, INK, after=1)
para(doc, "地图是种植入口，可切「阳台 / 小院·社区」；小院/社区第一批 50 种，覆盖菜床、地栽、藤架、果树、花卉、水景。", 9, INK, after=1)
para(doc, "堆肥优先自制与成熟堆肥；病虫先物理、生物、自制。记录含单月日历、快捷记录、照片与知识共创。", 9, INK, after=3)
para(doc, "乡建 DAO", 11, FOREST, True, after=2, before=2)
para(doc, "xjdao OAuth（identity/profile/posts:write）已真实联调，并成功发布一条乡建社区帖。互动积分保留稻米映射位；Rice 支付与 Semi 登录尚未接入，页面不冒充已完成。", 9, INK, after=3)
para(doc, "可信边界", 11, FOREST, True, after=2, before=2)
para(doc, "52 份协议标注「待农业专业审核、未验证」。253 种作物有统一 ID；248 张独立水彩草稿已接入，5 种退回重绘暂时屏蔽，不用其他物种或通用幼苗冒充。朱槿、木槿、木芙蓉学名已按中国植物志核对修正。", 9, INK, after=3)
para(doc, "技术", 11, FOREST, True, after=2, before=2)
para(doc, "Django 单体 + SQLite + 服务端模板 + MapLibre；109 项测试通过，4 项跳过；30 个核心路由桌面/移动验收。保留原数据库、协议、地图与业务逻辑。", 9, INK, after=3)
para(doc, "5 分钟演示", 11, FOREST, True, after=2, before=2)
para(doc, "首页 → 知识库六类  |  地图 → 切小院/社区  |  选番茄 → 条件 → 种法  |  堆肥 → 方案 → 保存图片  |  记录 → 问答 → 发乡建 DAO", 9, INK, after=5)
rule(doc)
para(doc, "作品链接：https://658bd8ec4669ad.app.lhr.life/    GitHub：<待填 public 仓库>    本机：http://127.0.0.1:8767/", 8, MUTED, after=1)
para(doc, "OpenGrow  ·  身土不二，因地适种。", 10, FOREST, True, after=0)

doc.save(OUT)
print("saved", OUT)
