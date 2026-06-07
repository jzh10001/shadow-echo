"""Generate Shadow Echo progress report PPT — natural prose, code-accurate class descriptions."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SS_DIR = os.path.join(BASE, "screenshots")
OUT = os.path.join(BASE, "Shadow_Echo_进度报告_v3.pptx")

BG_MAIN    = RGBColor(0xF8, 0xF6, 0xF2)
BG_WHITE   = RGBColor(0xFF, 0xFF, 0xFF)
DARK       = RGBColor(0x2C, 0x2C, 0x2C)
GOLD       = RGBColor(0xC4, 0x8B, 0x3A)
ROSE       = RGBColor(0xC4, 0x4A, 0x5E)
TEAL       = RGBColor(0x3A, 0x8C, 0x8C)
BLUE       = RGBColor(0x4A, 0x7A, 0xC4)
GRAY       = RGBColor(0x6E, 0x6E, 0x6E)
LIGHT_GRAY = RGBColor(0xAA, 0xAA, 0xAA)

prs = Presentation()
prs.slide_width  = Inches(13.333)
prs.slide_height = Inches(7.5)
W = prs.slide_width; H = prs.slide_height

FONT = "Microsoft YaHei"

def set_bg(slide, color=BG_MAIN):
    slide.background.fill.solid(); slide.background.fill.fore_color.rgb = color

def tb(slide, left, top, width, height, text, fs=18, color=DARK, bold=False, align=PP_ALIGN.LEFT):
    """Add a text box."""
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame; tf.word_wrap = True
    p = tf.paragraphs[0]; p.text = text
    p.font.size = Pt(fs); p.font.color.rgb = color; p.font.bold = bold
    p.font.name = FONT; p.alignment = align
    for r in p.runs: r._r.get_or_add_rPr().set(qn('a:eaTypeface'), FONT)
    return tf

def mp(slide, left, top, width, height, lines):
    """Add multi-paragraph text. lines: list of (text, fs, color, bold)."""
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame; tf.word_wrap = True
    for i, (text, fs, clr, bld) in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = text; p.font.size = Pt(fs); p.font.color.rgb = clr
        p.font.bold = bld; p.font.name = FONT; p.space_after = Pt(3)
    return tf

def line(slide, left, top, width, color=GOLD):
    ln = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(width), Pt(2))
    ln.fill.solid(); ln.fill.fore_color.rgb = color; ln.line.fill.background()

def sn(slide, num):
    tb(slide, 12.3, 7.05, 0.8, 0.35, str(num), fs=10, color=LIGHT_GRAY, align=PP_ALIGN.RIGHT)

def hdr(slide, title, subtitle=""):
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, Inches(0.06))
    bar.fill.solid(); bar.fill.fore_color.rgb = GOLD; bar.line.fill.background()
    tb(slide, 0.8, 0.35, 11.7, 0.6, title, fs=30, color=DARK, bold=True)
    line(slide, 0.8, 0.95, 11.7)
    if subtitle: tb(slide, 0.8, 1.05, 11.7, 0.4, subtitle, fs=14, color=GRAY)

def img(slide, filename, left, top, width, height=None):
    path = os.path.join(SS_DIR, filename)
    if not os.path.exists(path): return None
    shadow = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE,
        Inches(left+0.08), Inches(top+0.08), Inches(width), Inches(height or width*0.5625))
    shadow.fill.solid(); shadow.fill.fore_color.rgb = RGBColor(0xD0,0xCC,0xC4); shadow.line.fill.background()
    return slide.shapes.add_picture(path, Inches(left), Inches(top), Inches(width), Inches(height or width*0.5625))

# ════════════════════ SLIDE 1 — 封面 ════════════════════
s = prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s, BG_WHITE)
top_bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, Inches(0.12)); top_bar.fill.solid(); top_bar.fill.fore_color.rgb = GOLD; top_bar.line.fill.background()
bot_bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, H-Inches(0.06), W, Inches(0.06)); bot_bar.fill.solid(); bot_bar.fill.fore_color.rgb = GOLD; bot_bar.line.fill.background()
strip = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(1.5), Pt(4), Inches(4.5)); strip.fill.solid(); strip.fill.fore_color.rgb = ROSE; strip.line.fill.background()
tb(s, 1.2, 1.8, 10, 1.0, "Shadow Echo", fs=58, color=DARK, bold=True)
tb(s, 1.2, 2.7, 10, 0.5, "桃花与黑蔷薇  ·  录制 · 回放 · 救赎", fs=20, color=GOLD)
line(s, 1.2, 3.3, 3.5)
tb(s, 1.2, 3.6, 10, 0.5, "2D 动作解谜游戏原型  —  阶段性进展报告", fs=22, color=GRAY)
tb(s, 1.2, 4.4, 10, 0.4, "pygame 课程作业  |  单文件 ~3950 行  |  Python 3.13 + pygame 2.6", fs=14, color=LIGHT_GRAY)
tb(s, 1.2, 6.2, 10, 0.4, "2026 年 6 月 6 日", fs=14, color=LIGHT_GRAY)
sn(s, 1)

# ════════════════════ SLIDE 2 — 目录 ════════════════════
s = prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s)
hdr(s, "报告目录")
toc = [
    ("一", "项目背景与故事设定", "游戏世界观、核心叙事、角色设计"),
    ("二", "已实现功能演示（截图 + 详解）", "13 个游戏界面与功能模块的完整展示"),
    ("三", "核心游戏机制详解", "录制回放系统、三角色差异、谜题实体体系"),
    ("四", "三关设计文档", "每关的谜题内核、角色编排、强制性验证"),
    ("五", "系统架构与类设计", "根据源代码逐类描述——真实方法、真实变量"),
    ("六", "开发状态与规划", "已完成清单、进行中项目、远期设想"),
]
for i, (num, title, desc) in enumerate(toc):
    y = 1.6 + i*0.9
    tb(s, 1.5, y, 0.6, 0.5, num, fs=28, color=ROSE, bold=True)
    tb(s, 2.3, y, 4, 0.35, title, fs=20, color=DARK, bold=True)
    tb(s, 2.3, y+0.4, 8, 0.3, desc, fs=13, color=GRAY)
sn(s, 2)

# ════════════════════ SLIDE 3 — 项目背景 ════════════════════
s = prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s)
hdr(s, "一、项目背景与故事设定")
mp(s, 0.8, 1.3, 11.7, 5.8, [
    ("世界观", 20, ROSE, True),
    ("人界公主 Lumina（桃花）与魔界孤女 Noctis（黑蔷薇），隔着倒悬的湖面看见彼此的灵魂倒影。", 15, DARK, False),
    ("被困在「回响之境」的她们必须完成幻境中的试炼才能逃脱，但每次只能有一人行动，", 15, DARK, False),
    ("另一人只能在河边观察、提醒、等待。", 15, DARK, False),
    ("", 8, DARK, False),
    ("核心叙事", 20, ROSE, True),
    ("Lumina 代表 Self-Growth（自我成长）：从胆怯的温室公主成长为敢于迈出脚步的战士。", 15, DARK, False),
    ("Noctis 代表 Self-Redemption（自我救赎）：从仇恨与冷漠中学会守护与表达爱。", 15, DARK, False),
    ("桃花与黑蔷薇，最终在同一个世界里并肩盛放。", 15, DARK, False),
    ("", 8, DARK, False),
    ("游戏机制与叙事的结合", 20, ROSE, True),
    ("「录制回放」机制直接呼应「影子/回响」主题：过去的自己作为影子与现在的自己合作解谜。", 15, DARK, False),
    ("三角色系统（Warrior 力量、Scout 敏捷、Engineer 智慧）映射两位主角不同侧面的成长维度。", 15, DARK, False),
])
sn(s, 3)

# ════════════════════ SLIDE 4 — 核心机制总览 ════════════════════
s = prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s)
hdr(s, "核心游戏机制总览")
mechs = [
    ("录制与回放系统", "每回合 10 秒，最多录制 3 个影子。影子逐帧精确回放玩家之前录制的操作——包括位置、朝向、攻击、交互、是否着地等全部状态。回合结束时录制内容自动保存为影子，下一回合开始前选择新角色继续录制。所有影子的回放与当前玩家同时进行，共同作用于游戏世界。"),
    ("三角色差异系统", "战士：唯一能攻击怪物，免疫火焰伤害，可推动重型箱子。斥候：拥有二段跳能力，可到达其他角色到不了的高台，免疫水流伤害。工程师：交互距离是其他角色的两倍，可操作专属控制台，免疫虚空伤害。三个角色各有短板，必须互相配合才能通关。"),
    ("自由录制顺序", "每回合开始前，玩家从剩余可选角色中自由选择本轮使用的角色。已用角色灰色锁定不可再选。录制顺序本身就是谜题的核心——选错顺序会导致无法通关，玩家需要通过试错推理出正确的因果链。全部角色用完后进入最终回合，玩家选择任意角色亲自穿越所有影子共同创造的通路抵达出口。"),
    ("谜题实体体系", "游戏提供十余种可组合的谜题元素：压力板（站上去激活）、按钮开关（交互或攻击触发，短暂保持）、条件门（需同时满足多个条件才开启，支持角色专属门禁）、移动平台和电梯（由触发器驱动，可搭载角色上下楼）、怪物（巡逻与追击，接触秒杀，可被攻击消灭）、可推箱子（轻箱人人可推，重箱仅战士能推动，用于压踏板或挡路）、危险区域（火焰/水流/虚空，不同角色免疫不同类型）、可拾取物品（宝石和钥匙，可在角色间传递）、物品底座（放入指定物品激活）、工程师控制台（仅工程师可操作，用于远程激活机关）。"),
    ("两套视觉主题", "血月废墟主题（前两关使用）：暗红色调的石砖平台、荆棘装饰、Noctis 黑银发角色、深红攻击特效。春日城堡主题（第三关使用）：浅色石砖与草地平台、粉色花瓣装饰、Lumina 金发角色、金色攻击特效。两套主题的平台纹理、机关外观、怪物造型、出口特效均完全独立设计。"),
    ("7 幕动画开场", "游戏启动后先播放 7 张幻灯片构成的故事开场，每张配有全屏艺术插图和叙事文本。长文本按段落拆分，点击逐段展示且背景图保持不变，右上角显示段落计数器。支持任意键翻页和 Esc 一键跳过。中文使用多种系统字体自动适配，确保在不同平台都能正常显示。"),
]
y = 1.4
for title, desc in mechs:
    tb(s, 0.8, y, 11.7, 0.35, title, fs=18, color=TEAL, bold=True)
    y += 0.4
    tb(s, 1.3, y, 11.2, 0.32, desc, fs=12, color=GRAY)
    # Rough height estimate — wrap will handle it
    lines_est = max(1, len(desc) // 80 + 1)
    y += 0.32 * lines_est + 0.15
sn(s, 4)

# ════════════════════ SLIDES 5-17 — 功能截图 ════════════════════
FEATURES = [
    ("01_splash.png", "启动画面",
     "游戏启动时展示全屏艺术插画作为背景，画面中央是两位主角的剪影。"
     "粉色花瓣从左上角飘落，代表 Lumina 的桃花意象；深红花瓣从下方飘散，代表 Noctis 的荆棘与黑蔷薇。"
     "底部有金色进度条和百分比，上方显示游戏主题句。"
     "加载完成后提示按任意键继续，整个启动过程带有淡入过渡动画，约 4 秒后即可进入。"),

    ("02_intro_slide1.png", "开场剧情：第 1 幕",
     "7 幕故事开场中的第 1 幕，介绍女主角 Lumina —— 人界城堡中的公主。"
     "背景为全屏艺术插图，底部有渐变遮罩确保白色文字清晰可读。"
     "文字显示在圆角半透明面板中，配有金色装饰线。右上角显示当前进度。"
     "底部闪烁文字提示点击或按任意键继续，Esc 键可跳过全部剧情。"),

    ("03_intro_slide3.png", "开场剧情：分段文本",
     "较长的幻灯片文本被拆分为多个段落，每次点击展示下一段，背景图保持不变。"
     "右上角增加了段落计数器，方便玩家了解当前进度。"
     "最后一段点击后，画面淡入淡出切换到下一张幻灯片。"
     "底部提示文字会随状态变化，引导玩家继续阅读或进入下一幕。"
     "最长两张幻灯片分别拆为 4 段和 5 段，大幅改善阅读节奏。"),

    ("04_menu.png", "主菜单界面",
     "游戏主菜单，背景沿用启动画面艺术图并叠加暗色遮罩。"
     "樱花和黑蔷薇花瓣在画面中持续飘落，营造梦幻氛围。"
     "标题使用艺术衬线字体，带有金色微光波动动画和装饰金线，整体风格典雅。"
     "四个菜单按钮分别对应开始游戏、关卡选择、设置和退出，鼠标悬停时有粉色光晕效果。"
     "按钮配有金色装饰短线和圆点，文字有金色投影，风格统一。"),

    ("05_level_select.png", "关卡选择界面",
     "三个关卡的列表式选择界面，标题下方为三张横向卡片。"
     "每张卡片显示关卡编号、名称和谜题提示文字。"
     "鼠标悬停时卡片亮度增加、光晕扩大。"
     "三关分别为哨兵（血月废墟主题）、升降机（血月废墟主题）、高塔（春日城堡主题）。"
     "点击卡片直接进入对应关卡，按 Esc 返回主菜单。"),

    ("06_settings.png", "设置界面",
     "游戏设置界面，提供两个可切换选项。"
     "第一个选项控制是否显示影子的攻击特效（半透明剑光和魔法阵），关闭可减少画面干扰。"
     "第二个选项控制屏幕震动效果（攻击命中时的镜头抖动），关闭可获得更稳定的视觉体验。"
     "按数字键 1 和 2 切换对应选项，设置实时生效，不影响游戏逻辑。"),

    ("07_role_select.png", "角色选择界面",
     "每回合开始前弹出，三张角色卡片并排显示，分别对应战士、斥候和工程师。"
     "每张卡片用不同颜色标识（橙/蓝/绿），展示角色名、核心能力和按键提示。"
     "已在本关使用过的角色卡片会变灰并标记不可用，确保每个角色最多使用一次。"
     "鼠标悬停时卡片外发光晕扩大并伴有边框脉冲动画。"
     "顶部显示当前回合状态和影子数量。全部角色用完后提示按 N 进入最终回合。"
     "支持数字键 1/2/3 快速选角，也可鼠标点击，R 键重置整关。"),

    ("08_gameplay_l1.png", "关卡 1：哨兵",
     "血月废墟主题，暗红色调的石砖平台和荆棘装饰，Noctis 角色模型。"
     "一只怪物挡在走廊中央，身形高大无法跳过，只有战士能将其击杀。"
     "一道火墙横贯走廊，仅战士免疫火焰可穿越，其他角色必须另寻路径。"
     "工程师激活控制台后，桥梁从上方降下跨过火墙，为其他角色创造安全通道。"
     "斥候利用二段跳登上怪物身后的高台取得宝石，放入祭坛。"
     "可推箱子用于压住远处的压力板，替代一个角色的占位。"
     "终门需要桥梁、祭坛和压力板三个条件同时满足才开启。"
     "屏幕左上角的 HUD 显示剩余时间、当前角色、回合数和影子数量。"),

    ("09_gameplay_l2.png", "关卡 2：升降机",
     "血月废墟主题，双层结构——地面和距地 204 像素的二层高台，Noctis 角色模型。"
     "一只怪物挡在一层走廊，火墙宽 350 像素横贯通道，仅战士免疫。"
     "斥候利用二段跳登上二层，踩住压力板驱动电梯从地面升至二层。"
     "战士击杀怪物后穿越火墙，踩住火墙后方的压力板。"
     "工程师乘电梯（由斥候影子的回放维持）到达二层，激活工程师控制台。"
     "终门需要一层踏板、二层踏板和控制台三个条件同时满足。"
     "这是一个经典的接力依赖链：斥候提供电梯，战士清理道路，工程师乘坐电梯完成最后一步。"),

    ("10_gameplay_l3.png", "关卡 3：高塔",
     "春日城堡主题，浅色石砖与草地平台，Lumina 角色模型，三层垂直结构。"
     "地面中央有虚空危险区（紫色暗区），仅工程师免疫可安全通过。"
     "工程师穿过虚空，激活第一个控制台，驱动电梯从地面升至中层。"
     "斥候乘电梯到中层后，激活第二个控制台，驱动第二段电梯从中层升至顶层。"
     "宝石在顶层，距地面约 484 像素，任何角色的跳跃都远远够不到，必须依靠双电梯接力。"
     "宝石被取下后放入中层祭坛，终门开启。"
     "这个关卡的核心在于录制顺序本身就是谜题：必须先录工程师开辟通道，再录斥候接力取宝。"),

    ("11_pause.png", "暂停菜单",
     "游戏中途的暂停界面，采用视觉小说风格的居中弹窗设计。"
     "半透明暗色遮罩覆盖游戏画面，花瓣粒子继续在背景飘落。"
     "弹窗包含标题、金色装饰线、快捷键操作列表。"
     "支持的操作包括继续游戏、重开当前回合、清除所有影子、返回主菜单和打开设置。"
     "底部带有主题化的脚注文字。"),

    ("12_level_complete.png", "关卡完成界面",
     "通过关卡后的完成提示弹窗，与暂停界面同款设计风格。"
     "标题为通关祝贺，附有主题化的文案。"
     "操作提示引导玩家按 N 进入下一关，或按 Esc 返回主菜单。"
     "游戏画面（玩家站在出口附近的场景）作为背景仍然可见。"),

    ("13_game_complete.png", "游戏通关界面",
     "通关全部三个关卡后的最终画面。"
     "标题为全部关卡已通过，文案呼应游戏主题。"
     "提示按 Esc 返回主菜单。"
     "底部脚注为感谢玩家试玩的话语。"),
]

for i, (image, title, desc) in enumerate(FEATURES):
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s)
    hdr(s, title)
    img(s, image, 0.5, 1.25, 7.8, 4.55)
    lines = []
    for ln in desc.strip().split("\n"):
        ln = ln.strip()
        if ln.startswith("主题") or ln.startswith("角色模型"):
            lines.append((ln, 13, ROSE, True))
        elif "：" in ln and len(ln) < 100:
            # sub-section header
            pass
            lines.append((ln, 12, DARK, False))
        else:
            lines.append((ln, 12, GRAY, False))
    mp(s, 8.7, 1.25, 4.2, 5.8, lines)
    sn(s, i+5)

# ════════════════════ SLIDE 18 — 角色系统 ════════════════════
s = prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s)
hdr(s, "角色系统详解")

roles = [
    ("⚔ 战士", ROSE,
     "唯一能攻击怪物的角色。攻击持续 11 帧，冷却 18 帧，攻击框覆盖前方 52×40 像素范围。\n"
     "免疫火焰伤害——可以直接穿越火墙，其他角色碰到火墙即死。\n"
     "唯一能推动重型箱子，轻箱则人人都能推。\n"
     "不能二段跳，交互距离为标准范围，不可操作工程师控制台。"),
    ("🏹 斥候", BLUE,
     "独有二段跳能力——在空中可以再跳一次，第二跳速度为正常的 85%。\n"
     "单跳最高约 134 像素，二段跳总高约 248 像素，可到达其他角色上不去的高台。\n"
     "免疫水流伤害——可以直接穿越水域。\n"
     "不能攻击怪物，交互距离为标准范围，不可推重箱，不可操作工程师控制台。"),
    ("🔧 工程师", TEAL,
     "交互距离是其他角色的两倍——可远程触发按钮和控制台，无需贴身。\n"
     "唯一能操作工程师控制台，用于激活桥梁、电梯等关键机关。\n"
     "免疫虚空伤害——可以安全穿越紫色虚空区域。\n"
     "不能攻击怪物，不能二段跳，不可推重箱。"),
]
y = 1.4
for title, color, desc in roles:
    tb(s, 0.8, y, 11.7, 0.35, title, fs=18, color=color, bold=True)
    y += 0.4
    for ln in desc.strip().split("\n"):
        tb(s, 1.3, y, 11.2, 0.28, ln, fs=11.5, color=GRAY)
        y += 0.3
    y += 0.15
sn(s, 18)

# ════════════════════ SLIDE 19 — 谜题实体 ════════════════════
s = prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s)
hdr(s, "谜题实体体系")
ents = [
    ("压力板", "角色或箱子站在上面时触发，用于\"必须有身体压住某个位置\"类型的约束。检测范围略大于视觉区域，站在附近即可激活。"),
    ("按钮开关", "走近按交互键触发，或用剑隔空劈中触发。触发后短暂保持一段时间再自动关闭。支持悬空放置，只能被剑劈到而无法走近按，可强制玩家使用特定角色。"),
    ("条件门", "支持多重条件组合：需要多个触发器同时激活、需要指定物品放入底座、或限制只有特定角色才能通过。一旦条件满足便永久开启，不会再次关闭。关门时作为实体墙壁阻挡通行。"),
    ("移动平台 / 电梯", "由触发器驱动在起点和终点之间移动。触发器持续激活时平台停在终点，松开后自动返回。角色可以站在上面被搭载移动，是垂直关卡的核心交通工具。"),
    ("怪物", "在设定范围内来回巡逻，感知到近距离同高度的玩家时加速追击。接触玩家即秒杀。可被战士的攻击消灭，每回合自动重生，因此必须通过录制影子来提前清理道路。"),
    ("可推箱子", "角色靠近时推动箱子移动。普通箱子人人可推，重型箱子只有战士能推动。箱子可以压在压力板上替代一个角色的占位，也可用于堵住怪物或危险区域。"),
    ("危险区域", "三种类型：火焰（仅战士免疫）、水流（仅斥候免疫）、虚空（仅工程师免疫）。角色接触对应类型即死亡，不同免疫表创造出非对称路径，强制多角色走不同路线。"),
    ("可拾取物品", "四种类型：宝石和红蓝钥匙。走近自动拾取，携带时显示在角色头顶。按交互键扔下，物品受重力影响落到平台上。用于在角色之间传递和在祭坛供奉。"),
    ("物品底座", "接受指定类型的物品，物品放入后自动吸附居中并激活信号。作为门的物品条件使用。物品放入后跨回合保持，不需要每轮重新放置。"),
    ("工程师控制台", "只有工程师角色能操作的专用控制台。按住交互键持续激活，松开后倒计时关闭。用于驱动桥梁、电梯等关键机关，是工程师角色的核心价值所在。"),
]
y = 1.35
for title, desc in ents:
    tb(s, 0.8, y, 11.7, 0.28, title, fs=14, color=TEAL, bold=True)
    y += 0.3
    tb(s, 1.3, y, 11.2, 0.26, desc, fs=11, color=GRAY)
    y += 0.34
sn(s, 19)

# ════════════════════ SLIDE 20 — 三关总览 ════════════════════
s = prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s)
hdr(s, "三关谜题设计总览")
lvs = [
    ("L1 — The Sentinel（哨兵）", "blood_moon_ruins · Noctis 模型 · width=1400 · 出口 (1280,520,46,64)",
     "门 Sentinel Gate 需要 P1 + ALTAR + BRIDGE 三条件。怪物 (550,434,38,150) hp=1 挡路，火墙 (380,510,150,74) 仅 Warrior 免疫。EngineerConsole BRIDGE hold=360 帧降下桥梁跨过火墙。Scout 二段跳上 (680,374) 高台取 gem 放入 ALTAR。推送 weight=1 箱子压 P1。推荐顺序：Engineer→Warrior→Scout 或 Warrior→Engineer→Scout，Scout 必须最后因为需要桥和死怪。"),
    ("L2 — The Lift（升降机）", "blood_moon_ruins · Noctis 模型 · width=1850 · 出口 (1650,520,46,64)",
     "门 Foundry Gate 需要 P_WAR + P_SCOUT + E_CONSOLE。双层结构（1F+2F 距地 204px）。怪物 (320,434,38,150) 挡 1F 走廊。火墙 (650,504,350,80) 宽 350px。Scout 二段跳上 2F 踩 P_SCOUT→电梯升至 2F。Warrior 杀怪穿火踩 P_WAR。Engineer 乘电梯（Scout 回放维持）上 2F 激活 E_CONSOLE（hold=600帧=10秒）。依赖链：Scout→Warrior→Engineer。"),
    ("L3 — The Tower（高塔）", "spring_castle · Lumina 模型 · width=1400 · 出口 (1100,80,46,56)",
     "门 Summit Gate 仅需 ALTAR。三层结构：地面→中台 (400,340,300,20)→顶台 (600,100,280,20)，顶台距地约 484px。虚空 (600,556,120,28) 仅 Engineer 免疫。EngineerConsole LIFT1 hold=540 帧（9 秒）、LIFT2 hold=420 帧（7 秒）驱动双电梯链。宝石 gem (720,78) 在顶台，底座 ALTAR (480,328) 在中台。任何角色单跳（~134px）和二段跳（~248px）都够不到约 484px 的顶台，必须双电梯接力。推荐顺序：Engineer→Scout→Warrior。"),
]
y = 1.4
for title, sub, desc in lvs:
    tb(s, 0.8, y, 11.7, 0.35, title, fs=18, color=ROSE, bold=True)
    y += 0.35
    tb(s, 0.8, y, 11.7, 0.25, sub, fs=12, color=LIGHT_GRAY)
    y += 0.3
    tb(s, 1.3, y, 10.5, 0.26, desc, fs=12, color=GRAY)
    y += 0.4
sn(s, 20)

# ════════════════════ SLIDE 21 — 强制性验证 ════════════════════
s = prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s)
hdr(s, "关卡强制性验证 & 静态校验工具")
mp(s, 0.8, 1.4, 11.7, 5.5, [
    ("设计硬约束（verify_levels.py 自动检查）", 18, TEAL, True),
    ("地面门顶部位置不能太低（≤200 像素），确保玩家无法直接跳过——门高 384 像素远超最大跳高 134 像素。", 13, GRAY, False),
    ("高台门高度不能太矮（≥145 像素），确保从下方平台无法跳过——超过最大跳高 134 像素。", 13, GRAY, False),
    ("怪物高度 ≥145 像素且顶部 ≤440 像素，确保怪物无法被跳过——和门一样的逻辑。", 13, GRAY, False),
    ("所有门的触发器必须位于门之前（x 坐标更小），否则玩家可以绕过触发器直接走到门口。", 13, GRAY, False),
    ("出口坐标必须在关卡宽度范围内，防止放置到地图外。", 13, GRAY, False),
    ("", 6, DARK, False),
    ("各关\"独狼不可能\"证明", 18, TEAL, True),
    ("L1：门需三个条件同时成立，分别位于地图不同位置。玩家一个人一次只能满足一个条件（踩踏板就不能同时放宝石、激活控制台），至少需要三个影子分别完成不同任务。", 13, GRAY, False),
    ("L2：门的三个条件分布在一层和二层。单人无法同时处于两层操作两个踏板和一个控制台。火墙挡住非战士角色去路，怪物也需要战士击杀，二层高台只有斥候能上去。", 13, GRAY, False),
    ("L3：顶层距地面约 484 像素，单跳最多约 134 像素，二段跳最多约 248 像素，都远远不够。必须双电梯接力上升，而两个控制台分布在不同楼层，需要不同角色在不同位置激活。", 13, GRAY, False),
])
sn(s, 21)

# ════════════════════ SLIDES 22-31 — 类设计 ════════════════════

CLASSES = [
    ("Game 类（上）— 属性与配置", "~2938–3950 行，__init__() 无参数",
     "变量",
     "state — 状态机字符串，取值 splash / intro / menu / level_select / settings / playing / paused / level_complete / game_complete",
     "level_index / level — 当前关卡索引和 Level 实例",
     "player — Player 实例，每回合根据 player_role 重建",
     "ghosts: List[Ghost] — 已录制的影子列表（最多 3 个）",
     "recording: List[FrameState] — 当前回合录制中的帧数据",
     "frame_in_round / round_number — 帧计数器和回合编号",
     "available_roles: List[str] — 剩余可选角色；used_roles: List[str] — 已用角色",
     "player_role: str — 当前回合玩家角色（warrior / scout / engineer）",
     "choosing_role: bool — 是否在角色选择界面；final_round: bool — 是否为最终回合",
     "fonts: dict — 五种内置字体 + 三种艺术衬线字体（title_art / menu_art / small_art）",
     "assets: dict — 角色/怪物/平台/门/按钮/背景图片 + theme_backgrounds 主题背景图",
     "models: dict — lumina 和 noctis 的 AnimatedModel 实例",
     "effects: EffectTextureAtlas — 攻击特效和交互特效的 3 帧图集",
     "sounds: UISoundManager — UI 音效管理器（click / confirm）",
     "splash: StartupSplash — 启动画面实例；intro: IntroCutscene — 开场剧情实例",
     "menu_buttons: List[MenuButton] — 主菜单四个按钮",
    ),
    ("Game 类（下）— 方法与流程", "run() 为主循环，约 20 个方法",
     "方法",
     "load_level(index) — 重置全部状态 → 解析 LEVELS[index] → 创建 Level/Player → 重置角色池",
     "select_role(role) — 从 available_roles 移除 → 设置 player_role → 重建 Player",
     "enter_final_round() — 进入最终回合，重置角色池和帧计数器",
     "start_round(save_recording) — 保存或丢弃录制 → 构造 Ghost → 重置 → 进入下一轮角色选择",
     "update_playing(attack_pressed, interact_pressed) — 每帧更新 ghosts / player / 触发器 / 怪物 / 危险区 / 录制",
     "attack_hits(actors) — 遍历怪物，检查所有 actor 攻击框碰撞 → take_damage(1)",
     "full_reset() — 清除所有影子、录制、物品、箱子、底座，回到第 1 回合",
     "clear_shadows() — 调用 full_reset() 的别名",
     "run() — 主循环：处理事件 → 状态路由 → update → draw → flip → tick(60)",
     "draw_world() / draw_hud() — 游戏画面和 HUD 渲染",
     "draw_role_select() — 角色选择卡片 UI",
     "draw_menu() / draw_level_select() / draw_settings() — 菜单系统渲染",
     "draw_pause() / draw_level_complete_overlay() / draw_game_complete_overlay() — 弹窗渲染",
     "begin_transition(callback, duration) / draw_transition_overlay() — 渐变过渡动画",
     "get_current_model_key() — L1+L2 返回 noctis，L3 返回 lumina",
    ),

    ("Player 类 — 玩家角色", "~1855–2025 行，__init__(spawn, role=\"warrior\")",
     "变量",
     "rect: pygame.Rect — 34×54 碰撞矩形",
     "x: float / y: float — 精确浮点坐标（避免 Rect 取整抖动）",
     "vx: float / vy: float — 水平/垂直速度",
     "facing: int — 朝向（1=右, -1=左），影响攻击框方向和精灵翻转",
     "grounded: bool — 是否着地，每帧在碰撞检测中更新",
     "attack_timer: int — 攻击剩余帧数（>0 时 attacking 属性为 True）",
     "attack_cooldown: int — 攻击冷却剩余帧数（=0 时才能发起新攻击）",
     "attack_flash_timer: int — 攻击闪光帧数",
     "interacting: bool — 当前帧是否按下 E 键（边沿触发）",
     "dead: bool — 死亡标记（触发重置或回合结束）",
     "role: str — 角色类型（\"warrior\"/\"scout\"/\"engineer\"）",
     "air_jump_used: bool — 二段跳是否已使用（仅 Scout）",
     "_jump_prev: bool — 上一帧跳跃键状态（边沿检测用）",
     "属性",
     "attacking → bool — attack_timer > 0",
     "attack_rect → pygame.Rect — 52×40 攻击框，根据 facing 偏移",
     "interact_range → int — Engineer 返回 84，其他返回 42",
     "方法",
     "update(keys, attack_pressed, interact_pressed, solids, moving_platforms) — 处理输入→移动→跳跃（含二段跳）→攻击计时→搭载移动平台→碰撞修正→坠崖检测",
     "reset(spawn) — 重置所有物理状态到出生点",
     "as_frame() → FrameState — 生成当前帧的录制快照",
     "view() → ActorView — 生成统一接口的 ActorView 对象",
     "apply_moving_platform_carry(platforms) — 检测脚底移动平台并同步位移",
     "draw(surf, camera, font, ...) — 渲染角色精灵（AnimatedModel.get_frame）+ 攻击特效 + 交互火花",
    ),

    ("Ghost 类 — 影子回放", "~2027–2108 行，__init__(frames, index, role=\"warrior\")",
     "变量",
     "frames: List[FrameState] — 从录制数据传入的完整帧序列",
     "index: int — 影子编号（1/2/3），决定 ActorView 的 tint 颜色",
     "role: str — 继承自录制时的角色类型",
     "rect: pygame.Rect — 34×54，位置由回放坐标设定（绝对坐标，不依赖物理）",
     "facing / attacking / interacting / grounded — 从当前帧 FrameState 读取",
     "vx: float — 根据上一帧位置差计算的水平速度",
     "attack_anim_timer: int — 本地攻击动画计时器（回放中平滑攻击特效）",
     "prev_attacking: bool — 上一帧攻击状态（边沿检测启动动画）",
     "属性",
     "interact_range → int — 同 Player（Engineer=84, 其他=42）",
     "attack_rect → pygame.Rect — 与 Player 相同的 52×40 攻击框",
     "方法",
     "update(frame_index) — 读取 frames[frame_index] → 设置位置/状态 → 检测攻击上升沿启动动画计时器",
     "view() → ActorView — 生成统一接口（is_player=False，tint 紫/粉/绿）",
     "draw(surf, camera, ...) — 半透明渲染（alpha=110）+ 攻击特效（ghost=True 降低透明度）",
    ),

    ("Level 类 — 关卡容器", "~2109–2251 行，__init__(data: Dict) 从 LEVELS 字典解析",
     "变量",
     "name / tip — 关卡名称和谜题提示文字",
     "width / spawn / exit_rect — 关卡宽度、出生点、出口矩形",
     "platforms: List[pygame.Rect] — 静态平台碰撞矩形",
     "decoration: List[pygame.Rect] — 装饰性矩形（仅渲染，无碰撞）",
     "plates: List[PressurePlate] — 压力板列表",
     "buttons: List[ButtonSwitch] — 按钮开关列表",
     "doors: List[Door] — 条件门列表",
     "moving_platforms: List[MovingPlatform] — 移动平台/电梯列表",
     "monsters: List[Monster] — 怪物列表",
     "pushable_boxes: List[PushableBox] — 可推箱子列表",
     "hazards: List[HazardZone] — 危险区域列表",
     "items: List[Item] — 可拾取物品列表",
     "item_pedestals: List[ItemPedestal] — 物品底座列表",
     "engineer_consoles: List[EngineerConsole] — 工程师控制台列表",
     "background: Color / theme: str — 背景色和主题名",
     "方法",
     "reset_dynamic() — 重置按钮/移动平台/怪物/门/压力板/控制台/箱子/底座（物品不重置，支持跨回合持久化）",
     "triggers() → Dict[str,bool] — 收集所有 PressurePlate/ButtonSwitch/EngineerConsole/ItemPedestal 的 active 状态",
     "item_pedestal_states() → Dict[str,bool] — 收集底座状态供 Door.requires_items 查询",
     "solid_rects() → List[pygame.Rect] — 统一碰撞列表（平台 + 移动平台 + 关闭的门 + 箱子）",
     "update_triggers_and_doors(actors) — 每帧更新所有触发器 → 门 → 移动平台",
     "draw(surf, camera, fonts, assets) — 按层级渲染所有实体",
    ),

    ("Monster 类 — 怪物 AI", "~1706–1854 行，__init__(rect, patrol, hp=3)",
     "变量",
     "spawn_rect / rect — 出生矩形和当前矩形（38×150）",
     "patrol: (int,int) — 巡逻左右边界",
     "hp_max / hp: int — 最大/当前生命值",
     "alive: bool — 存活状态（hp<=0 时为 False，停止更新和渲染）",
     "facing: int — 朝向（1/-1）",
     "vx: float — 移动速度（巡逻=1.4，追击=2.2）",
     "attack_cooldown: int — 攻击冷却（触发后=45，逐帧递减）",
     "hurt_cooldown: int — 受击冷却（=10，期间免疫伤害）",
     "flash: int — 白色闪烁帧数（=8）",
     "方法",
     "update(player_rect, solids) → bool — 距离<260 且同高度带→追击模式；否则巡逻。碰撞 solids 修正。攻击碰撞→返回 True（秒杀玩家）",
     "take_damage(amount=1) — hurt_cooldown<=0 时扣血 + 设置冷却/闪烁；hp<=0 → alive=False",
     "reset() — 恢复 spawn_rect / hp / alive",
     "draw(surf, camera, font, theme) — 两套主题外观 + flash 闪烁 + HP 条 + 攻击冷却警告 \"!\"",
    ),

    ("Door 类 — 条件门", "~1280–1376 行，__init__(rect, requires, name, role_gate, requires_items)",
     "变量",
     "rect: pygame.Rect — 门矩形（地面门 40×384，高台门 40×200）",
     "requires: List[str] — 需要同时满足的触发器 ID 列表（AND 逻辑）",
     "name: str — 门名称（用于渲染标签）",
     "open: bool — 当前是否开启",
     "_latched: bool — 永久锁存（一旦满足条件，永远保持开启）",
     "role_gate: Optional[str] — 角色门禁（非空时只有对应角色可通过）",
     "requires_items: List[str] — 需要同时满足的物品底座 ID 列表",
     "方法",
     "update(triggers, item_pedestals) — all(requires) AND all(requires_items) → _latched=True",
     "can_pass(actor_role) → bool — open 且（无 role_gate 或 actor_role 匹配）",
     "solid_rect() → Optional[pygame.Rect] — open 时返回 None（可通过），否则返回 rect（碰撞体）",
     "draw(surf, camera, font, theme) — 两套主题渲染（开启=光晕+OPEN，关闭=门体+条件标签）",
    ),

    ("其余关键类（上）— 关卡实体",
     "MovingPlatform / PushableBox / HazardZone / PressurePlate / ButtonSwitch / Item / ItemPedestal / EngineerConsole",
     "MovingPlatform — __init__(rect, to, trigger=None, speed=2.2)。变量：base/target (Vector2), pos, last_pos, dx, dy。方法：update(triggers) 根据 trigger 激活状态向 target 或 base 移动；reset() 回到起点。Player 通过 apply_moving_platform_carry() 搭载。",
     "PushableBox — __init__(rect, weight=1)。变量：spawn_rect, x (float)。方法：update(actors, solids) weight>=2 仅 Warrior 可推，push_speed=4.5，碰撞 solids 沿边停止。可压住 PressurePlate。",
     "HazardZone — __init__(rect, hazard_type=\"fire\")。方法：kills(actor) 检查 rect 碰撞 + HAZARD_IMMUNITIES 免疫表。三种独立渲染（火焰抖动椭圆、水波正弦、虚空粒子）。",
     "PressurePlate — __init__(trigger_id, rect)。方法：update(actors, boxes) inflate(0,22) 检测角色或箱子站立 → active=True。作为 trigger ID 供 Door 和 MovingPlatform 引用。",
     "ButtonSwitch — __init__(trigger_id, rect, hold_frames=150)。方法：update(actors) E 交互或攻击碰撞 → timer=hold_frames → active。可悬空放置强制攻击触发。",
     "Item — __init__(item_type, rect)。变量：carrier, on_ground。方法：pickup(carrier) / drop()；update(solids) 跟随 carrier 或重力下落。四种类型（gem / key_red / key_blue / orb）。",
     "ItemPedestal — __init__(trigger_id, rect, accepts_item)。方法：update(items) 检测 on_ground 物品碰撞 → active + snap 居中。作为 trigger ID 供 Door.requires_items 引用。跨回合不自动重置。",
     "EngineerConsole — __init__(trigger_id, rect, hold_frames=150)。方法：update(actors) 仅 role==ENGINEER 的交互触发 → timer=hold_frames → active。驱动 MovingPlatform 或 Door。",
    ),
    ("其余关键类（下）— UI 与特效",
     "IntroCutscene / AnimatedModel / EffectTextureAtlas",
     "IntroCutscene — __init__(slides_data, screen_size)。变量：slides（每项含 image 和 paragraphs 列表）、current、paragraph_index、fading_out、transition_duration=420ms。方法：next_slide() 先推进段落后推进幻灯片，段落内即时切换、幻灯片间淡入淡出。skip_all() 直接跳到结尾。draw() 渲染背景图 + 渐变遮罩 + 文字面板 + 段落计数器。",
     "AnimatedModel — __init__(folder, size=MODEL_DRAW_SIZE)。为 idle/run/jump/attack 四种状态各加载 3 帧 PNG。方法：get_frame(state, facing, tick) 根据状态选择对应的帧间隔（64/90/160/65ms）并返回翻转后的 Surface。PNG 缺失时自动调用 procedural 生成回退。",
     "EffectTextureAtlas — __init__() 创建 slash_lumina / slash_noctis / slash_ghost / interact 四个 3 帧效果图集。方法：load_or_generate(name, size, fallback) 尝试多路径加载 PNG，失败则调用 procedural 生成（make_slash_effect_frame / make_interact_effect_frame）。get_frame(name, tick, frame_ms) 返回当前帧。",
     "Camera — __init__() 无参数。变量：x, y（当前偏移），shake（震动强度）。方法：update(target, level_width) 跟随玩家居中并限制在关卡边界内；apply(rect) 将世界坐标转换为屏幕坐标。",
    ),
]

for ci, cls_entry in enumerate(CLASSES):
    name = cls_entry[0]
    subtitle = cls_entry[1]
    items = cls_entry[2:]  # alternating "变量"/"方法" headers and description lines
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s)
    tb(s, 0.8, 0.3, 11.7, 0.5, name, fs=24, color=DARK, bold=True)
    tb(s, 0.8, 0.7, 11.7, 0.25, subtitle, fs=11, color=LIGHT_GRAY)
    line(s, 0.8, 0.92, 11.7)
    y = 1.15
    for item in items:
        item = item.strip()
        if item in ("变量", "方法", "属性"):
            tb(s, 0.8, y, 11.7, 0.24, item, fs=12, color=TEAL, bold=True)
            y += 0.24
        else:
            tb(s, 1.3, y, 10.7, 0.24, item, fs=10, color=GRAY)
            y += 0.24
    sn(s, 22+ci)

# ════════════════════ SLIDE 32 — 架构图 ════════════════════
s = prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s)
hdr(s, "系统架构图")
mp(s, 1.0, 1.4, 11.3, 5.8, [
    ("┌──────────────────────────────────────────────────────────────┐", 13, GOLD, True),
    ("│                    Game（主控制器）                          │", 13, GOLD, True),
    ("│  状态机 · 角色管理 · 事件循环 · 渲染调度 · 渐变过渡           │", 13, GOLD, True),
    ("└──────────────┬───────────────────────┬──────────────────────┘", 13, GOLD, True),
    ("               │                       │", 13, GOLD, True),
    ("    ┌──────────▼──────────┐  ┌─────────▼────────────────────┐", 13, TEAL, True),
    ("    │    游戏世界层        │  │       UI / 表现层             │", 13, TEAL, True),
    ("    │                    │  │                              │", 13, TEAL, True),
    ("    │  Level ──────────► │  │  StartupSplash  启动画面     │", 12, DARK, False),
    ("    │   ├─ Platform      │  │  IntroCutscene   开场剧情    │", 12, DARK, False),
    ("    │   ├─ Door          │  │  Menu / LevelSelect / Set   │", 12, DARK, False),
    ("    │   ├─ Trigger 系列  │  │  Pause / Complete 弹窗      │", 12, DARK, False),
    ("    │   ├─ Monster       │  │  RoleSelect  角色选择        │", 12, DARK, False),
    ("    │   ├─ HazardZone    │  │  HUD  游戏内信息面板        │", 12, DARK, False),
    ("    │   ├─ Item/Pedestal │  │                              │", 12, DARK, False),
    ("    │   └─ PushableBox   │  └──────────────────────────────┘", 12, DARK, False),
    ("    └──────────┬─────────┘", 13, TEAL, True),
    ("               │", 13, TEAL, True),
    ("    ┌──────────▼──────────────────────────────────────────┐", 13, ROSE, True),
    ("    │                Actor 系统                             │", 13, ROSE, True),
    ("    │                                                      │", 13, ROSE, True),
    ("    │  Player ──录制──► FrameState[] ──回放──► Ghost[]     │", 12, DARK, False),
    ("    │    │                     │                │           │", 12, DARK, False),
    ("    │    │              每帧精确坐标       G1  G2  G3       │", 12, DARK, False),
    ("    │    └── 互动 ────────────── 攻击/触发 ──────┘           │", 12, DARK, False),
    ("    │                                                      │", 12, DARK, False),
    ("    │  ActorView（统一接口）：rect / facing / attacking     │", 12, DARK, False),
    ("    │  / interacting / is_player / tint / role              │", 12, DARK, False),
    ("    └──────────────────────────────────────────────────────┘", 13, ROSE, True),
])
sn(s, 32)

# ════════════════════ SLIDE 33 — 已完成功能 ════════════════════
s = prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s)
hdr(s, "开发状态：已完成功能", "共 13 项，涵盖引擎、关卡、UI、工具")
items_done = [
    "录制与回放系统：3 个影子槽位，每回合 10 秒共 600 帧精确录制，每帧记录位置、朝向、攻击、交互、着地、二段跳状态和角色类型共 8 个字段",
    "三角色差异化系统：战士（攻击+免疫火+推重箱）、斥候（二段跳+免疫水）、工程师（远程交互+免疫虚空+操作控制台），各有独特的能力组合和限制",
    "自由录制顺序选择：每回合开始前弹出卡片式角色选择界面，已用角色灰色锁定不可再选，支持鼠标点击和数字键 1/2/3 快捷操作，角色顺序本身就是谜题",
    "7 幕开场剧情动画：中英文双语故事，CJK 多字体回退渲染，长文本按段落拆分逐段展示（同背景图不变），幻灯片间淡入淡出过渡，支持任意键翻页和 Esc 跳过",
    "10 种谜题实体：压力板、按钮开关、条件门、移动平台/电梯、怪物 AI、可推箱子、危险区域、可拾取物品、物品底座、工程师控制台，全部通过关卡字典数据驱动配置",
    "两套视觉主题：血月废墟（暗红石砖+荆棘+Noctis 模型+深红特效）和春日城堡（浅色石砖+草地+花瓣+Lumina 模型+金色特效），含独立的平台、机关、怪物、出口渲染",
    "3 个完整谜题关卡：哨兵（战斗+火墙+桥梁+宝石）、升降机（双层结构+影子接力链）、高塔（三层垂直+虚空+双电梯），各有唯一正确解和强制性验证",
    "启动画面：全屏艺术图背景，樱花和蔷薇粒子动画飘落，金色进度条，主题句展示",
    "主菜单系统：艺术衬线标题+金色微光动画，四个菜单按钮支持 hover 发光，环境粒子持续飘落，含关卡选择和设置界面",
    "暂停和通关弹窗：统一视觉小说风格模态弹窗，半透明遮罩+金色装饰+主题文案，列出全部快捷键操作",
    "HUD 系统：左上角信息面板显示剩余时间、当前角色、回合数、影子数量，右侧录制进度条，Scout 二段跳可用提示",
    "渐变过渡动画：所有场景切换使用 begin_transition 机制，支持 680~900ms 可配置的淡入淡出效果",
    "静态关卡校验工具：verify_levels.py 自动检查门高度约束、怪物可跳过性、触发器位置合法性、出口范围",
]
y = 1.4
for item in items_done:
    tb(s, 1.2, y, 11.0, 0.38, item, fs=13, color=GRAY)
    y += 0.42
sn(s, 33)

# ════════════════════ SLIDE 34 — 开发中 / 近期计划 ════════════════════
s = prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s)
hdr(s, "开发状态：开发中 & 近期计划")
items_wip = [
    "单向平台：允许角色从下方跳上穿透，从上方可正常站立，丰富垂直空间谜题设计",
    "传送门：角色进入指定区域后瞬间传送到目标坐标，支持单向和双向传送",
    "音效与背景音乐集成：UISoundManager 已预留 ui_click 和 ui_confirm 音效加载逻辑，需补充游戏内音效素材和背景音乐",
    "更多谜题关卡：利用现有的完整实体工具包设计第四关及更多，探索新的谜题组合",
    "手柄和游戏控制器支持：接入 pygame.joystick 模块，实现摇杆移动和按钮映射",
    "难度与辅助选项：允许玩家调整回合时长、开启谜题提示、降低怪物血量等",
    "性能优化：粒子数量可配置、低端机器适配、减少不必要的 Surface 创建",
]
y = 1.5
for item in items_wip:
    tb(s, 1.2, y, 11.0, 0.5, item, fs=14, color=GRAY)
    y += 0.65
sn(s, 34)

# ════════════════════ SLIDE 35 — 远期设想 ════════════════════
s = prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s)
hdr(s, "开发状态：远期设想")
items_future = [
    "关卡编辑器 GUI：拖拽式可视化谜题设计工具，所见即所得地放置实体、配置参数，一键导出为标准 LEVELS 字典格式",
    "在线排行榜：速通成绩上传与排名系统，按关卡和角色配置分类，展示全球玩家最佳成绩",
    "故事分支结局：根据最终回合玩家选择的角色触发不同的剧情尾声（Lumina 结局 / Noctis 结局 / 隐藏结局）",
    "双人合作模式：两位玩家通过网络或本地分屏同时控制不同角色解谜，实时协作而非异步录制",
    "Steam 发布：完整的商业化包装，包括成就系统、云存档、创意工坊支持（玩家自制关卡分享）",
]
y = 1.6
for item in items_future:
    tb(s, 1.2, y, 11.0, 0.6, item, fs=14, color=GRAY)
    y += 0.8
sn(s, 35)

# ════════════════════ SLIDE 36 — 致谢 ════════════════════
s = prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s, BG_WHITE)
top_bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, Inches(0.12)); top_bar.fill.solid(); top_bar.fill.fore_color.rgb = GOLD; top_bar.line.fill.background()
bot_bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, H-Inches(0.06), W, Inches(0.06)); bot_bar.fill.solid(); bot_bar.fill.fore_color.rgb = GOLD; bot_bar.line.fill.background()
tb(s, 1.5, 2.3, 10.3, 1.0, "感谢观看", fs=52, color=DARK, bold=True, align=PP_ALIGN.CENTER)
line(s, 4.5, 3.4, 4.3)
tb(s, 1.5, 3.8, 10.3, 0.5, "Shadow Echo  —  桃花与黑蔷薇", fs=22, color=GOLD, align=PP_ALIGN.CENTER)
tb(s, 1.5, 4.5, 10.3, 0.5, "录制 · 回放 · 救赎  |  Recording · Replay · Redeem", fs=18, color=GRAY, align=PP_ALIGN.CENTER)
tb(s, 1.5, 5.5, 10.3, 0.4, "pygame + Python 3.13  |  单文件 ~3950 行  |  2026-06-06", fs=14, color=LIGHT_GRAY, align=PP_ALIGN.CENTER)
sn(s, 34)

# ── Save ──
prs.save(OUT)
print(f"PPT 已保存: {OUT}")
print(f"共 {len(prs.slides)} 页")
