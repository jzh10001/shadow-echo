# -*- coding: utf-8 -*-


"""
Shadow Echo -- 2D 动作解谜游戏原型
核心机制：时间循环录制与回放--录制过去自己的行动，让影子与现在的自己协作解谜。

运行方式：
    pip install pygame
    python shadow_echo.py

操作说明：
    A / D 或 ← / →        : 左右移动
    W / 空格 / ↑          : 跳跃
    鼠标左键 / J          : 近战攻击
    E                     : 与按钮/机关交互（拾取/丢弃物品）
    Esc / P               : 暂停
    R                     : 重新开始当前回合
    C                     : 清除所有已录制的影子
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple, Optional
import math
import os
import sys
import io
from pathlib import Path

try:
    import pygame
except ModuleNotFoundError as exc:
    print("pygame is required. Install it with: pip install pygame")
    raise exc

BASE_DIR = Path(__file__).resolve().parent
ASSET_DIR = BASE_DIR / "assets"

# 常见素材目录。把图片放在脚本同级、assets/、assets/images/ 或中文目录里都能找到。
ASSET_SEARCH_DIRS = [
    BASE_DIR,
    ASSET_DIR,

    # 你的开场剧情图目录：
    # C:\Users\21587\Desktop\shadow_echo_project\assets\背景故事
    ASSET_DIR / "背景故事",

    ASSET_DIR / "images",
    ASSET_DIR / "img",
    ASSET_DIR / "ui",
    BASE_DIR / "图片",
    BASE_DIR / "剧情图片",
    BASE_DIR / "开场剧情",
    BASE_DIR.parent / "图片",
    BASE_DIR.parent / "剧情图片",
    BASE_DIR.parent / "开场剧情",
]

# 关卡背景原代码只找 ../关卡背景；这里改成多目录候选，避免放在同级目录时加载失败。
LEVEL_BACKGROUND_DIRS = [
    # 你的关卡背景图目录：
    # C:\Users\21587\Desktop\shadow_echo_project\assets\关卡背景
    ASSET_DIR / "关卡背景",

    BASE_DIR / "关卡背景",
    ASSET_DIR / "backgrounds",
    BASE_DIR.parent / "关卡背景",
    Path.cwd() / "关卡背景",
]


def unique_existing_paths(paths):
    """去重并保留存在的路径。"""
    result = []
    seen = set()
    for raw in paths:
        try:
            path = Path(raw)
        except TypeError:
            continue
        key = str(path.resolve()) if path.exists() else str(path)
        if key in seen:
            continue
        seen.add(key)
        if path.exists():
            result.append(path)
    return result


def resource_candidates(name, extra_dirs=None):
    """根据文件名生成素材候选路径。支持绝对路径、相对路径和常见素材目录。"""
    try:
        path = Path(name)
    except TypeError:
        return []
    if path.is_absolute():
        return [path]

    # 允许 jpg / jpeg / png / webp 互相兜底，避免文件扩展名不一致导致加载失败。
    variants = [path]
    if path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
        for ext in (".png", ".jpg", ".jpeg", ".webp"):
            alt = path.with_suffix(ext)
            if alt not in variants:
                variants.append(alt)

    dirs = []
    if extra_dirs:
        dirs.extend(Path(d) for d in extra_dirs)
    dirs.extend(ASSET_SEARCH_DIRS)

    candidates = []
    # 若 name 本身带子目录，先从 BASE_DIR 相对路径找。
    for variant in variants:
        candidates.append(BASE_DIR / variant)
    for d in dirs:
        for variant in variants:
            candidates.append(d / variant)
    return unique_existing_paths(candidates)


def _pygame_load_image_path(path: Path) -> pygame.Surface:
    """加载图片。普通路径失败时，用 bytes/file-like 方式兜底，减少中文路径在部分 Windows 环境下的失败。"""
    try:
        return pygame.image.load(str(path))
    except Exception as first_error:
        try:
            with path.open("rb") as f:
                return pygame.image.load(f, path.name)
        except Exception:
            try:
                return pygame.image.load(io.BytesIO(path.read_bytes()), path.name)
            except Exception:
                raise first_error


def load_image(name, size=None, alpha=True):
    """从常见素材目录加载单张图片，失败返回 None。"""
    paths = resource_candidates(name)
    if not paths:
        return None
    return load_image_candidates(paths, size=size, alpha=alpha)


def load_image_candidates(paths, size=None, alpha=True):
    """从候选路径列表中加载第一张存在的图片，全部不存在返回 None。"""
    for path in unique_existing_paths(paths):
        try:
            img = _pygame_load_image_path(path)
            img = img.convert_alpha() if alpha else img.convert()
            if size is not None:
                img = pygame.transform.smoothscale(img, size)
            return img
        except Exception as exc:
            print(f"[asset] 图片加载失败: {path} -> {exc}")
            continue
    return None


def load_sound_candidates(paths):
    """从候选路径列表中加载第一个存在的音效文件，失败返回 None。"""
    for raw_path in paths:
        try:
            path = Path(raw_path)
        except TypeError:
            continue
        if not path.exists():
            continue
        try:
            return pygame.mixer.Sound(str(path))
        except Exception:
            continue
    return None


def scale_surface_cover(image: pygame.Surface, target_size: Tuple[int, int]) -> pygame.Surface:
    """按 Cover 模式缩放--铺满目标区域，超出部分裁剪，保持宽高比。"""
    tw, th = target_size
    iw, ih = image.get_size()
    if iw <= 0 or ih <= 0:
        return pygame.Surface(target_size)
    scale = max(tw / iw, th / ih)
    new_size = (max(1, int(iw * scale)), max(1, int(ih * scale)))
    scaled = pygame.transform.smoothscale(image, new_size)
    result = pygame.Surface(target_size)
    result.blit(scaled, ((tw - new_size[0]) // 2, (th - new_size[1]) // 2))
    return result


def scale_surface_fit(image: pygame.Surface, target_size: Tuple[int, int]) -> pygame.Surface:
    """按 Fit 模式缩放--完整显示图片内容，不裁剪，留黑边（letterbox）。"""
    tw, th = target_size
    iw, ih = image.get_size()
    if iw <= 0 or ih <= 0:
        return pygame.Surface(target_size)
    scale = min(tw / iw, th / ih)
    new_size = (max(1, int(iw * scale)), max(1, int(ih * scale)))
    scaled = pygame.transform.smoothscale(image, new_size)
    result = pygame.Surface(target_size)
    result.fill((0, 0, 0))
    result.blit(scaled, ((tw - new_size[0]) // 2, (th - new_size[1]) // 2))
    return result


def load_cover_image_candidates(paths, size: Tuple[int, int], alpha: bool = False):
    """加载图片并按 Cover 模式缩放填满指定尺寸。"""
    img = load_image_candidates(paths, alpha=alpha)
    if img is None:
        return None
    return scale_surface_cover(img, size)


def load_fit_image_candidates(paths, size: Tuple[int, int], alpha: bool = False):
    """加载图片并按 Fit 模式缩放以适应指定尺寸。"""
    img = load_image_candidates(paths, alpha=alpha)
    if img is None:
        return None
    return scale_surface_fit(img, size)


# ═══════════════════════════════════════════════════════════
# 全局配置参数
# ═══════════════════════════════════════════════════════════

# 窗口尺寸与帧率
WIDTH, HEIGHT = 1100, 640
FPS = 60

# 关卡背景图片目录：保留旧变量兼容，但实际加载会遍历 LEVEL_BACKGROUND_DIRS。
LEVEL_BACKGROUND_DIR = LEVEL_BACKGROUND_DIRS[0]

# 每回合录制时长（秒）及对应的帧数
ROUND_SECONDS = 15
ROUND_FRAMES = ROUND_SECONDS * FPS  # 10秒 × 60帧 = 600帧

# 最多可保存的影子数量（三个角色各录一个）
MAX_SHADOWS = 3

# 玩家物理参数
PLAYER_SIZE = (34, 54)       # 碰撞矩形 宽×高
GRAVITY = 0.85               # 每帧重力加速度
MOVE_SPEED = 5.2             # 水平移动速度（像素/帧）
JUMP_SPEED = -15.5           # 跳跃初速度（负值=向上）
MAX_FALL = 18                # 最大下落速度

TITLE = "Shadow Echo - pygame prototype"

# 动画帧间隔（毫秒）-- 控制各状态下精灵帧的切换速度
ANIM_SPEED_IDLE = 180        # 待机动画
ANIM_SPEED_RUN = 90          # 跑步动画
ANIM_SPEED_JUMP = 160        # 跳跃动画
ANIM_SPEED_ATTACK = 65       # 攻击动画

# 玩家攻击时序（帧）-- 每个攻击动作的生命周期
PLAYER_ATTACK_DURATION = 11   # 攻击判定持续帧数（约0.18秒）
PLAYER_ATTACK_COOLDOWN = 18   # 攻击冷却帧数（两次攻击的最小间隔）
PLAYER_ATTACK_FLASH = 5       # 攻击闪光帧数（视觉反馈）

# 斩击特效的程序化生成参数 -- 三帧分别控制透明度、粗细和偏移
SLASH_ALPHA = [105, 175, 85]
SLASH_THICKNESS = [3, 5, 2]
SLASH_OFFSET = [-10, 0, 10]

# 怪物行为参数
MONSTER_ATTACK_COOLDOWN = 45  # 攻击冷却（帧）-- 两次攻击的最小间隔
MONSTER_HURT_COOLDOWN = 10    # 受击冷却（帧）-- 防止同一帧被多次判定
MONSTER_FLASH_DURATION = 8    # 受击闪烁持续帧数

# ═══════════════════════════════════════════════════════════
# 角色系统 -- 三角色各有独特能力和免疫属性
# ═══════════════════════════════════════════════════════════
ROLE_WARRIOR = "warrior"       # 战士：可攻击怪物、免疫火焰、可推重箱
ROLE_SCOUT = "scout"           # 斥候：二段跳、免疫水流
ROLE_ENGINEER = "engineer"     # 工程师：远程交互（84px）、免疫虚空、操作控制台
ROLES = [ROLE_WARRIOR, ROLE_SCOUT, ROLE_ENGINEER]

# 危险区域免疫表 -- 每种危险类型对应一个免疫角色
HAZARD_IMMUNITIES = {"fire": ROLE_WARRIOR, "water": ROLE_SCOUT, "void": ROLE_ENGINEER}

SCOUT_JUMP_MULTIPLIER = 0.85          # 二段跳的速度倍率（比普通跳跃弱15%）
ENGINEER_INTERACT_RANGE = 84          # 工程师的交互距离（普通角色为42px）


# ═══════════════════════════════════════════════════════════
# 开场剧情数据 -- 7页幻灯片，讲述 Lumina 与 Noctis 的背景故事
# ═══════════════════════════════════════════════════════════

CUTSCENE_SLIDES = [
    {
        "image": "picture1.jpg",
        "text": (
            "Lumina 生来便是人界城堡中的公主。她住在高墙与花窗之后，"
            "被丝绸、甜点、赞美与规矩包围。人们说她像春日里盛放的桃花，"
            "柔软、甜美、惹人怜爱，可只有她自己知道，"
            "那份美丽之下藏着怎样的脆弱。"
            "她胆怯、懦弱，习惯听从别人的安排，不敢反驳，也不敢选择。"
            "她像一朵被养在温室里的花，稍有风雨，便会低头哭泣。"
        ),
    },
    {
        "image": "picture2.jpg",
        "text": (
            "Noctis 则生于魔界的荒芜边境。她不是公主，也没有家人庇护。"
            "自幼孤苦无依的她，在追杀、背叛与折磨中长大。"
            "为了活下去，她学会了冷漠，学会了狠毒，"
            "也学会了把所有感情都藏进黑暗里。"
            "她像一株生长在荆棘中的黑蔷薇，危险、阴暗、美丽却不可触碰。"
            "她憎恨世界，也不相信任何温柔。"
        ),
    },
    {
        "image": "picture3.jpg",
        "text": (
            "命运的回响，在某一天悄然开始。\n\n"
            "那日，Lumina 独自在城堡后花园游赏。她穿过熟悉的花径，"
            "却意外发现了一片从未见过的桃林。粉白色的花瓣随风飘落，"
            "像一场温柔到不真实的梦。她被桃花吸引，越走越深，直到迷失在林中。\n"
            "慌乱之中，她听见流水声，便顺着声音来到一条清澈的小河边。"
            "她本以为终于找到了出口，可当她低头看向河面时，"
            "却惊恐地发现--水中倒映出的并不是自己的脸。\n"
            "那是一名坐在荆棘丛中的黑衣少女。"
            "她银白色的长发垂落在肩头，眼神淡漠，"
            "身旁盛开着深红近黑的蔷薇，枝条上的尖刺像无声的警告。"
        ),
    },
    {
        "image": "picture4.jpg",
        "text": (
            "与此同时，Noctis 正在另一个世界坠落。\n\n"
            "她被仇人追杀，重伤之下失足跌入魔界中象征死亡的煞渊。"
            "所有人都以为坠入那里的人必死无疑，"
            "连 Noctis 自己也以为一切终于结束了。\n"
            "可当她再次睁开眼时，她并没有死，"
            "而是落在一片遍布荆棘的黑蔷薇丛中。"
            "她抱着膝盖坐在一堵爬满荆棘的断壁上，第一次感到茫然。"
            "她不知道自己为何还活着，也不知道这里究竟是哪里。\n"
            "然后，她抬起头，看见头顶有一片倒悬的湖面。\n"
            "湖面清澈得像另一片天空。她望向其中，"
            "发现自己的影子竟变成了一位衣着华丽的金发公主。"
            "那公主站在桃花与溪水之间，脸上写满了惊惶，"
            "却依旧美得像春天本身。"
        ),
    },
    {
        "image": "picture5.jpg",
        "text": (
            "于是，桃花中的公主与荆棘里的魔女，"
            "隔着同一片水面，看见了彼此。\n\n"
            "最初，她们都以为对方只是幻觉。"
            "Lumina 害怕 Noctis 身上的黑暗，"
            "Noctis 也厌恶 Lumina 那种被保护得过分干净的天真。"
            "可孤独与好奇最终让她们开口交谈。"
            "她们互相试探，互相嘲讽，也互相询问。\n"
            "可当她们想要离开时，却发现自己早已被困在这个奇异的幻境之中。\n"
            "一个神秘的声音告诉她们：若想离开，便必须完成幻境中的试炼。"
            "每当其中一人踏上任务，另一人便会回到那条河边，"
            "只能透过河面观察、提醒、等待。"
            "若她们沉默不语，或拒绝配合，试炼便会停滞，"
            "二人将永远被困在桃花与荆棘交界的回响之境。"
        ),
    },
    {
        "image": "picture6.jpg",
        "text": (
            "于是，两个命运截然不同的少女，"
            "开始了并肩却又分离的冒险。\n\n"
            "Lumina 在试炼中一次次摔倒、哭泣、害怕，"
            "却也一次次在 Noctis 的注视下重新站起。"
            "她开始学会判断，学会坚持，"
            "学会在危险面前不再等待救援。"
            "她仍然会胆怯，却能在关键时刻迈出脚步；"
            "她仍然柔软，却不再轻易折断。"
            "桃花依旧盛放，但根系终于穿透温室，扎进真实的土地。\n\n"
            "Noctis 也在旅途中一点点改变。"
            "她依旧阴冷，依旧记得那些伤害与仇恨，也从不轻易宽恕任何人。"
            "可 Lumina 的笑声、撒娇、笨拙的关心，"
            "像一束不讲道理的光，偏偏照进了她封闭已久的心。"
            "她开始学会表达愤怒之外的情绪，开始愿意分享自己的过去，"
            "开始明白守护并不等同于软弱。"
            "黑蔷薇依旧带刺，却第一次愿意为某个人盛开。\n\n"
            "在一次又一次的试炼尽头，她们终于明白，"
            "所谓「回响」并不是单纯的幻境，"
            "而是彼此灵魂中缺失的另一半。\n"
            "Lumina 教会 Noctis 如何去爱，"
            "Noctis 教会 Lumina 如何变强。"
            "一个象征 self-growth，一个象征 self-redemption；"
            "一个是桃花，一个是荆棘黑蔷薇；"
            "一个从脆弱走向勇敢，一个从仇恨走向救赎。"
        ),
    },
    {
        "image": "picture7.jpg",
        "text": (
            "最终，她们一同打破了倒映着彼此命运的湖面。\n\n"
            "水光碎裂，桃花落入荆棘，黑蔷薇攀上春风。"
            "两个原本只能隔着倒影相望的少女，终于在现实中相遇。\n"
            "Lumina 奔向 Noctis，Noctis 张开双臂接住了她。\n\n"
            "从此，公主不再被囚于城堡，魔女也不再独自走向黑暗。\n"
            "她们成为彼此的归处，也成为彼此余生的誓言。\n\n"
            "Lumina 会继续勇敢地向前走，\n"
            "而 Noctis 将永远守护她。\n\n"
            "桃花与黑蔷薇，在同一个世界里并肩盛放。"
        ),
    },
]
# ═══════════════════════════════════════════════════════════
# 每关前置剧情（仅供展示一次）-- 文本 + 背景图列表
# ═══════════════════════════════════════════════════════════

LEVEL_CUTSCENES = [
    # Level 1：春庭初响
    [
        "城堡后花园一如往日明亮，阳光落在洁白的城墙与金色亭台之间，桃花开得盛大而温柔。粉白色的花瓣被风卷起，像一场没有尽头的春雪，轻轻落在草地、篱墙与喷香的玫瑰藤上。",
        "Lumina 原本只是想在午后的花园中短暂逃离礼仪课。她穿过熟悉的回廊，走向那座镶着金边的白色亭子。可今日的花园似乎比从前更深，桃树的枝影遮住了来时的路，玫瑰藤悄悄攀上城墙，连空气中都浮动着一种陌生的回声。",
        "她听见有人在水中低语。「别再往前走了。」",
        "Lumina 猛然回头，却没有看见任何人。她只在亭边的浅池里，看见一抹银白色的影子。那不是她的倒影，而是 Noctis。黑衣少女站在一片昏暗的废墟之间，隔着水面冷冷望着她。",
        "这是她们第一次真正踏入试炼。神秘声音告诉她们，春庭是回响之境的入口。这里看似温柔，却会用最柔软的花与最甜美的梦困住胆怯者。若 Lumina 无法找到藏在花园深处的「初响之铃」，她就会永远沉睡在这片完美的春色里。",
        "Noctis 不能进入这片花园，只能从水面另一端观察。她看见花径不断改变方向，看见亭台后的影子在移动，也看见某些桃花树下埋着暗淡的荆棘。她提醒 Lumina 避开那些会吞没脚步的花影，也用尖锐的话语催促她不要哭。",
        "Lumina 一开始确实害怕。她不敢踏上忽然裂开的石径，不敢靠近会低声呼唤她名字的花丛，更不敢独自走入被藤蔓覆盖的小门。可每当她停下时，水面中的 Noctis 都会冷淡地说：「害怕没有用。你要自己走。」",
        "于是 Lumina 第一次没有等待别人牵她的手。她提起裙摆，穿过飞舞的花瓣，拨开带刺的玫瑰藤，终于在白亭中央发现了一枚悬挂在金色穹顶下的小铃。她伸手触碰时，铃声清澈响起，整座花园随之震动。桃花纷纷落下，像春天在为她让路。",
        "当幻境的出口出现，Lumina 回头望向水面。「我做到了，对吗？」\nNoctis 沉默片刻，轻轻别开脸。「勉强算是。」\n可在她眼底，Lumina 看见了第一次并不冰冷的光。"
    ],
    # Level 2：血月黑蔷薇
    [
        "第二次试炼开启时，轮到 Noctis 独自前行。她从黑蔷薇丛中醒来。眼前不再是魔界熟悉的荒土，而是一座被血月照亮的古老废墟。残破的石门孤立在夜色中，砖缝间爬满荆棘，深红色的玫瑰在黑暗里盛放，像凝固的血。",
        "Noctis 很快明白，这里不是普通废墟。这是她记忆中的伤口。断壁上浮现出旧日追杀者的影子，荆棘低声复述她曾听过的嘲笑与背叛。每一朵黑红色玫瑰都藏着一段过去：饥饿、逃亡、欺骗、疼痛，以及她第一次学会把心封起来的夜晚。",
        "Lumina 被困在另一侧的河边，只能通过水面看着 Noctis。她从未见过这样的夜，也从未见过 Noctis 如此沉默。平日里冷酷强硬的魔女，此刻站在血月下，像一柄被反复折断又强行接回的刀。",
        "神秘声音宣布，这一关的试炼名为「血月黑蔷薇」。Noctis 必须穿过废墟，摘下石门最高处的黑蔷薇之心。只有承认痛苦，而不是继续被痛苦驱使，她才能让通往下一关的道路出现。",
        "Noctis 冷笑着拒绝。「我不需要承认任何东西。」可废墟不会因她的固执而消失。荆棘从地底钻出，缠住她的脚踝。血月下的影子变成一个个敌人，逼迫她不断战斗。她越是愤怒，玫瑰开得越盛，尖刺也越深。",
        "Lumina 在水面另一边急得几乎哭出来。她无法帮 Noctis 挡下攻击，只能一遍遍呼喊她的名字。「Noctis，不要只看那些影子！那不是现在的你！」",
        "Noctis 起初并不回答。直到她在废墟中央看见幼年的自己--那个浑身是伤、抱着膝盖躲在墙角里的小女孩。那孩子抬头望着她，眼里没有仇恨，只有疲惫和茫然。Noctis 的手第一次颤抖了。",
        "她终于放下武器，走向那个幼小的影子。荆棘刺进她的掌心，她却没有后退。她轻轻抱住了过去的自己。血月的红光在这一刻黯淡下来。石门上的黑蔷薇悄然盛开，花心中浮现出一枚暗色晶核。",
        "Noctis 将它取下时，废墟深处的怒吼逐渐平息。Lumina 隔着水面轻声说：「你不是一个人了。」Noctis 没有立刻回答。过了很久，她低声道：「我知道。」那一刻，血月之下的黑蔷薇，第一次不再只是仇恨的象征。它也可以是活下来的证明。",
    ],
    # Level 3：昼夜桃林
    [
        "第三关的试炼由两幅世界共同组成。Lumina 进入的是白昼桃林。那里天空澄澈，云朵柔软，山影淡远，桃花从枝头开到道路尽头。几只小鸟停在枝上歌唱，清亮的鸣声像为旅人指路。",
        "而 Noctis 所见的，却是同一片桃林的夜晚。月牙悬在浓云之间，林中雾气弥漫，桃花褪成冷淡的灰紫色。萤火虫在树影间闪烁，像散落的星屑。道路变得模糊，枝条交错成幽深的拱门。",
        "这一关名为「昼夜桃林」。神秘声音告诉她们，这片桃林只有在昼与夜同时被理解时，真正的道路才会显现。Lumina 能看见白昼中的生机，却看不见隐藏的危险；Noctis 能看见夜色里的暗流，却无法触碰白昼中的机关。",
        "起初，Lumina 被白昼桃林的美丽吸引。鸟儿为她唱歌，她忍不住想跟着鸟鸣走。可 Noctis 在夜色中看见，那些最甜美的鸟鸣来自没有影子的树。「左边那条路不能走。」Noctis 冷声提醒。Lumina 抱怨着，但还是乖乖绕开了。",
        "随后她们发现，白昼里 Lumina 能听懂鸟儿真正的歌声--提示花瓣落下的顺序、石头排列的方向；夜晚里 Noctis 能看见萤火虫组成的隐秘路径，也能看穿树影伪装出的陷阱。她们一边争执，一边配合。",
        "在桃林最深处，她们终于抵达同一棵树的两面。Lumina 按照鸟鸣的节奏轻轻触碰花枝，Noctis 循着萤火的轨迹割断缠绕树根的暗藤。当最后一根藤蔓落下，一枝并蒂桃花从树心生长出来。",
        "Lumina 与 Noctis 同时伸手，隔着水面触碰那枝花。刹那间，白昼与黑夜重叠。她们听见彼此的心跳，像隔着很远，又像从未分离。Lumina 笑着说：「原来白天和夜晚也可以长在同一枝花上。」Noctis 看着那枝并蒂桃花，声音低得几乎被风吹散。「就像你和我。」",
    ],
    # Level 4：雾蚀遗城
    [
        "第四关的入口，是一片被雾吞没的古城废墟。这里没有桃林的明亮，也没有血月废墟那样直白的残酷。残破的塔楼与拱门立在灰蓝色的雾中，石墙上爬满苔藓与藤蔓，黑色玫瑰在碎石间孤独开放。",
        "Lumina 与 Noctis 这一次被允许同时进入试炼，却并不能一直看见彼此。雾会吞没声音，也会扭曲方向。她们一前一后踏入遗城，很快便被分隔在不同的废墟之间。",
        "这一关名为「雾蚀遗城」。神秘声音告诉她们，这座城市曾因恐惧而毁灭。城中居民害怕黑暗，便试图驱逐所有与魔界有关的存在；后来他们又害怕失去光明，于是囚禁了所有象征春天与希望的灵魂。恐惧让他们互相伤害，最终整座城被雾吞噬。",
        "要通过这里，她们必须点亮遗城中央的三座回响碑：勇气、信任与守护。第一座碑藏在倒塌的钟楼下。Lumina 独自进入残破长廊，周围黑烟化作她最害怕的声音：宫廷教师的责备、贵族们的议论、父王失望的叹息。",
        "Lumina 颤抖着停下脚步。可这一次，她没有哭着后退。她想起 Noctis 曾经说过的话：害怕没有用，但害怕时仍然前进，就是勇气。她握紧手中的桃枝，走向黑烟最深处。第一座碑亮起。",
        "第二座碑位于断裂的拱桥之上。Noctis 必须穿过被黑玫瑰缠绕的石桥。桥下雾气翻涌，幻化成她昔日仇人的脸。他们讥笑她，说没有人会真正信任一个从黑暗里爬出来的人。Noctis 的眼神瞬间冷了下来。",
        "可当她本能地想用力量撕碎幻象时，Lumina 的声音从远处传来，微弱却坚定：「Noctis，我在这里。我会等你。」这句话穿过雾，像一束小小的光。Noctis 收起利刃，一步步走过拱桥。第二座碑亮起。",
        "第三座碑在遗城中央。当她们终于重逢时，雾中出现了真正的守关者--一只伏在高处断壁上的黑豹。它的眼睛如金色火焰，背脊生着尖刺般的暗影毛发。它是遗城恐惧凝成的化身。",
        "黑豹扑下时，Lumina 没有躲到 Noctis 身后，而是举起桃枝释放花光，为 Noctis 照亮黑豹真正的影子。Noctis 踏入阴影，斩断缠绕在黑豹身上的怨雾，却没有杀死它。她们终于明白，守护并不是一个人挡在另一个人面前--守护是并肩站立。",
        "桃花的光与黑蔷薇的影交织在一起，落在黑豹额前。黑豹停止咆哮，让出道路。当她们一同触碰最后的石碑时，整座遗城响起久违的钟声。雾气散开，废墟间生出新的花。遗城不再只是毁灭的遗迹，它成为她们彼此信任的证明。",
    ],
    # Level 5：云岭归屋
    [
        "离开雾蚀遗城后，Lumina 与 Noctis 踏入了一条通往群山深处的石径。这里与之前的废墟截然不同。山风清澈，云雾在峡谷间缓缓流动，远处有雪白的瀑布从高崖落下。",
        "她们沿着石径前行，穿过一片开满野花的山坡，终于看见了一座小屋。木屋坐落在山谷边缘，屋顶覆着深色瓦片，烟囱里升起细细的白烟。樱花树在屋旁盛放，粉白花瓣落在井沿与石板路上。",
        "门自动打开，桌上摆着热茶、面包和两副餐具，像有人早已知道她们会来。窗边放着两件干净的斗篷，一件浅金色，一件黑红色。神秘声音在此时响起：「第五关，云岭归屋。」",
        "「真正的试炼不只存在于危险中，也存在于安宁里。若你们选择留在这里，山谷会给你们一座永不破败的屋子、一场永不结束的春天。」",
        "Lumina 的手轻轻颤了一下。她从小住在宏伟却冰冷的城堡里，从未真正拥有过这样小而温暖的家。而 Noctis 也沉默了。她曾经逃亡太久，从未想过有一天会有一扇门愿意为她打开，有一盏灯愿意在夜里为她亮着。",
        "小屋温柔得几乎残忍。那天夜里，山谷下起细雨。她们坐在炉火旁，谁也没有说话。窗外花瓣被雨打落，像不舍离去的梦。Lumina 很轻地开口：「也许……我们可以休息一天。」",
        "就在这时，屋中的镜子忽然泛起水光。镜面里浮现出前方道路的景象：远处的天空被黑雾撕裂，某座未知的高塔正在坍塌。她们已经走到这里，便不可能假装没有看见。Lumina 低下头，眼眶微红：「我真的很喜欢这里。」",
        "Noctis 静静看了她一会儿，声音难得柔和：「我也是。」短暂的沉默之后，她站起身，取下挂在门边的黑红斗篷，披在肩上。「所以更不能留在这里。等一切结束之后，我们可以自己找一个地方。不是幻境给的，不是试炼赐的，而是真正属于我们的。」",
        "Lumina 擦去眼角的泪，握住 Noctis 的手。炉火在她们身后轻轻一跳，整座小屋化作漫天花瓣与金色尘光。院中的樱花树落下最后一片花瓣，落入 Lumina 掌心，变成一枚小小的木铃--那是第五关的回响之物，「归途之铃」。",
    ],
    # Level 6：幽焰圣殿
    [
        "归途之铃响过之后，山谷的光逐渐暗下。当 Lumina 与 Noctis 再次睁开眼时，她们已经站在一座古老殿堂之中。高耸的石墙布满裂痕，狭长的窗投下冰冷的月光，墙壁两侧燃着幽绿色的火焰。",
        "圣殿中央，一柄金色长剑悬浮在光柱之中。剑身修长明亮，纹路如羽翼舒展，剑柄嵌着温暖的金色宝石。它散发出的光芒纯净而强大，照亮了周围的黑暗，也照出了每个人心中最隐秘的愿望。",
        "Lumina 看见自己站在高台上，手握圣剑，所有黑暗都在她面前退散。Noctis 看见自己挥剑斩断所有追杀者的影子，再没有人敢背叛她。圣剑的声音响起：「拿起我，你们可以得到想要的一切。」",
        "可就在两人的手即将触碰剑柄时，圣殿两侧的幽火突然暴涨。墙上的影子化作无数人形，重复着她们最害怕听见的话。「Lumina，你太天真了。」「Noctis，你只适合黑暗。」「你们本来就不该站在一起。」",
        "Lumina 的手停住了。她望着那柄剑，想起雾蚀遗城中的黑豹，想起她们在山谷小屋前许下的约定。「如果力量只是为了证明我不弱，那我还是在害怕。我不想用它消灭所有黑暗--因为黑暗里也有你。」",
        "Noctis 的眼神轻轻一颤。她看向圣剑，沉默许久，终于低声道：「我也不想用它报复所有人。那样的话，我只是被过去牵着走。」幽绿色的火焰开始摇晃。",
        "Lumina 与 Noctis 同时伸出手。Lumina 用双手托住剑光，Noctis 将掌心覆在剑影之上。金色与暗红色的回响从她们身上同时流出，缠绕在剑身两侧。她们没有斩向那道巨大的黑影，而是斩向圣殿中央那道光与暗之间的裂缝。",
        "一声清越的剑鸣响彻殿堂。裂缝破碎，幽绿色火焰纷纷转为柔和的青金色。墙上的恶影散去，露出古老壁画：画中并不是一位孤独的英雄，而是两个并肩而立的少女，一人掌灯，一人持剑，共同走向雾的尽头。",
        "神秘声音轻轻叹息：「你们通过了第六关。记住，真正的力量不是压倒彼此，也不是消灭差异。真正的力量，是在拥有毁灭的能力时，仍然选择守护。」Lumina 看着圣剑，微笑道：「它好像没有那么冷了。」Noctis 将剑收起，嘴角微不可察地扬了一下。「因为它终于知道该为谁而战。」",
    ],
    # Level 7：雾泽终响
    [
        "第七关开启时，没有钟声，也没有门。只有一片沉默的沼泽。天空被厚重的乌云压低，湖面灰暗如铅，雾气贴着水面缓缓流动。岸边生长着扭曲的古树，枝干像伸向天空的枯手。",
        "Lumina 与 Noctis 并肩站在岸边。这一次，她们没有立刻听见神秘声音。沼泽太安静了，安静得像整片世界都屏住了呼吸。",
        "她们沿着泥泞小路向前走。每一步落下，水面都会泛起细小涟漪，而涟漪中映出的并不是她们现在的模样，而是过去每一关的影子：春庭中害怕哭泣的 Lumina，血月下浑身是刺的 Noctis，昼夜桃林中隔着水面的两人。",
        "终于，神秘声音响起：「第七关，雾泽终响。这里是回响之境最深处，也是所有恐惧、孤独与未说出口之言沉积的地方。你们一路寻找出口，却从未真正问过一个问题--Shadow Echo 究竟是什么？」",
        "湖面忽然震动。浓雾向中央汇聚，一道高大的黑影从水中缓缓升起。它披着破碎的长发，手臂细长如枯枝，没有清晰的脸，只有一片幽暗空洞。黑影开口时，声音像从很远的水底传来。",
        "「我就是你们丢下的东西。Lumina 丢下的胆怯。Noctis 丢下的憎恨。你们以为通过试炼，就能变得完整。可被抛弃的影子不会消失，它们只会沉入更深的地方，等待被遗忘的人回头。」",
        "风骤然变冷。沼泽两侧的枯树伸出枝条，雾气凝成无数幽灵般的手。它们拉扯 Lumina 的裙摆，低声哀求她留下；它们缠上 Noctis 的手腕，诱导她再次愤怒。Noctis 举起圣剑想斩开雾影，可剑光刚刚挥出，黑影便散作千缕雾气，又在更远处重新凝聚。",
        "Lumina 望着黑影，忽然明白了什么。「Noctis，不能斩它。我们要听它说完。」黑影似乎愤怒了。湖面掀起巨浪，枯树剧烈摇晃。Lumina 与 Noctis 被逼到湖边狭窄的石路上。",
        "Noctis 将剑横在身前。Lumina 伸出手，握住剑柄另一侧。她们第一次共同举起裁影圣剑。剑光不再只是锋利，而变得温柔。它照亮雾泽，也照亮那些躲藏在雾中的旧日身影。",
        "Lumina 对那个胆怯的自己伸出手：「你可以害怕。但我不会再把你丢下。」Noctis 看着幼年的自己，沉默很久，终于低声道：「你可以愤怒。你本来就有资格愤怒。但从今以后，不必只靠愤怒活着。」",
        "黑影开始颤抖。它的身体中浮现出无数碎片--有桃花，有黑蔷薇，有山谷木铃，有遗城石碑，也有圣剑上流动的光。那些碎片原本彼此冲突，此刻却一点点靠近，像终于找到了自己的位置。",
        "「为什么……」黑影嘶哑地问，「为什么不消灭我？」Lumina 望着它，眼中有泪光，却没有恐惧。「因为你也是我们的一部分。」Noctis 补充道：「但你不能再替我们选择道路。」",
        "她们同时挥剑。这一剑没有斩断黑影，而是斩开了笼罩沼泽的厚雾。刹那间，天光落下。乌云裂开，水面泛起银白色的光。枯树停止扭曲，枝头长出新芽。黑影在剑光里渐渐缩小，最后变成一枚半明半暗的晶石。",
        "神秘声音最后一次响起：「Shadow Echo 并非诅咒，而是你们心中被遗忘的回响。能听见它，承认它，并带着它继续前行的人，才不会再次迷失。」沼泽尽头出现了一片花野，阳光明亮，天空湛蓝。",
        "Lumina 与 Noctis 穿过最后一层雾，走入花野。她们累极了，于是并肩躺在草地上。桃花瓣与玫瑰瓣落在她们身旁，再也没有彼此排斥。Lumina 望着天空，忽然笑了：「我们真的出来了吗？」",
        "Noctis 闭着眼，声音很轻：「嗯。」她慢慢握住 Lumina 的手。「以后继续走。累了就停下，害怕了就一起面对。要是迷路……就听铃声，或者听彼此的声音。」",
        "风吹过花野，归途之铃在远处轻轻响起。这一次，回声不再来自恐惧深处。它来自两个终于学会并肩前行的灵魂。",
    ],
]

LEVEL_BACKGROUND_FILES = [
    ["level1.jpeg"],
    ["level2.png"],
    ["level3_1.png", "level3_2.png"],
    ["level4_1.jpeg", "level4_2.jpeg"],
    ["level5_1.png", "level5_2.png"],
    ["level6_1.png", "level6_2.png"],
    ["level7_1.png", "level7_2.png", "level7_3.png"],
]


# ═══════════════════════════════════════════════════════════
# 工具函数 -- 图像加载、文字渲染、坐标裁剪
# ═══════════════════════════════════════════════════════════

Color = Tuple[int, int, int]


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def rect_from_tuple(data: Tuple[int, int, int, int]) -> pygame.Rect:
    return pygame.Rect(*data)


def draw_text(
    surface: pygame.Surface,
    font: pygame.font.Font,
    text: str,
    pos: Tuple[int, int],
    color: Color = (235, 241, 255),
    center: bool = False,
) -> pygame.Rect:
    """在屏幕上绘制文字。center=True 时 pos 为文本中心点。"""
    img = font.render(text, True, color)
    rect = img.get_rect()
    if center:
        rect.center = pos
    else:
        rect.topleft = pos
    surface.blit(img, rect)
    return rect


def draw_text_alpha(
    surface: pygame.Surface,
    font: pygame.font.Font,
    text: str,
    pos: Tuple[int, int],
    color: Color,
    alpha: int,
    center: bool = False,
) -> pygame.Rect:
    """绘制半透明文字，alpha 为透明度（0-255）。"""
    img = font.render(text, True, color)
    img.set_alpha(max(0, min(255, alpha)))
    rect = img.get_rect()
    if center:
        rect.center = pos
    else:
        rect.topleft = pos
    surface.blit(img, rect)
    return rect


def draw_styled_text(
    surface: pygame.Surface,
    font: pygame.font.Font,
    text: str,
    pos: Tuple[int, int],
    color: Color = (245, 236, 232),
    shadow: Color = (219, 178, 91),
    glow: Optional[Color] = None,
    center: bool = False,
) -> pygame.Rect:
    """艺术风格文字渲染--带淡金色投影和可选光晕。"""
    # 淡金色偏移副本，营造古典金色投影效果
    draw_text_alpha(surface, font, text, (pos[0] + 1, pos[1] + 1), shadow, 72, center=center)
    if glow is not None:
        # 极淡的金色悬浮光晕，保持微妙避免重影
        draw_text_alpha(surface, font, text, (pos[0] - 1, pos[1]), glow, 30, center=center)
        draw_text_alpha(surface, font, text, (pos[0] + 1, pos[1]), glow, 30, center=center)
    return draw_text(surface, font, text, pos, color, center=center)


def make_art_font(size: int, bold: bool = False, italic: bool = False) -> pygame.font.Font:
    """选择一款装饰性衬线字体，优先 Cinzel / Cormorant 等，回退到系统默认字体。

    Windows 上 pygame.font.SysFont 可能因扫描系统字体而崩溃，因此本函数
    使用 match_font 替代，避免触发该 bug。
    """
    candidates = [
        "Cinzel",
        "Cormorant Garamond",
        "Playfair Display",
        "Bodoni 72",
        "Didot",
        "Garamond",
        "Palatino Linotype",
        "Palatino",
        "Georgia",
        "Times New Roman",
        "DejaVu Serif",
        "Liberation Serif",
    ]
    for name in candidates:
        try:
            path = pygame.font.match_font(name, bold=bold, italic=italic)
            if isinstance(path, (str, bytes)):
                return pygame.font.Font(path, size)
        except Exception:
            continue

    # pygame 内置安全回退字体--不如衬线字体美观，但不会触发 SysFont 扫描 bug
    return pygame.font.Font(None, size)


def _font_has_cjk_glyphs(font: pygame.font.Font) -> bool:
    """检测字体是否至少能渲染常用中文；避免回退字体导致方块/乱码。"""
    try:
        metrics = font.metrics("中文剧情测试")
        return bool(metrics) and all(m is not None for m in metrics)
    except Exception:
        return False


def _try_make_font_from_path(path: Path, size: int) -> Optional[pygame.font.Font]:
    try:
        if path.exists():
            font = pygame.font.Font(str(path), size)
            if _font_has_cjk_glyphs(font):
                return font
    except Exception:
        return None
    return None


def make_cjk_font(size: int, bold: bool = False) -> pygame.font.Font:
    """选择支持中文的字体。

    优先级：项目内 assets/fonts 或 fonts 目录 > 系统常见 CJK 字体 > pygame 匹配字体。
    如果全部失败，最后才回退到 pygame 默认字体；这时中文可能显示为方块，控制台会提示解决办法。
    """
    local_font_dirs = [
        ASSET_DIR / "fonts",
        BASE_DIR / "fonts",
        BASE_DIR.parent / "fonts",
    ]

    preferred_names = [
        "NotoSansCJK-Regular.ttc",
        "NotoSansSC-Regular.otf",
        "NotoSansSC-Regular.ttf",
        "SourceHanSansSC-Regular.otf",
        "SourceHanSansCN-Regular.otf",
        "HarmonyOS_Sans_SC_Regular.ttf",
        "msyh.ttc",
        "msyhbd.ttc" if bold else "msyh.ttc",
        "simhei.ttf",
        "simsun.ttc",
        "PingFang.ttc",
        "Songti.ttc",
        "STHeiti Light.ttc",
        "STHeiti Medium.ttc",
    ]

    # 1) 项目内字体：最稳定，推荐把中文字体放到 assets/fonts/。
    for font_dir in local_font_dirs:
        for name in preferred_names:
            font = _try_make_font_from_path(font_dir / name, size)
            if font:
                return font
        try:
            for path in list(font_dir.glob("*.ttf")) + list(font_dir.glob("*.ttc")) + list(font_dir.glob("*.otf")):
                font = _try_make_font_from_path(path, size)
                if font:
                    return font
        except Exception:
            pass

    # 2) 系统字体直接路径。
    system_font_paths = [
        # Windows
        Path(r"C:/Windows/Fonts/msyh.ttc"),
        Path(r"C:/Windows/Fonts/msyhbd.ttc"),
        Path(r"C:/Windows/Fonts/simhei.ttf"),
        Path(r"C:/Windows/Fonts/simsun.ttc"),
        Path(r"C:/Windows/Fonts/deng.ttf"),
        Path(r"C:/Windows/Fonts/Dengb.ttf"),
        # macOS
        Path("/System/Library/Fonts/PingFang.ttc"),
        Path("/System/Library/Fonts/STHeiti Light.ttc"),
        Path("/System/Library/Fonts/STHeiti Medium.ttc"),
        Path("/System/Library/Fonts/Supplemental/Songti.ttc"),
        Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
        # Linux
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"),
        Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"),
        Path("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"),
        Path("/usr/share/fonts/opentype/source-han-sans/SourceHanSansSC-Regular.otf"),
    ]
    for path in system_font_paths:
        font = _try_make_font_from_path(path, size)
        if font:
            return font

    # 3) pygame 系统字体匹配。
    candidates = [
        "Microsoft YaHei", "微软雅黑",
        "SimHei", "黑体",
        "SimSun", "宋体",
        "NSimSun", "FangSong", "KaiTi",
        "DengXian",
        "PingFang SC", "PingFang HK", "Heiti SC", "STHeiti", "Songti SC",
        "Noto Sans CJK SC", "Noto Sans CJK TC", "Noto Sans SC",
        "Source Han Sans SC", "Source Han Sans CN",
        "WenQuanYi Micro Hei", "WenQuanYi Zen Hei",
        "Microsoft JhengHei",
        "Arial Unicode MS",
    ]
    for name in candidates:
        try:
            path = pygame.font.match_font(name, bold=bold)
            if isinstance(path, (str, bytes)) and path:
                font = pygame.font.Font(path, size)
                if _font_has_cjk_glyphs(font):
                    return font
        except Exception:
            continue

    print("[font] 未找到支持中文的字体。请把 Noto Sans CJK / 思源黑体 / 微软雅黑等字体放到 assets/fonts/，否则剧情中文可能显示为方块或乱码。")
    return pygame.font.Font(None, size)

def draw_art_title(
    surface: pygame.Surface,
    font: pygame.font.Font,
    text: str,
    center: Tuple[int, int],
    color: Color = (255, 238, 224),
    gold: Color = (219, 178, 91),
    spacing: int = 3,
) -> pygame.Rect:
    """绘制艺术字标题--逐字符间距渲染，带微动金色波浪和装饰底线。"""
    glyphs = [font.render(ch, True, color) for ch in text]
    widths = [g.get_width() for g in glyphs]
    total_w = sum(widths) + spacing * max(0, len(text) - 1)
    max_h = max((g.get_height() for g in glyphs), default=0)

    x = center[0] - total_w // 2
    y = center[1] - max_h // 2
    tick = pygame.time.get_ticks()

    # 金色投影偏移，营造柔和立体感
    sx = x + 2
    for i, ch in enumerate(text):
        if ch == " ":
            sx += widths[i] + spacing
            continue
        wave = int(math.sin(tick / 620 + i * 0.8) * 1)
        shadow_img = font.render(ch, True, gold)
        shadow_img.set_alpha(78)
        surface.blit(shadow_img, (sx, y + 3 + wave))
        sx += widths[i] + spacing

    # 主字形逐字渲染，每字符带正弦波浮动
    px = x
    for i, img in enumerate(glyphs):
        wave = int(math.sin(tick / 720 + i * 0.7) * 1)
        surface.blit(img, (px, y + wave))
        px += widths[i] + spacing

    # 标题下方金色装饰线和中心圆点
    underline_y = center[1] + max_h // 2 + 6
    pygame.draw.line(surface, gold, (center[0] - total_w // 2 + 16, underline_y), (center[0] + total_w // 2 - 16, underline_y), 1)
    pygame.draw.circle(surface, (242, 210, 132), (center[0], underline_y), 2)
    return pygame.Rect(center[0] - total_w // 2, y, total_w, max_h + 12)


def draw_panel(surface: pygame.Surface, rect: pygame.Rect, alpha: int = 185) -> None:
    """绘制半透明深色面板，带圆角边框。HUD 和弹窗背景的通用组件。"""
    panel = pygame.Surface(rect.size, pygame.SRCALPHA)
    panel.fill((9, 16, 28, alpha))
    surface.blit(panel, rect)
    pygame.draw.rect(surface, (92, 115, 153), rect, 2, border_radius=12)


def draw_glow(surface: pygame.Surface, rect: pygame.Rect, color: Color, alpha: int = 45, spread: int = 12) -> None:
    """绘制柔光光晕，用于门、按钮、压力板等可交互物体的视觉提示。"""
    glow_rect = rect.inflate(spread * 2, spread * 2)
    glow = pygame.Surface(glow_rect.size, pygame.SRCALPHA)
    pygame.draw.rect(glow, (*color, alpha), glow.get_rect(), border_radius=14)
    surface.blit(glow, glow_rect.topleft)


def draw_platform_tile(surface: pygame.Surface, rect: pygame.Rect) -> None:
    """绘制默认主题的石砖平台--砖块纹理 + 顶部高光线 + 垂直接缝。"""
    pygame.draw.rect(surface, (26, 35, 52), rect.move(3, 5), border_radius=6)
    pygame.draw.rect(surface, (68, 78, 96), rect, border_radius=6)
    pygame.draw.rect(surface, (128, 150, 178), (rect.x, rect.y, rect.w, 6), border_radius=4)

    for x in range(rect.x + 16, rect.right, 32):
        pygame.draw.line(surface, (45, 55, 72), (x, rect.y + 8), (x, rect.bottom - 4), 1)
    for y in range(rect.y + 20, rect.bottom, 18):
        pygame.draw.line(surface, (45, 55, 72), (rect.x + 4, y), (rect.right - 4, y), 1)

    pygame.draw.rect(surface, (30, 38, 54), rect, 2, border_radius=6)


def draw_night_background(surface: pygame.Surface, camera: "Camera", level_width: int, background: Color) -> None:
    """绘制多层视差夜空背景--星星粒子、月亮、远景建筑、雾气、网格线。"""
    surface.fill(background)

    # 星空粒子背景--34颗闪烁星星
    tick = pygame.time.get_ticks() // 250
    for i in range(34):
        x = (i * 137 + tick * 2 - camera.x // 4) % WIDTH
        y = 38 + (i * 53) % 235
        size = 1 + (i % 2)
        shade = 90 + (i * 17) % 80
        pygame.draw.rect(surface, (shade, shade + 15, min(255, shade + 45)), (x, y, size, size))

    # 月亮--随摄像机视差滚动
    mx = 900 - camera.x // 6
    pygame.draw.circle(surface, (45, 58, 88), (mx, 90), 48)
    pygame.draw.circle(surface, background, (mx - 20, 80), 48)

    # 远景建筑--随摄像机视差滚动
    for i in range(0, level_width + 240, 120):
        x = i - camera.x // 3
        h = 80 + (i % 180)
        r = pygame.Rect(x, HEIGHT - 56 - h, 80, h)
        pygame.draw.rect(surface, (18, 26, 44), r)
        for wx in range(r.x + 12, r.right - 8, 22):
            wy = r.y + 18 + (wx % 21)
            pygame.draw.rect(surface, (29, 40, 63), (wx, wy, 6, 10), border_radius=2)

    # 薄雾叠加层
    fog = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    fog.fill((80, 120, 180, 18))
    surface.blit(fog, (0, 0))

    # 网格线--营造暗夜/赛博氛围
    for x in range(0, level_width, 80):
        sx = x - camera.x // 2
        pygame.draw.line(surface, (19, 27, 43), (sx, 0), (sx, HEIGHT), 1)


def draw_themed_platform_tile(surface: pygame.Surface, rect: pygame.Rect, theme: str) -> None:
    if theme == "spring_castle":
        pygame.draw.rect(surface, (144, 120, 95), rect.move(3, 5), border_radius=8)
        stone = pygame.Rect(rect.x, rect.y + 4, rect.w, rect.h - 2)
        pygame.draw.rect(surface, (240, 230, 212), stone, border_radius=8)
        lawn = pygame.Rect(rect.x, rect.y, rect.w, max(8, rect.h // 3))
        pygame.draw.rect(surface, (118, 172, 88), lawn, border_radius=8)
        pygame.draw.line(surface, (204, 194, 176), (rect.x + 8, rect.y + 11), (rect.right - 8, rect.y + 11), 1)
        for x in range(rect.x + 18, rect.right - 8, 32):
            pygame.draw.line(surface, (212, 200, 180), (x, rect.y + 8), (x, rect.bottom - 5), 1)
        for x in range(rect.x + 12, rect.right - 10, 26):
            pygame.draw.circle(surface, (255, 190, 212), (x, rect.y + 4 + (x // 13) % 3), 2)
            pygame.draw.circle(surface, (255, 232, 240), (x + 4, rect.y + 6), 1)
        pygame.draw.rect(surface, (181, 166, 145), rect, 2, border_radius=8)
        return

    if theme == "blood_moon_ruins":
        pygame.draw.rect(surface, (22, 10, 14), rect.move(3, 5), border_radius=6)
        pygame.draw.rect(surface, (71, 58, 64), rect, border_radius=6)
        pygame.draw.rect(surface, (133, 40, 46), (rect.x, rect.y, rect.w, 4), border_radius=4)
        for x in range(rect.x + 14, rect.right, 28):
            pygame.draw.line(surface, (52, 38, 43), (x, rect.y + 4), (x, rect.bottom - 4), 1)
        for y in range(rect.y + 14, rect.bottom, 15):
            pygame.draw.line(surface, (47, 35, 40), (rect.x + 4, y), (rect.right - 4, y), 1)
        for x in range(rect.x + 9, rect.right - 6, 30):
            pygame.draw.line(surface, (164, 34, 43), (x, rect.y + 2), (x + 14, rect.y - 8), 1)
            pygame.draw.circle(surface, (146, 23, 35), (x + 14, rect.y - 8), 2)
        pygame.draw.rect(surface, (34, 20, 25), rect, 2, border_radius=6)
        return

    draw_platform_tile(surface, rect)


def draw_themed_decoration(surface: pygame.Surface, rect: pygame.Rect, theme: str) -> None:
    if theme == "spring_castle":
        pygame.draw.rect(surface, (58, 92, 55), rect.move(2, 4), border_radius=10)
        pygame.draw.rect(surface, (94, 136, 75), rect, border_radius=10)
        crown = pygame.Rect(rect.x + 4, rect.y - 4, rect.w - 8, max(6, rect.h // 3))
        pygame.draw.rect(surface, (126, 173, 89), crown, border_radius=10)
        for i, x in enumerate(range(rect.x + 8, rect.right - 6, 12)):
            cy = rect.y + 6 + (i % 2) * 3
            pygame.draw.circle(surface, (255, 190, 212), (x, cy), 3)
            pygame.draw.circle(surface, (255, 234, 241), (x + 2, cy - 1), 1)
        pygame.draw.rect(surface, (74, 111, 62), rect, 2, border_radius=10)
        return

    if theme == "blood_moon_ruins":
        pygame.draw.rect(surface, (23, 17, 21), rect.move(2, 4), border_radius=7)
        pygame.draw.rect(surface, (59, 54, 59), rect, border_radius=7)
        for x in range(rect.x + 8, rect.right - 6, 12):
            pygame.draw.line(surface, (34, 20, 24), (x, rect.y + 4), (x + 4, rect.bottom - 6), 1)
        for x in range(rect.x + 6, rect.right, 16):
            pygame.draw.line(surface, (145, 28, 39), (x, rect.y + 2), (x - 10, rect.y - 10), 1)
        pygame.draw.rect(surface, (37, 26, 31), rect, 2, border_radius=7)
        return

    pygame.draw.rect(surface, (20, 32, 51), rect.move(3, 4), border_radius=7)
    pygame.draw.rect(surface, (31, 48, 72), rect, border_radius=7)
    pygame.draw.rect(surface, (58, 78, 106), rect, 1, border_radius=7)


def draw_themed_exit(surface: pygame.Surface, rect: pygame.Rect, font: pygame.font.Font, theme: str) -> None:
    tick = pygame.time.get_ticks()
    if theme == "spring_castle":
        draw_glow(surface, rect, (255, 221, 173), 62, 22)
        arch = rect.inflate(10, 10)
        pygame.draw.ellipse(surface, (255, 244, 233), arch, 3)
        pygame.draw.ellipse(surface, (246, 204, 124), arch.inflate(-8, -8), 2)
        pygame.draw.circle(surface, (255, 214, 232), rect.center, 10 + (tick // 100) % 8, 2)
        for i in range(6):
            px = rect.x + 4 + (i * 7) % max(1, rect.w - 8)
            py = rect.y + (tick // 16 + i * 11) % max(1, rect.h)
            pygame.draw.ellipse(surface, (255, 205, 224), (px, py, 5, 3))
        draw_text(surface, font, "EXIT", (rect.x - 1, rect.y - 24), (255, 242, 221))
        return

    if theme == "blood_moon_ruins":
        draw_glow(surface, rect, (236, 72, 79), 60, 20)
        pygame.draw.rect(surface, (214, 48, 60), rect, 3, border_radius=14)
        pygame.draw.circle(surface, (244, 83, 89), rect.center, 11 + (tick // 100) % 9, 2)
        pygame.draw.circle(surface, (255, 220, 220), rect.center, 4)
        for i in range(5):
            pygame.draw.line(surface, (174, 34, 41), (rect.x + 4 + i * 8, rect.bottom - 6), (rect.x - 6 + i * 8, rect.bottom + 10), 1)
        draw_text(surface, font, "EXIT", (rect.x - 1, rect.y - 24), (255, 204, 204))
        return

    draw_glow(surface, rect, (91, 246, 187), 55, 18)
    pygame.draw.rect(surface, (91, 246, 187), rect, 3, border_radius=14)
    pulse = 12 + (pygame.time.get_ticks() // 120) % 8
    pygame.draw.circle(surface, (91, 246, 187), rect.center, pulse, 2)
    pygame.draw.circle(surface, (185, 255, 232), rect.center, 4)
    draw_text(surface, font, "EXIT", (rect.x - 1, rect.y - 24), (131, 255, 217))



# ═══════════════════════════════════════════════════════════
# 动态角色模型 -- 3帧精灵动画系统
# ═══════════════════════════════════════════════════════════

ANIMATION_STATES = ("idle", "run", "jump", "attack")     # 四种动画状态
ANIMATION_FRAME_COUNT = 3                                 # 每种状态3帧
EFFECT_FRAME_COUNT = 3                                    # 特效也是3帧
MODEL_DRAW_SIZE = (120, 150)                              # 角色精灵绘制尺寸


class AnimatedModel:
    """2D 角色动画模型。

    目录结构：assets/lumina/idle_0.png, idle_1.png, idle_2.png 等。
    每种动作取3帧。素材缺失时自动用最后一张填充，
    完全缺失则回退到程序化生成的占位帧。
    """
    def __init__(self, folder: str, size: Tuple[int, int] = MODEL_DRAW_SIZE) -> None:
        self.folder = folder
        self.size = size
        self.animations: Dict[str, List[pygame.Surface]] = {}
        for state in ANIMATION_STATES:
            frames = self.load_frames(state)
            if frames:
                self.animations[state] = normalize_animation_frames(frames, ANIMATION_FRAME_COUNT)
            else:
                self.animations[state] = build_procedural_character_frames(folder, state, size)

    def load_frames(self, state: str) -> List[pygame.Surface]:
        """从 assets/<folder>/ 加载指定状态的3帧PNG，缺失帧自动跳过。"""
        frames: List[pygame.Surface] = []
        folder_path = ASSET_DIR / self.folder
        for i in range(ANIMATION_FRAME_COUNT):
            paths = [
                folder_path / f"{state}_{i}.png",
                folder_path / f"{state}{i}.png",
            ]
            path = next((p for p in paths if p.exists()), None)
            if path is None:
                continue
            try:
                img = _pygame_load_image_path(path).convert_alpha()
                img = pygame.transform.smoothscale(img, self.size)
                frames.append(img)
            except Exception:
                pass
        return frames

    def get_frame(self, state: str, facing: int, tick: int) -> Optional[pygame.Surface]:
        """根据动画状态、朝向和时间 tick 返回当前帧。各状态使用不同帧间隔。"""
        frames = self.animations.get(state) or self.animations.get("idle")
        if not frames:
            return None
        speed = ANIM_SPEED_RUN if state == "run" else ANIM_SPEED_ATTACK if state == "attack" else ANIM_SPEED_JUMP if state == "jump" else ANIM_SPEED_IDLE
        img = frames[(tick // speed) % len(frames)]
        return pygame.transform.flip(img, True, False) if facing < 0 else img

def get_animation_state(attacking: bool, grounded: bool, vx: float) -> str:
    """根据角色状态判断当前动画：攻击 > 跳跃 > 跑步 > 待机。"""
    if attacking:
        return "attack"
    if not grounded:
        return "jump"
    if abs(vx) > 0.1:
        return "run"
    return "idle"


def draw_dynamic_fallback_character(
    surf: pygame.Surface,
    rect: pygame.Rect,
    facing: int,
    state: str,
    tick: int,
    theme: str,
    alpha: int = 255,
) -> None:
    """程序化绘制角色--PNG精灵缺失时的 fallback 渲染。根据主题色区分 Lumina/Noctis。"""
    canvas = pygame.Surface((120, 150), pygame.SRCALPHA)
    local = pygame.Rect(43, 30, 34, 54)
    direction = 1 if facing >= 0 else -1

    if state == "idle":
        bob = int(math.sin(tick / 260) * 2)
    elif state == "run":
        bob = int(math.sin(tick / 70) * 3)
    elif state == "jump":
        bob = -4
    else:
        bob = 1
    local.y += bob

    if theme == "noctis":
        dress = (34, 35, 43, alpha)
        trim = (150, 25, 40, alpha)
        hair = (232, 232, 242, alpha)
        eye = (210, 55, 68, alpha)
        glow = (180, 20, 44, max(45, alpha // 3))
    else:
        dress = (248, 238, 218, alpha)
        trim = (36, 31, 34, alpha)
        hair = (246, 214, 116, alpha)
        eye = (130, 85, 42, alpha)
        glow = (255, 204, 160, max(45, alpha // 3))

    pygame.draw.ellipse(canvas, glow, pygame.Rect(30, 86 + bob, 60, 28))

    skirt = [(local.centerx, local.y + 22), (local.x - 15, local.bottom + 14), (local.right + 15, local.bottom + 14)]
    pygame.draw.polygon(canvas, trim, skirt)
    inner = [(local.centerx, local.y + 22), (local.x - 8, local.bottom + 9), (local.right + 8, local.bottom + 9)]
    pygame.draw.polygon(canvas, dress, inner)

    pygame.draw.rect(canvas, dress, (local.x + 4, local.y + 10, local.w - 8, 28), border_radius=6)
    pygame.draw.rect(canvas, trim, (local.x + 4, local.y + 10, local.w - 8, 28), 2, border_radius=6)

    head = pygame.Rect(local.x + 2, local.y - 13, local.w - 4, 26)
    pygame.draw.ellipse(canvas, (245, 220, 200, alpha), head)
    pygame.draw.ellipse(canvas, hair, head.inflate(7, 5))
    pygame.draw.ellipse(canvas, hair, pygame.Rect(head.x + (5 if direction > 0 else -2), head.y + 2, head.w, 13))

    tail_offset = -22 if direction > 0 else 22
    pygame.draw.ellipse(canvas, hair, pygame.Rect(head.centerx - 5 + tail_offset, head.y + 6, 30, 54))

    bow_y = head.y - 6
    pygame.draw.polygon(canvas, trim, [(head.centerx, bow_y + 8), (head.centerx - 18, bow_y), (head.centerx - 7, bow_y + 14)])
    pygame.draw.polygon(canvas, trim, [(head.centerx, bow_y + 8), (head.centerx + 18, bow_y), (head.centerx + 7, bow_y + 14)])

    eye_x = head.centerx + (6 if direction > 0 else -6)
    pygame.draw.circle(canvas, eye, (eye_x, head.y + 14), 3)

    leg_phase = math.sin(tick / 75) if state == "run" else 0
    pygame.draw.rect(canvas, (24, 24, 28, alpha), (local.centerx - 7 + int(leg_phase * 2), local.bottom + 7, 5, 22), border_radius=2)
    pygame.draw.rect(canvas, (24, 24, 28, alpha), (local.centerx + 4 - int(leg_phase * 2), local.bottom + 7, 5, 22), border_radius=2)

    hand_x = local.centerx + direction * 18
    hand_y = local.y + 25
    if state == "attack":
        end_x = hand_x + direction * 42
        end_y = hand_y - 18
        pygame.draw.line(canvas, (255, 245, 220, alpha), (hand_x, hand_y), (end_x, end_y), 4)
        pygame.draw.line(canvas, trim, (hand_x, hand_y + 4), (end_x, end_y + 4), 2)
    else:
        end_x = hand_x + direction * 24
        end_y = hand_y - 4
        pygame.draw.line(canvas, (255, 245, 220, alpha), (hand_x, hand_y), (end_x, end_y), 3)

    if theme == "noctis":
        for i in range(4):
            x1 = 38 + i * 12
            y1 = 88 + int(math.sin((tick + i * 50) / 200) * 4)
            pygame.draw.line(canvas, (115, 20, 34, max(75, alpha - 40)), (x1, y1), (x1 + 18, y1 - 10), 2)
            pygame.draw.circle(canvas, (170, 24, 40, max(85, alpha - 30)), (x1 + 18, y1 - 10), 3)
    else:
        for i in range(5):
            px = 52 + i * 9 + int(math.sin((tick + i * 80) / 210) * 3)
            py = 14 + (i * 17 + tick // 18) % 75
            pygame.draw.ellipse(canvas, (255, 166, 205, max(70, alpha - 50)), (px, py, 5, 3))

    if facing < 0:
        canvas = pygame.transform.flip(canvas, True, False)
    if alpha < 255:
        canvas.set_alpha(alpha)

    draw_rect = canvas.get_rect(midbottom=(rect.centerx, rect.bottom + 14))
    surf.blit(canvas, draw_rect)



def normalize_animation_frames(frames: List[pygame.Surface], count: int = ANIMATION_FRAME_COUNT) -> List[pygame.Surface]:
    """将帧列表填充或裁剪为固定数量（默认3帧），不足时复制最后一帧。"""
    if not frames:
        return []
    fixed = [frame.copy() for frame in frames[:count]]
    while len(fixed) < count:
        fixed.append(fixed[-1].copy())
    return fixed


def build_procedural_character_frames(theme: str, state: str, size: Tuple[int, int]) -> List[pygame.Surface]:
    """为缺失 PNG 的角色生成程序化占位帧，每帧使用不同 tick 产生动画变化。"""
    ticks = {
        "idle": (0, 180, 360),
        "run": (0, 90, 180),
        "jump": (0, 160, 320),
        "attack": (0, 65, 130),
    }.get(state, (0, 120, 240))
    frames: List[pygame.Surface] = []
    for tick in ticks[:ANIMATION_FRAME_COUNT]:
        full = pygame.Surface(MODEL_DRAW_SIZE, pygame.SRCALPHA)
        # 让程序化角色的内部画布正确定位到 MODEL_DRAW_SIZE 内
        dummy_rect = pygame.Rect(43, 82, PLAYER_SIZE[0], PLAYER_SIZE[1])
        draw_dynamic_fallback_character(full, dummy_rect, 1, state, tick, theme, 255)
        if full.get_size() != size:
            full = pygame.transform.smoothscale(full, size)
        frames.append(full)
    return frames


def make_slash_effect_frame(color: Color, frame_index: int, size: Tuple[int, int] = (92, 66)) -> pygame.Surface:
    """程序化生成3帧斩击特效纹理--弧形 + 斜线 + 光点。"""
    surf = pygame.Surface(size, pygame.SRCALPHA)
    w, h = size
    alpha = SLASH_ALPHA[frame_index % EFFECT_FRAME_COUNT]
    thickness = SLASH_THICKNESS[frame_index % EFFECT_FRAME_COUNT]
    offset = SLASH_OFFSET[frame_index % EFFECT_FRAME_COUNT]
    arc_rect = pygame.Rect(8 + offset // 3, 5, w - 16, h - 12)
    pygame.draw.arc(surf, (*color, alpha), arc_rect, math.radians(205), math.radians(338), thickness)
    pygame.draw.line(surf, (*color, min(230, alpha + 55)), (18 + offset, h - 15), (w - 18 + offset // 2, 13), thickness)
    pygame.draw.circle(surf, (255, 255, 255, min(210, alpha + 70)), (w - 24 + offset // 2, 18), max(2, thickness - 1))
    pygame.draw.circle(surf, (*color, max(45, alpha // 2)), (22 + offset // 2, h - 20), 7 + frame_index * 2, 1)
    return surf


def make_interact_effect_frame(color: Color, frame_index: int, size: Tuple[int, int] = (58, 58)) -> pygame.Surface:
    """程序化生成3帧交互火花纹理--圆形 + 十字射线。"""
    surf = pygame.Surface(size, pygame.SRCALPHA)
    cx, cy = size[0] // 2, size[1] // 2
    radius = 11 + frame_index * 7
    alpha = max(55, 160 - frame_index * 35)
    pygame.draw.circle(surf, (*color, alpha), (cx, cy), radius, 2)
    for i in range(4):
        angle = math.pi / 2 * i + frame_index * 0.4
        x1 = cx + int(math.cos(angle) * (radius - 4))
        y1 = cy + int(math.sin(angle) * (radius - 4))
        x2 = cx + int(math.cos(angle) * (radius + 7))
        y2 = cy + int(math.sin(angle) * (radius + 7))
        pygame.draw.line(surf, (255, 245, 185, alpha), (x1, y1), (x2, y2), 2)
    return surf


class EffectTextureAtlas:
    """3帧特效纹理图集--Lumina/Noctis 斩击 + 影子斩击 + 交互火花。支持 PNG 外部覆盖，缺失时程序化生成。"""
    def __init__(self) -> None:
        self.effects: Dict[str, List[pygame.Surface]] = {}
        # Lumina 攻击特效--大尺寸樱花金色斩击 (220×220)
        self.effects["slash_lumina"] = self.load_or_generate(
            "slash_lumina", (220, 220), lambda i: make_slash_effect_frame((255, 226, 145), i, (170, 130))
        )
        # Noctis 攻击特效--大尺寸深红斩击 (220×220)
        self.effects["slash_noctis"] = self.load_or_generate(
            "slash_noctis", (220, 220), lambda i: make_slash_effect_frame((255, 88, 117), i, (170, 130))
        )
        self.effects["slash_ghost"] = self.load_or_generate(
            "slash_ghost", (92, 66), lambda i: make_slash_effect_frame((190, 165, 255), i)
        )
        self.effects["interact"] = self.load_or_generate(
            "interact", (58, 58), lambda i: make_interact_effect_frame((255, 229, 126), i)
        )

    def load_or_generate(self, name: str, size: Tuple[int, int], fallback_builder) -> List[pygame.Surface]:
        folder = ASSET_DIR / "effects"
        loaded: List[pygame.Surface] = []
        loaded_paths: List[str] = []
        fail_reason = ""
        for i in range(EFFECT_FRAME_COUNT):
            paths = [
                folder / f"{name}_{i}.png",
                folder / f"{name}{i}.png",
                BASE_DIR / "effects" / f"{name}_{i}.png",
                BASE_DIR / "effects" / f"{name}{i}.png",
                ASSET_DIR / f"{name}_{i}.png",
                ASSET_DIR / f"{name}{i}.png",
                BASE_DIR / f"{name}_{i}.png",
                BASE_DIR / f"{name}{i}.png",
            ]
            path = next((p for p in paths if p.exists()), None)
            if path is None:
                fail_reason = "file not found"
                loaded = []
                break
            try:
                img = _pygame_load_image_path(path).convert_alpha()
                img = pygame.transform.smoothscale(img, size)
                loaded.append(img)
                loaded_paths.append(str(path))
            except Exception as e:
                fail_reason = f"load failed: {e}"
                loaded = []
                break

        if loaded:
            if name in ("slash_lumina", "slash_noctis"):
                print(f"[EffectTextureAtlas] Loaded custom effect '{name}' from:")
                for p in loaded_paths:
                    print("  -", p)
            return normalize_animation_frames(loaded, EFFECT_FRAME_COUNT)

        if name in ("slash_lumina", "slash_noctis"):
            print(f"[EffectTextureAtlas] Custom effect '{name}' NOT loaded, using fallback. Reason: {fail_reason or 'unknown'}")
            print("[EffectTextureAtlas] Please place these files in ONE of the following locations:")
            for i in range(EFFECT_FRAME_COUNT):
                print("  -", str(folder / f"{name}_{i}.png"))
                print("  -", str(ASSET_DIR / f"{name}_{i}.png"))
                print("  -", str(BASE_DIR / f"{name}_{i}.png"))
        return [fallback_builder(i) for i in range(EFFECT_FRAME_COUNT)]

    def get_frame(self, name: str, tick: int, frame_ms: int = 70) -> Optional[pygame.Surface]:
        frames = self.effects.get(name)
        if not frames:
            return None
        return frames[(tick // frame_ms) % len(frames)]


def draw_effect_texture(
    surf: pygame.Surface,
    image: Optional[pygame.Surface],
    center: Tuple[int, int],
    facing: int = 1,
    alpha: int = 255,
) -> None:
    if image is None:
        return
    img = pygame.transform.flip(image, True, False) if facing < 0 else image.copy()
    if alpha < 255:
        img.set_alpha(alpha)
    rect = img.get_rect(center=center)
    surf.blit(img, rect)


def draw_theme_magic_circle(
    surf: pygame.Surface,
    center: Tuple[int, int],
    progress: float,
    theme: str,
    alpha: int = 180,
    ghost: bool = False,
) -> None:
    """Rotating themed magic circle used by Lumina and Noctis attacks."""
    width = 120
    height = 44
    scale = 0.86 + 0.22 * math.sin(progress * math.pi)
    w = max(70, int(width * scale))
    h = max(22, int(height * scale))
    ring_alpha = max(28, int(alpha * (0.60 if ghost else 0.78)))

    if theme == "noctis":
        c1 = (226, 54, 78, ring_alpha)
        c2 = (255, 168, 184, max(24, int(ring_alpha * 0.62)))
        c3 = (255, 94, 122, max(20, ring_alpha - 10))
        c4 = (255, 200, 210, max(24, int(ring_alpha * 0.72)))
    else:
        c1 = (248, 224, 166, ring_alpha)
        c2 = (255, 242, 214, max(24, int(ring_alpha * 0.65)))
        c3 = (255, 236, 186, max(20, ring_alpha - 12))
        c4 = (255, 232, 188, max(24, int(ring_alpha * 0.72)))

    tick = pygame.time.get_ticks()
    rotation = tick * (0.11 if ghost else 0.18)

    ring = pygame.Surface((w + 24, h + 24), pygame.SRCALPHA)
    rr = pygame.Rect(12, 12, w, h)
    cx, cy = ring.get_width() // 2, ring.get_height() // 2

    pygame.draw.ellipse(ring, c1, rr, 2)
    pygame.draw.ellipse(ring, c2, rr.inflate(-18, -8), 1)

    for phase in (0.0, math.pi):
        a0 = math.radians(rotation) + phase
        a1 = a0 + 0.92
        pygame.draw.arc(ring, c3, rr.inflate(-6, -4), a0, a1, 2)

    point_count = 6
    for i in range(point_count):
        ang = math.radians(rotation + i * (360 / point_count))
        px = int(cx + math.cos(ang) * (w * 0.28))
        py = int(cy + math.sin(ang) * (h * 0.42))
        pygame.draw.circle(ring, c4, (px, py), 2)

    for i in range(4):
        ang = math.radians(-rotation * 1.25 + i * 90 + 18)
        px = int(cx + math.cos(ang) * (w * 0.17))
        py = int(cy + math.sin(ang) * (h * 0.26))
        pygame.draw.circle(ring, c2, (px, py), 1)

    ring_rect = ring.get_rect(center=center)
    surf.blit(ring, ring_rect)

    spark = pygame.Surface((24, 30), pygame.SRCALPHA)
    spark_alpha = max(25, int(alpha * (0.45 if ghost else 0.58) * (0.70 + 0.30 * math.sin(progress * math.pi))))
    spark_main = (c2[0], c2[1], c2[2], spark_alpha)
    spark_cross = (c1[0], c1[1], c1[2], max(18, spark_alpha - 18))
    pygame.draw.line(spark, spark_main, (12, 2), (12, 28), 2)
    pygame.draw.line(spark, spark_cross, (4, 15), (20, 15), 1)
    surf.blit(spark, spark.get_rect(center=(center[0], center[1] - 2)))


def draw_attack_effect(
    surf: pygame.Surface,
    attack_rect: pygame.Rect,
    facing: int,
    theme: str,
    tick: int,
    effects: Optional[EffectTextureAtlas],
    alpha: int = 230,
    ghost: bool = False,
    frame_override: Optional[int] = None,
    progress: float = 0.0,
) -> None:
    """Draw attack as a transparent effect texture instead of a filled rectangle."""
    # Lumina 和 Noctis 各自使用专属三帧特效，影子回放同理
    if theme in ("lumina", "noctis"):
        name = f"slash_{theme}"
    else:
        name = "slash_ghost" if ghost else f"slash_{theme}"

    frame_index = frame_override if frame_override is not None else (tick // 55) % 3
    img = effects.get_frame(name, tick, 55) if effects else make_slash_effect_frame((255, 245, 220), frame_index)

    center = attack_rect.center

    if theme in ("lumina", "noctis"):
        center = (attack_rect.centerx, attack_rect.centery - 42)

        draw_theme_magic_circle(
            surf,
            (attack_rect.centerx, attack_rect.bottom + 10),
            progress,
            theme,
            alpha=max(45, int(alpha * (0.72 if ghost else 0.88))),
            ghost=ghost,
        )

        scale = 0.88 + 0.18 * math.sin(progress * math.pi)
        if ghost:
            scale *= 0.94
        if img is not None:
            img = img.copy()
            w = max(1, int(img.get_width() * scale))
            h = max(1, int(img.get_height() * scale))
            img = pygame.transform.smoothscale(img, (w, h))
        alpha = max(70, int(alpha * (0.86 + 0.14 * math.sin(progress * math.pi))))

        if img is not None:
            echo = img.copy()
            echo.set_alpha(max(18, int(alpha * 0.28)))
            echo_center = (center[0], center[1] + 8)
            draw_effect_texture(surf, echo, echo_center, facing, echo.get_alpha())

    draw_effect_texture(surf, img, center, facing, alpha)


def draw_interact_effect(
    surf: pygame.Surface,
    rect: pygame.Rect,
    tick: int,
    effects: Optional[EffectTextureAtlas],
) -> None:
    img = effects.get_frame("interact", tick, 90) if effects else make_interact_effect_frame((255, 229, 126), (tick // 90) % 3)
    draw_effect_texture(surf, img, (rect.centerx, rect.y - 10), 1, 210)


# --------------- Replay State ---------------

@dataclass
class FrameState:
    """单帧录制数据--每帧精确记录玩家位置、朝向、攻击、交互等全部状态。"""
    x: float
    y: float
    facing: int
    attacking: bool
    interacting: bool
    grounded: bool
    air_jump_used: bool = False
    role: str = ROLE_WARRIOR


@dataclass
class ActorView:
    """统一角色接口--Player 和 Ghost 都通过 ActorView 与触发器/怪物交互。"""
    rect: pygame.Rect
    facing: int
    attacking: bool
    interacting: bool
    is_player: bool        # True=玩家, False=影子
    tint: Color            # 影子着色（紫/粉/绿区分编号）
    role: str = ROLE_WARRIOR

    @property
    def attack_rect(self) -> pygame.Rect:
        """攻击判定框--根据朝向偏移 52×40 矩形。"""
        if self.facing >= 0:
            return pygame.Rect(self.rect.right - 2, self.rect.centery - 20, 52, 40)
        return pygame.Rect(self.rect.left - 50, self.rect.centery - 20, 52, 40)


# --------------- World Objects ---------------

class Camera:
    """摄像机--跟随玩家，支持屏幕震动效果。"""
    def __init__(self) -> None:
        self.x = 0
        self.y = 0
        self.shake = 0

    def update(self, target: pygame.Rect, level_width: int, shake_enabled: bool = True) -> None:
        desired_x = target.centerx - WIDTH // 2
        self.x = int(clamp(desired_x, 0, max(0, level_width - WIDTH)))
        self.y = 0
        if self.shake > 0:
            self.shake -= 1
        if self.shake > 0 and shake_enabled:
            self.x += int(math.sin(self.shake * 2.1) * 5)

    def apply(self, rect: pygame.Rect) -> pygame.Rect:
        return rect.move(-self.x, -self.y)


class PressurePlate:
    """压力板--玩家、影子或箱子站在上面时激活，可作为门的触发条件。"""

    def __init__(self, trigger_id: str, rect: Tuple[int, int, int, int]) -> None:
        self.id = trigger_id
        self.rect = rect_from_tuple(rect)
        self.active = False

    def update(self, actors: List[ActorView], boxes: Optional[List] = None) -> None:
        # 检测角色或箱子是否站在压力板上
        probe = self.rect.inflate(0, 22)
        self.active = any(a.rect.colliderect(probe) and a.rect.bottom <= self.rect.top + 24 for a in actors)
        # 箱子也可以压住压力板
        if not self.active and boxes:
            self.active = any(b.rect.colliderect(probe) for b in boxes)

    def draw(self, surf: pygame.Surface, camera: Camera, theme: str = "blood_moon_ruins") -> None:
        r = camera.apply(self.rect)

        if theme == "spring_castle":
            if self.active:
                draw_glow(surf, r, (255, 195, 218), 48, 12)
            top = r.move(0, 3) if self.active else r
            pygame.draw.rect(surf, (126, 100, 80), pygame.Rect(top.x - 2, top.y + 4, top.w + 4, top.h + 4), border_radius=6)
            pygame.draw.rect(surf, (244, 232, 216), top, border_radius=6)
            pygame.draw.rect(surf, (255, 198, 220) if self.active else (182, 206, 165), pygame.Rect(top.x + 3, top.y + 2, top.w - 6, top.h - 4), border_radius=5)
            for x in range(top.x + 8, top.right - 4, 11):
                pygame.draw.circle(surf, (255, 233, 242), (x, top.y + 4), 1)
            pygame.draw.rect(surf, (175, 160, 140), top, 2, border_radius=6)
            return

        if theme == "blood_moon_ruins":
            if self.active:
                draw_glow(surf, r, (236, 72, 79), 48, 12)
            top = r.move(0, 2) if self.active else r
            pygame.draw.rect(surf, (20, 12, 16), pygame.Rect(top.x - 2, top.y + 4, top.w + 4, top.h + 4), border_radius=4)
            pygame.draw.rect(surf, (82, 70, 76), top, border_radius=4)
            pygame.draw.rect(surf, (199, 58, 66) if self.active else (107, 52, 58), pygame.Rect(top.x + 3, top.y + 2, top.w - 6, top.h - 4), border_radius=4)
            pygame.draw.line(surf, (255, 206, 206) if self.active else (136, 107, 112), top.topleft, top.topright, 2)
            return

        if self.active:
            draw_glow(surf, r, (99, 232, 153), 42, 10)
            r = r.move(0, 3)
            color = (99, 232, 153)
            edge = (184, 255, 210)
        else:
            color = (82, 103, 120)
            edge = (31, 42, 58)

        pygame.draw.rect(surf, (17, 24, 36), pygame.Rect(r.x - 2, r.y + 4, r.w + 4, r.h + 3), border_radius=4)
        pygame.draw.rect(surf, color, r, border_radius=4)
        pygame.draw.rect(surf, edge, r, 2, border_radius=4)
        pygame.draw.line(surf, (226, 255, 235) if self.active else (117, 139, 154), r.topleft, r.topright, 2)
class ButtonSwitch:
    """按钮开关--按E交互或攻击命中可触发，保持 hold_frames 帧后自动关闭。"""

    def __init__(self, trigger_id: str, rect: Tuple[int, int, int, int], hold_frames: int = 150) -> None:
        self.id = trigger_id
        self.rect = rect_from_tuple(rect)
        self.hold_frames = hold_frames
        self.timer = 0
        self.active = False
        self.just_pressed = False

    def reset(self) -> None:
        self.timer = 0
        self.active = False
        self.just_pressed = False

    def update(self, actors: List[ActorView]) -> None:
        """检测角色交互(E)或攻击是否命中按钮。命中时重置计时器。"""
        self.just_pressed = False
        near = self.rect.inflate(42, 32)  # 交互检测范围
        for actor in actors:
            interact_hit = actor.interacting and actor.rect.colliderect(near)     # E键交互
            attack_hit = actor.attacking and actor.attack_rect.colliderect(self.rect.inflate(4, 4))  # 攻击命中
            if interact_hit or attack_hit:
                self.timer = self.hold_frames
                self.just_pressed = True

        if self.timer > 0:
            self.timer -= 1
        self.active = self.timer > 0

    def draw(self, surf: pygame.Surface, camera: Camera, font: pygame.font.Font, theme: str = "blood_moon_ruins") -> None:
        r = camera.apply(self.rect)

        if theme == "spring_castle":
            if self.active:
                draw_glow(surf, r, (255, 212, 166), 52, 12)
            pygame.draw.rect(surf, (180, 146, 112), r.move(3, 5), border_radius=8)
            pygame.draw.rect(surf, (244, 233, 217), r, border_radius=8)
            pygame.draw.rect(surf, (252, 227, 171) if self.active else (211, 187, 154), pygame.Rect(r.x + 3, r.y + 2, r.w - 6, r.h - 4), border_radius=6)
            cap_y = r.y - 10 if self.active else r.y - 4
            cap = pygame.Rect(r.x + 7, cap_y, r.w - 14, 10)
            pygame.draw.ellipse(surf, (244, 134, 168), cap)
            pygame.draw.ellipse(surf, (171, 93, 111), cap, 2)
            draw_text(surf, font, "E / bloom", (r.x - 8, r.y - 24), (255, 244, 238))
            return

        if theme == "blood_moon_ruins":
            if self.active:
                draw_glow(surf, r, (236, 84, 90), 52, 12)
            pygame.draw.rect(surf, (17, 13, 16), r.move(3, 5), border_radius=6)
            pygame.draw.rect(surf, (79, 70, 74), r, border_radius=6)
            pygame.draw.rect(surf, (136, 71, 77) if self.active else (94, 54, 60), pygame.Rect(r.x + 3, r.y + 2, r.w - 6, r.h - 4), border_radius=5)
            cap_y = r.y - 10 if self.active else r.y - 4
            cap = pygame.Rect(r.x + 8, cap_y, r.w - 16, 10)
            pygame.draw.ellipse(surf, (228, 72, 78), cap)
            pygame.draw.ellipse(surf, (95, 30, 36), cap, 2)
            draw_text(surf, font, "E / hit", (r.x - 4, r.y - 24), (255, 220, 220))
            return

        if self.active:
            draw_glow(surf, r, (255, 215, 104), 48, 12)

        base = (255, 215, 104) if self.active else (127, 92, 63)
        pygame.draw.rect(surf, (21, 18, 18), r.move(3, 5), border_radius=6)
        pygame.draw.rect(surf, (96, 61, 44), r, border_radius=6)
        pygame.draw.rect(surf, base, pygame.Rect(r.x + 3, r.y + 2, r.w - 6, r.h - 4), border_radius=5)
        pygame.draw.rect(surf, (31, 24, 20), r, 2, border_radius=6)

        cap_y = r.y - 8 if self.active else r.y - 3
        cap = pygame.Rect(r.x + 7, cap_y, r.w - 14, 10)
        pygame.draw.rect(surf, (255, 112, 103), cap, border_radius=4)
        pygame.draw.rect(surf, (102, 36, 36), cap, 2, border_radius=4)
        draw_text(surf, font, "E / hit", (r.x - 4, r.y - 24), (232, 237, 250))
class Door:
    """条件门--需同时满足多个触发条件才开启。支持角色门禁(role_gate)和物品条件(requires_items)。

    一旦满足条件便永久锁存开启(_latched=True)，不会再次关闭。
    """

    def __init__(self, rect: Tuple[int, int, int, int], requires: List[str], name: str = "Door",
                 role_gate: Optional[str] = None, requires_items: Optional[List[str]] = None) -> None:
        self.rect = rect_from_tuple(rect)
        self.requires = requires
        self.name = name
        self.open = False
        self._latched = False  # 锁存标记--一旦满足条件，永久保持开启
        self.role_gate = role_gate
        self.requires_items = requires_items or []

    def update(self, triggers: Dict[str, bool], item_pedestals: Optional[Dict[str, bool]] = None) -> None:
        trigger_ok = all(triggers.get(t, False) for t in self.requires)
        item_ok = True
        if item_pedestals and self.requires_items:
            item_ok = all(item_pedestals.get(i, False) for i in self.requires_items)
        all_ok = trigger_ok and item_ok
        if all_ok:
            self._latched = True
        self.open = self._latched

    def can_pass(self, actor_role: str) -> bool:
        if not self.open:
            return False
        if self.role_gate and actor_role != self.role_gate:
            return False
        return True

    def solid_rect(self) -> Optional[pygame.Rect]:
        """开门时返回 None（可通过），关门时返回碰撞矩形。"""
        return None if self.open else self.rect

    def draw(self, surf: pygame.Surface, camera: Camera, font: pygame.font.Font, theme: str = "blood_moon_ruins") -> None:
        r = camera.apply(self.rect)
        label = "+".join(self.requires)

        if theme == "spring_castle":
            if self.open:
                draw_glow(surf, r, (255, 220, 190), 48, 16)
                pygame.draw.ellipse(surf, (255, 240, 222), r.inflate(10, 10), 3)
                pygame.draw.ellipse(surf, (246, 194, 132), r.inflate(0, -4), 2)
                for i in range(5):
                    pygame.draw.ellipse(surf, (255, 200, 222), (r.x - 4 + i * 9, r.y + 15 + i * 15, 6, 4))
                draw_text(surf, font, "OPEN", (r.x - 4, r.y - 22), (255, 244, 238))
                return

            pygame.draw.rect(surf, (169, 147, 121), r.move(4, 5), border_radius=10)
            pygame.draw.rect(surf, (242, 232, 216), r, border_radius=10)
            inner = pygame.Rect(r.x + 5, r.y + 6, r.w - 10, r.h - 12)
            pygame.draw.rect(surf, (232, 244, 223), inner, border_radius=8)
            pygame.draw.rect(surf, (214, 176, 110), r, 3, border_radius=10)
            for y in range(r.y + 14, r.bottom - 10, 20):
                pygame.draw.line(surf, (186, 211, 174), (r.x + 6, y), (r.right - 6, y), 2)
            for y in range(r.y + 16, r.bottom - 12, 22):
                pygame.draw.circle(surf, (244, 145, 179), (r.x + 6, y), 3)
                pygame.draw.circle(surf, (244, 145, 179), (r.right - 6, y + 5), 3)
            draw_text(surf, font, label, (r.x - 8, r.y - 22), (255, 244, 238))
            return

        if theme == "blood_moon_ruins":
            if self.open:
                draw_glow(surf, r, (228, 64, 70), 48, 16)
                pygame.draw.rect(surf, (228, 64, 70), r.inflate(9, 9), 2, border_radius=10)
                pygame.draw.line(surf, (228, 64, 70), (r.centerx, r.y + 6), (r.centerx, r.bottom - 6), 1)
                draw_text(surf, font, "OPEN", (r.x - 4, r.y - 22), (255, 214, 214))
                return

            pygame.draw.rect(surf, (20, 16, 19), r.move(4, 5), border_radius=7)
            pygame.draw.rect(surf, (70, 63, 69), r, border_radius=7)
            inner = pygame.Rect(r.x + 5, r.y + 6, r.w - 10, r.h - 12)
            pygame.draw.rect(surf, (91, 80, 87), inner, border_radius=5)
            pygame.draw.rect(surf, (145, 60, 66), r, 3, border_radius=7)
            for y in range(r.y + 14, r.bottom - 10, 18):
                pygame.draw.line(surf, (118, 66, 72), (r.x + 7, y), (r.right - 7, y), 2)
            for x in range(r.x + 7, r.right, 11):
                pygame.draw.line(surf, (171, 38, 47), (x, r.y + 8), (x - 8, r.y - 8), 1)
            draw_text(surf, font, label, (r.x - 8, r.y - 22), (255, 216, 216))
            return

        if self.open:
            draw_glow(surf, r, (102, 245, 198), 45, 14)
            pygame.draw.rect(surf, (102, 245, 198), r.inflate(9, 9), 2, border_radius=10)
            pygame.draw.line(surf, (102, 245, 198), (r.centerx, r.y + 6), (r.centerx, r.bottom - 6), 1)
            draw_text(surf, font, "OPEN", (r.x - 4, r.y - 22), (122, 255, 211))
            return

        pygame.draw.rect(surf, (19, 27, 42), r.move(4, 5), border_radius=7)
        pygame.draw.rect(surf, (46, 66, 96), r, border_radius=7)
        inner = pygame.Rect(r.x + 5, r.y + 6, r.w - 10, r.h - 12)
        pygame.draw.rect(surf, (60, 86, 120), inner, border_radius=5)
        pygame.draw.rect(surf, (151, 177, 219), r, 3, border_radius=7)

        for y in range(r.y + 14, r.bottom - 10, 18):
            pygame.draw.line(surf, (82, 112, 150), (r.x + 7, y), (r.right - 7, y), 2)
        for x in range(r.x + 11, r.right - 5, 14):
            pygame.draw.line(surf, (40, 58, 84), (x, r.y + 8), (x, r.bottom - 8), 1)

        draw_text(surf, font, label, (r.x - 8, r.y - 22), (216, 226, 246))


# --------------- 进阶谜题实体 ---------------

class PushableBox:
    """可推箱子--角色靠近时可水平推动。weight=1人人可推，weight=2仅战士可推。"""
    def __init__(self, rect: Tuple[int, int, int, int], weight: int = 1) -> None:
        self.rect = rect_from_tuple(rect)
        self.spawn_rect = self.rect.copy()
        self.weight = weight
        self.x = float(self.rect.x)

    def reset(self) -> None:
        self.rect = self.spawn_rect.copy()
        self.x = float(self.rect.x)

    def update(self, actors: List[ActorView], solids: List[pygame.Rect]) -> None:
        # 角色靠近箱子时推动，方向由相对位置决定
        pushed = False
        for actor in actors:
            if self.weight >= 2 and getattr(actor, 'role', None) != ROLE_WARRIOR:
                continue  # 重箱只有战士能推
            # 角色碰撞箱与箱子重叠时触发推动
            if not actor.rect.colliderect(self.rect.inflate(20, 20)):
                continue
            # 由角色在箱子左侧还是右侧决定推动方向
            dx = actor.rect.centerx - self.rect.centerx
            push_speed = 4.5  # 推动速度接近玩家步行速度
            self.x += push_speed * (-1 if dx > 0 else 1)
            pushed = True
        if not pushed:
            return
        self.rect.x = int(round(self.x))
        # 碰撞修正--碰到其他实体时沿边停止
        for s in solids:
            if s is self.rect:
                continue
            if self.rect.colliderect(s):
                if self.x > self.spawn_rect.x:
                    self.rect.right = s.left
                else:
                    self.rect.left = s.right
                self.x = float(self.rect.x)
                break

    def draw(self, surf: pygame.Surface, camera: "Camera", theme: str = "blood_moon_ruins") -> None:
        r = camera.apply(self.rect)
        pygame.draw.rect(surf, (70, 45, 20), r, border_radius=4)
        pygame.draw.rect(surf, (120, 80, 35), r.inflate(-4, -4), border_radius=3)
        pygame.draw.line(surf, (155, 110, 50), (r.x + 4, r.y + 3), (r.right - 4, r.y + 3), 2)
        pygame.draw.line(surf, (80, 50, 25), (r.x + 2, r.bottom - 3), (r.right - 2, r.bottom - 3), 2)
        if self.weight >= 2:
            pygame.draw.line(surf, (200, 160, 60), (r.x + 6, r.y + 6), (r.right - 10, r.bottom - 6), 2)
            pygame.draw.line(surf, (200, 160, 60), (r.right - 6, r.y + 6), (r.x + 10, r.bottom - 6), 2)


class HazardZone:
    """环境危险区域--非免疫角色接触即死。三种类型：fire(战士免疫)、water(斥候免疫)、void(工程师免疫)。"""
    def __init__(self, rect: Tuple[int, int, int, int], hazard_type: str = "fire") -> None:
        self.rect = rect_from_tuple(rect)
        self.hazard_type = hazard_type

    def kills(self, actor) -> bool:
        if not self.rect.colliderect(actor.rect):
            return False
        immune_role = HAZARD_IMMUNITIES.get(self.hazard_type)
        if immune_role and getattr(actor, 'role', None) == immune_role:
            return False
        return True

    def draw(self, surf: pygame.Surface, camera: "Camera", tick: int) -> None:
        r = camera.apply(self.rect)
        if self.hazard_type == "fire":
            for i in range(0, r.w, 14):
                flicker = int(math.sin((tick + i * 5) / 70) * 5)
                h = 8 + abs(flicker)
                shade = 200 + int(math.sin((tick + i * 7) / 90) * 40)
                color = (min(255, shade + 40), max(20, shade - 110), 10)
                flame_r = pygame.Rect(r.x + i, r.y + r.h - h - flicker, 12, h + 4)
                pygame.draw.ellipse(surf, color, flame_r)
                top_color = (255, min(255, shade - 30), 40)
                tip_r = pygame.Rect(r.x + i + 2, r.y + r.h - h - flicker - 5, 8, 8)
                pygame.draw.ellipse(surf, top_color, tip_r)
            glow = pygame.Surface((r.w + 20, r.h + 20), pygame.SRCALPHA)
            glow.fill((255, 80, 20, 28))
            surf.blit(glow, (r.x - 10, r.y - 10))
        elif self.hazard_type == "water":
            water = pygame.Surface(r.size, pygame.SRCALPHA)
            water.fill((30, 80, 200, 140))
            surf.blit(water, r)
            for i in range(0, r.w, 20):
                wave_y = int(math.sin((tick + i * 3) / 60) * 3)
                pygame.draw.line(surf, (120, 180, 255, 180), (r.x + i, r.y + 4 + wave_y), (r.x + i + 16, r.y + 4 + wave_y), 2)
        elif self.hazard_type == "void":
            pygame.draw.rect(surf, (15, 0, 35), r, border_radius=4)
            for i in range(0, r.w, 24):
                px = r.x + i + int(math.sin((tick + i) / 110) * 4)
                py = r.centery + int(math.cos((tick + i) / 130) * 6)
                alpha = 130 + int(math.sin((tick + i) / 80) * 40)
                pygame.draw.circle(surf, (80, 20, 140, alpha), (px, py), 5)


class Item:
    """可拾取物品--角色按E拾取/丢弃。类型：gem(宝石)、key_red/key_blue(钥匙)、orb(球)。"""
    ITEM_COLORS = {
        "gem": (255, 100, 200),
        "key_red": (255, 60, 60),
        "key_blue": (60, 120, 255),
        "orb": (255, 220, 80),
    }

    def __init__(self, item_type: str, rect: Tuple[int, int, int, int]) -> None:
        self.item_type = item_type
        self.rect = rect_from_tuple(rect)
        self.spawn = self.rect.topleft
        self.carrier = None
        self.on_ground = True

    def reset(self) -> None:
        self.rect.topleft = self.spawn
        self.carrier = None
        self.on_ground = True

    def pickup(self, carrier) -> bool:
        if self.on_ground and self.carrier is None:
            self.carrier = carrier
            self.on_ground = False
            return True
        return False

    def drop(self) -> None:
        if self.carrier is not None:
            self.rect.midtop = (self.carrier.rect.centerx, self.carrier.rect.bottom + 2)
            self.carrier = None
            self.on_ground = True

    def update(self, solids: Optional[List[pygame.Rect]] = None) -> None:
        # 被携带时跟随 carrier；在地面时受重力下落
        if self.carrier is not None:
            self.rect.centerx = self.carrier.rect.centerx
            self.rect.bottom = self.carrier.rect.top - 4
        elif self.on_ground and solids is not None:
            # 简单重力--下落到实体顶部停止
            self.rect.y += 5
            for s in solids:
                if self.rect.colliderect(s):
                    self.rect.bottom = s.top
                    break

    def draw(self, surf: pygame.Surface, camera: "Camera", tick: int) -> None:
        r = camera.apply(self.rect)
        base_color = self.ITEM_COLORS.get(self.item_type, (200, 200, 200))
        glow_alpha = 90 + int(math.sin(tick / 150) * 35)
        glow = pygame.Surface((r.w + 16, r.h + 16), pygame.SRCALPHA)
        pygame.draw.circle(glow, (*base_color, glow_alpha), (glow.get_width() // 2, glow.get_height() // 2), r.w // 2 + 7)
        surf.blit(glow, (r.x - 8, r.y - 8))
        for i in range(3):
            offset = int(math.sin((tick + i * 60) / 100) * 2)
            highlight = (min(255, base_color[0] + 80), min(255, base_color[1] + 80), min(255, base_color[2] + 80))
            pygame.draw.circle(surf, highlight, (r.centerx + offset - i, r.centery + offset - 2), max(2, r.w // 2 - i * 2))
        pygame.draw.circle(surf, base_color, r.center, r.w // 2)
        pygame.draw.circle(surf, (255, 255, 255), (r.centerx - 1, r.centery - 2), max(1, r.w // 6))


class ItemPedestal:
    """物品底座--接受指定类型物品，物品放入后吸附居中并激活，跨回合保持状态。"""
    def __init__(self, trigger_id: str, rect: Tuple[int, int, int, int], accepts_item: str) -> None:
        self.id = trigger_id
        self.rect = rect_from_tuple(rect)
        self.accepts_item = accepts_item
        self.active = False
        self._snap_item = None

    def reset(self) -> None:
        self.active = False
        self._snap_item = None

    def update(self, items: List[Item]) -> None:
        self.active = False
        for item in items:
            if item.item_type == self.accepts_item and item.on_ground:
                if item.rect.colliderect(self.rect.inflate(20, 20)):
                    self.active = True
                    item.rect.center = self.rect.center
                    self._snap_item = item
                    break

    def draw(self, surf: pygame.Surface, camera: "Camera", font: pygame.font.Font, tick: int) -> None:
        r = camera.apply(self.rect)
        color = (100, 255, 180) if self.active else (100, 100, 120)
        glow_alpha = 55 if self.active else 20
        glow = pygame.Surface((r.w + 20, r.h + 20), pygame.SRCALPHA)
        pygame.draw.ellipse(glow, (*color, glow_alpha), glow.get_rect())
        surf.blit(glow, (r.x - 10, r.y - 10))
        pygame.draw.ellipse(surf, (30, 30, 40), r.move(2, 3))
        pygame.draw.ellipse(surf, color, r)
        pygame.draw.ellipse(surf, (180, 200, 220) if self.active else (70, 70, 80), r, 2)
        pulse = 1 + int(math.sin(tick / 200) * 1)
        pygame.draw.ellipse(surf, (220, 255, 230) if self.active else (140, 140, 150), r.inflate(-6, -4), pulse)
        label = self.accepts_item[:3].upper()
        draw_text(surf, font, label, (r.x - 6, r.y - 18), (180, 240, 200) if self.active else (160, 160, 170))


class EngineerConsole:
    """工程师控制台--仅工程师角色可操作。按住E持续激活，松开后计时器倒计至0关闭。"""
    def __init__(self, trigger_id: str, rect: Tuple[int, int, int, int], hold_frames: int = 150) -> None:
        self.id = trigger_id
        self.rect = rect_from_tuple(rect)
        self.hold_frames = hold_frames
        self.timer = 0
        self.active = False

    def reset(self) -> None:
        self.timer = 0
        self.active = False

    def update(self, actors: List[ActorView]) -> None:
        for actor in actors:
            role = getattr(actor, 'role', None)
            if role != ROLE_ENGINEER:
                continue
            if not actor.interacting:
                continue
            dist = abs(actor.rect.centerx - self.rect.centerx)
            range_limit = getattr(actor, 'interact_range', 42)
            if dist < range_limit and abs(actor.rect.centery - self.rect.centery) < 60:
                self.timer = self.hold_frames
        if self.timer > 0:
            self.timer -= 1
        self.active = self.timer > 0

    def draw(self, surf: pygame.Surface, camera: "Camera", font: pygame.font.Font,
             theme: str = "blood_moon_ruins", tick: int = 0) -> None:
        r = camera.apply(self.rect)
        base = (80, 200, 140) if self.active else (70, 70, 90)
        glow_alpha = 50 if self.active else 15
        glow = pygame.Surface((r.w + 20, r.h + 20), pygame.SRCALPHA)
        pygame.draw.rect(glow, (*base, glow_alpha), glow.get_rect(), border_radius=8)
        surf.blit(glow, (r.x - 10, r.y - 10))
        pygame.draw.rect(surf, (20, 20, 30), r.move(2, 3), border_radius=6)
        pygame.draw.rect(surf, base, r, border_radius=6)
        inner = pygame.Rect(r.x + 3, r.y + 2, r.w - 12, r.h - 4)
        screen_color = (120, 240, 180) if self.active else (50, 50, 60)
        pygame.draw.rect(surf, screen_color, inner, border_radius=3)
        blink = int(math.sin(tick / 300) * 3)
        pygame.draw.rect(surf, (180, 255, 210) if self.active else (80, 80, 90), inner.inflate(-4, -4), blink)
        label = "ENG" if theme != "spring_castle" else "MACHINA"
        draw_text(surf, font, label, (r.x - 4, r.y - 18), (160, 240, 200) if self.active else (150, 150, 160))


class MovingPlatform:
    """移动平台/电梯--由触发器(trigger)驱动，在 base 和 target 之间移动。

    无trigger时始终启动；有trigger时仅在触发条件满足时移动。
    Player.apply_moving_platform_carry() 检测玩家站立并同步位移。
    """
    def __init__(
        self,
        rect: Tuple[int, int, int, int],
        to: Tuple[int, int],
        trigger: Optional[str],
        speed: float = 2.2,
    ) -> None:
        self.base = pygame.Vector2(rect[0], rect[1])
        self.target = pygame.Vector2(to[0], to[1])
        self.rect = rect_from_tuple(rect)
        self.trigger = trigger
        self.speed = speed
        self.pos = pygame.Vector2(rect[0], rect[1])
        self.last_pos = pygame.Vector2(rect[0], rect[1])
        self.dx = 0
        self.dy = 0

    def reset(self) -> None:
        self.pos.update(self.base)
        self.last_pos.update(self.base)
        self.rect.topleft = (int(self.pos.x), int(self.pos.y))
        self.dx = self.dy = 0

    def update(self, triggers: Dict[str, bool]) -> None:
        """根据触发器状态移动平台，计算位移量(dx, dy)供 Player 搭载使用。"""
        self.last_pos.update(self.pos)
        powered = True if self.trigger is None else triggers.get(self.trigger, False)
        goal = self.target if powered else self.base  # 启动时去target，否则回base
        delta = goal - self.pos
        dist = delta.length()
        if dist > 0.01:
            step = min(self.speed, dist)
            delta.scale_to_length(step)
            self.pos += delta
        self.rect.topleft = (int(round(self.pos.x)), int(round(self.pos.y)))
        self.dx = self.pos.x - self.last_pos.x
        self.dy = self.pos.y - self.last_pos.y

    def draw(self, surf: pygame.Surface, camera: Camera, theme: str = "blood_moon_ruins") -> None:
        path = pygame.Rect(
            min(int(self.base.x), int(self.target.x)),
            min(int(self.base.y), int(self.target.y)),
            abs(int(self.base.x - self.target.x)) + self.rect.w,
            abs(int(self.base.y - self.target.y)) + self.rect.h,
        )
        path_r = camera.apply(path)

        if theme == "spring_castle":
            pygame.draw.rect(surf, (208, 196, 176), path_r, 1, border_radius=4)
            r = camera.apply(self.rect)
            draw_glow(surf, r, (255, 216, 168), 30, 8)
            pygame.draw.rect(surf, (160, 136, 110), r.move(3, 4), border_radius=8)
            pygame.draw.rect(surf, (242, 233, 215), r, border_radius=8)
            pygame.draw.rect(surf, (122, 175, 88), pygame.Rect(r.x, r.y, r.w, 5), border_radius=4)
            for x in range(r.x + 14, r.right - 4, 20):
                pygame.draw.circle(surf, (255, 194, 215), (x, r.y + 3), 2)
            pygame.draw.rect(surf, (178, 162, 140), r, 2, border_radius=8)
            return

        if theme == "blood_moon_ruins":
            pygame.draw.rect(surf, (86, 44, 49), path_r, 1, border_radius=4)
            r = camera.apply(self.rect)
            draw_glow(surf, r, (205, 52, 60), 28, 8)
            pygame.draw.rect(surf, (24, 16, 20), r.move(3, 4), border_radius=6)
            pygame.draw.rect(surf, (74, 66, 72), r, border_radius=6)
            pygame.draw.rect(surf, (146, 43, 49), pygame.Rect(r.x, r.y, r.w, 4), border_radius=3)
            for x in range(r.x + 12, r.right - 4, 22):
                pygame.draw.line(surf, (165, 36, 45), (x, r.y + 2), (x + 10, r.y - 7), 1)
            pygame.draw.rect(surf, (35, 22, 27), r, 2, border_radius=6)
            return

        pygame.draw.rect(surf, (47, 59, 78), path_r, 1, border_radius=4)

        r = camera.apply(self.rect)
        draw_glow(surf, r, (127, 196, 255), 25, 8)
        pygame.draw.rect(surf, (21, 34, 54), r.move(3, 4), border_radius=6)
        pygame.draw.rect(surf, (88, 168, 230), r, border_radius=6)
        pygame.draw.rect(surf, (166, 222, 255), pygame.Rect(r.x + 5, r.y + 3, r.w - 10, 4), border_radius=3)

        for x in range(r.x + 16, r.right - 4, 22):
            pygame.draw.line(surf, (48, 112, 169), (x, r.y + 5), (x, r.bottom - 4), 1)
        pygame.draw.rect(surf, (23, 37, 56), r, 2, border_radius=6)
class Monster:
    """怪物--巡逻+追击AI。近距离感知玩家时加速追击，接触秒杀玩家。可被战士攻击消灭。

    patrol 范围限制怪物位置，即使追击也不会出界。每回合 reset 重生。
    """
    def __init__(self, rect: Tuple[int, int, int, int], patrol: Tuple[int, int], hp: int = 3) -> None:
        self.spawn_rect = rect_from_tuple(rect)
        self.rect = rect_from_tuple(rect)
        self.patrol = patrol
        self.hp_max = hp
        self.hp = hp
        self.alive = True
        self.facing = 1
        self.vx = 1.8
        self.attack_cooldown = 0
        self.hurt_cooldown = 0
        self.flash = 0

    def reset(self) -> None:
        self.rect = self.spawn_rect.copy()
        self.hp = self.hp_max
        self.alive = True
        self.facing = 1
        self.vx = 1.8
        self.attack_cooldown = 0
        self.hurt_cooldown = 0
        self.flash = 0

    def update(self, player_rect: pygame.Rect, solids: List[pygame.Rect]) -> bool:
        """更新怪物移动和攻击判定。返回 True 表示杀死了玩家。"""
        if not self.alive:
            return False

        if self.attack_cooldown > 0:
            self.attack_cooldown -= 1
        if self.hurt_cooldown > 0:
            self.hurt_cooldown -= 1
        if self.flash > 0:
            self.flash -= 1

        killed_player = False
        # 距离<260且同高度带 → 追击模式，否则巡逻
        center_dist = abs(player_rect.centerx - self.rect.centerx)
        same_band = abs(player_rect.centery - self.rect.centery) < 90

        if center_dist < 260 and same_band:
            self.facing = 1 if player_rect.centerx > self.rect.centerx else -1
            speed = 2.2
        else:
            speed = 1.4
            if self.rect.left < self.patrol[0]:
                self.facing = 1
            elif self.rect.right > self.patrol[1]:
                self.facing = -1

        self.rect.x += int(speed * self.facing)

        if self.rect.left < self.patrol[0]:
            self.rect.left = self.patrol[0]
            self.facing = 1
        if self.rect.right > self.patrol[1]:
            self.rect.right = self.patrol[1]
            self.facing = -1

        # 碰撞修正--碰到实体时反转方向
        for s in solids:
            if self.rect.colliderect(s):
                if self.facing > 0:
                    self.rect.right = s.left
                    self.facing = -1
                else:
                    self.rect.left = s.right
                    self.facing = 1

        attack_zone = self.rect.inflate(26, 16)  # 攻击判定范围比身体略大
        if attack_zone.colliderect(player_rect) and self.attack_cooldown <= 0:
            self.attack_cooldown = MONSTER_ATTACK_COOLDOWN
            killed_player = True

        return killed_player

    def take_damage(self, amount: int = 1) -> None:
        """受到伤害--受击冷却期间免疫伤害，hp<=0时 alive=False。"""
        if not self.alive or self.hurt_cooldown > 0:
            return
        self.hp -= amount
        self.hurt_cooldown = MONSTER_HURT_COOLDOWN
        self.flash = MONSTER_FLASH_DURATION
        if self.hp <= 0:
            self.alive = False

    def draw(self, surf: pygame.Surface, camera: Camera, font: pygame.font.Font, theme: str = "blood_moon_ruins") -> None:
        if not self.alive:
            return

        r = camera.apply(self.rect)
        if self.flash > 0:
            draw_glow(surf, r, (255, 210, 210), 60, 8)

        if theme == "spring_castle":
            body = (136, 178, 88) if self.flash == 0 else (243, 246, 236)
            pygame.draw.ellipse(surf, (25, 40, 22), pygame.Rect(r.x + 3, r.bottom - 4, r.w - 2, 8))
            pygame.draw.ellipse(surf, (86, 120, 63), r.move(2, 3))
            pygame.draw.ellipse(surf, body, r)
            pygame.draw.ellipse(surf, (77, 108, 57), r, 2)
            pygame.draw.circle(surf, (244, 116, 168), (r.centerx, r.y + 6), 9)
            for ox in (-8, 0, 8):
                pygame.draw.circle(surf, (255, 196, 219), (r.centerx + ox, r.y + 6 + abs(ox) // 4), 4)
            eye_x = r.centerx + (8 if self.facing > 0 else -8)
            pygame.draw.circle(surf, (44, 36, 32), (eye_x, r.y + 17), 4)
            pygame.draw.circle(surf, (255, 247, 180), (eye_x, r.y + 17), 2)
            pygame.draw.arc(surf, (79, 59, 49), pygame.Rect(r.x + 9, r.y + 22, r.w - 18, 10), math.radians(10), math.radians(170), 2)
            pygame.draw.line(surf, (75, 112, 58), (r.x + 7, r.bottom - 4), (r.x + 2, r.bottom + 6), 2)
            pygame.draw.line(surf, (75, 112, 58), (r.right - 7, r.bottom - 4), (r.right - 2, r.bottom + 6), 2)
        elif theme == "blood_moon_ruins":
            body = (151, 61, 68) if self.flash == 0 else (255, 230, 230)
            pygame.draw.ellipse(surf, (10, 8, 12), pygame.Rect(r.x + 3, r.bottom - 4, r.w - 2, 8))
            pygame.draw.rect(surf, (71, 28, 34), r.move(2, 3), border_radius=8)
            pygame.draw.rect(surf, body, r, border_radius=8)
            pygame.draw.rect(surf, (83, 28, 32), r, 2, border_radius=8)
            left_horn = [(r.x + 5, r.y + 5), (r.x + 11, r.y - 5), (r.x + 17, r.y + 8)]
            right_horn = [(r.right - 5, r.y + 5), (r.right - 11, r.y - 5), (r.right - 17, r.y + 8)]
            pygame.draw.polygon(surf, (235, 215, 176), left_horn)
            pygame.draw.polygon(surf, (235, 215, 176), right_horn)
            eye_x = r.centerx + (8 if self.facing > 0 else -8)
            pygame.draw.circle(surf, (29, 15, 18), (eye_x, r.y + 17), 4)
            pygame.draw.circle(surf, (255, 226, 98), (eye_x, r.y + 17), 2)
            pygame.draw.rect(surf, (84, 22, 31), pygame.Rect(r.x + 9, r.y + 27, r.w - 18, 4), border_radius=2)
            pygame.draw.rect(surf, (112, 35, 45), (r.x + 4, r.bottom - 6, 10, 6), border_radius=2)
            pygame.draw.rect(surf, (112, 35, 45), (r.right - 14, r.bottom - 6, 10, 6), border_radius=2)
        else:
            color = (255, 98, 98) if self.flash == 0 else (255, 235, 235)
            pygame.draw.ellipse(surf, (8, 12, 20), pygame.Rect(r.x + 3, r.bottom - 4, r.w - 2, 8))
            pygame.draw.rect(surf, (92, 30, 38), r.move(2, 3), border_radius=8)
            pygame.draw.rect(surf, color, r, border_radius=8)
            pygame.draw.rect(surf, (83, 28, 32), r, 2, border_radius=8)
            left_horn = [(r.x + 5, r.y + 5), (r.x + 11, r.y - 5), (r.x + 17, r.y + 8)]
            right_horn = [(r.right - 5, r.y + 5), (r.right - 11, r.y - 5), (r.right - 17, r.y + 8)]
            pygame.draw.polygon(surf, (235, 215, 176), left_horn)
            pygame.draw.polygon(surf, (235, 215, 176), right_horn)
            eye_x = r.centerx + (8 if self.facing > 0 else -8)
            pygame.draw.circle(surf, (29, 15, 18), (eye_x, r.y + 17), 4)
            pygame.draw.circle(surf, (255, 226, 98), (eye_x, r.y + 17), 2)
            pygame.draw.rect(surf, (84, 22, 31), pygame.Rect(r.x + 9, r.y + 27, r.w - 18, 4), border_radius=2)
            pygame.draw.rect(surf, (112, 35, 45), (r.x + 4, r.bottom - 6, 10, 6), border_radius=2)
            pygame.draw.rect(surf, (112, 35, 45), (r.right - 14, r.bottom - 6, 10, 6), border_radius=2)

        bg = pygame.Rect(r.x, r.y - 12, r.w, 6)
        fg = pygame.Rect(r.x, r.y - 12, int(r.w * (self.hp / self.hp_max)), 6)
        pygame.draw.rect(surf, (55, 40, 46), bg, border_radius=3)
        hp_color = (255, 207, 91) if theme != "blood_moon_ruins" else (245, 98, 108)
        pygame.draw.rect(surf, hp_color, fg, border_radius=3)
        pygame.draw.rect(surf, (23, 18, 22), bg, 1, border_radius=3)

        if self.attack_cooldown > 32:
            warn = (255, 217, 96) if theme != "blood_moon_ruins" else (255, 196, 196)
            draw_text(surf, font, "!", (r.centerx - 4, r.y - 32), warn)
class Player:
    """玩家角色--支持移动、跳跃（含二段跳）、攻击、交互。所有物理使用浮点坐标避免 Rect 取整抖动。"""

    def __init__(self, spawn: Tuple[int, int], role: str = ROLE_WARRIOR) -> None:
        self.spawn = spawn
        self.rect = pygame.Rect(spawn[0], spawn[1], PLAYER_SIZE[0], PLAYER_SIZE[1])
        self.x = float(self.rect.x)
        self.y = float(self.rect.y)
        self.vx = 0.0
        self.vy = 0.0
        self.facing = 1
        self.grounded = False
        self.attack_timer = 0
        self.attack_cooldown = 0
        self.attack_flash_timer = 0
        self.interacting = False
        self.dead = False
        self.role = role
        self.air_jump_used = False
        self._jump_prev = False

    def reset(self, spawn: Optional[Tuple[int, int]] = None) -> None:
        if spawn is not None:
            self.spawn = spawn
        self.rect.topleft = self.spawn
        self.x = float(self.rect.x)
        self.y = float(self.rect.y)
        self.vx = self.vy = 0.0
        self.facing = 1
        self.grounded = False
        self.attack_timer = 0
        self.attack_cooldown = 0
        self.attack_flash_timer = 0
        self.interacting = False
        self.dead = False
        self.air_jump_used = False
        self._jump_prev = False

    @property
    def attacking(self) -> bool:
        """当前是否在攻击动画中。"""
        return self.attack_timer > 0

    @property
    def attack_rect(self) -> pygame.Rect:
        """攻击判定框--根据朝向水平偏移 52×40。"""
        if self.facing >= 0:
            return pygame.Rect(self.rect.right - 2, self.rect.centery - 20, 52, 40)
        return pygame.Rect(self.rect.left - 50, self.rect.centery - 20, 52, 40)

    @property
    def interact_range(self) -> int:
        """交互距离--工程师84px，其他角色42px。"""
        return ENGINEER_INTERACT_RANGE if self.role == ROLE_ENGINEER else 42

    def view(self) -> ActorView:
        return ActorView(self.rect.copy(), self.facing, self.attacking, self.interacting, True, (104, 227, 255), self.role)

    def as_frame(self) -> FrameState:
        return FrameState(float(self.rect.x), float(self.rect.y), self.facing, self.attacking, self.interacting, self.grounded, self.air_jump_used, self.role)

    def apply_moving_platform_carry(self, platforms: List[MovingPlatform]) -> None:
        """检测玩家脚底是否站在移动平台上，若是则同步位移。"""
        feet = pygame.Rect(self.rect.x + 3, self.rect.bottom, self.rect.w - 6, 4)
        for platform in platforms:
            if abs(platform.dy) > 0 or abs(platform.dx) > 0:
                if feet.colliderect(platform.rect):
                    self.x += platform.dx
                    self.y += platform.dy
                    self.rect.x = int(round(self.x))
                    self.rect.y = int(round(self.y))

    def update(self, keys: pygame.key.ScancodeWrapper, attack_pressed: bool, interact_pressed: bool,
               solids: List[pygame.Rect], moving_platforms: List[MovingPlatform]) -> None:
        self.interacting = interact_pressed

        left = keys[pygame.K_a] or keys[pygame.K_LEFT]
        right = keys[pygame.K_d] or keys[pygame.K_RIGHT]
        jump = keys[pygame.K_SPACE] or keys[pygame.K_w] or keys[pygame.K_UP]

        self.vx = 0
        if left:
            self.vx -= MOVE_SPEED
            self.facing = -1
        if right:
            self.vx += MOVE_SPEED
            self.facing = 1

        # 边沿触发跳跃--只在按键按下的第一帧触发，防止按住键盘连续跳跃
        jump_edge = jump and not self._jump_prev
        self._jump_prev = jump

        if jump_edge and self.grounded:
            # 地面跳跃--重置二段跳标记
            self.vy = JUMP_SPEED
            self.grounded = False
            self.air_jump_used = False
        elif jump_edge and not self.grounded and self.role == ROLE_SCOUT and not self.air_jump_used:
            # 二段跳--仅斥候可用，速度倍率0.85
            self.vy = JUMP_SPEED * SCOUT_JUMP_MULTIPLIER
            self.air_jump_used = True

        if attack_pressed and self.attack_cooldown <= 0:
            self.attack_timer = PLAYER_ATTACK_DURATION
            self.attack_cooldown = PLAYER_ATTACK_COOLDOWN
            self.attack_flash_timer = PLAYER_ATTACK_FLASH

        if self.attack_timer > 0:
            self.attack_timer -= 1
        if self.attack_cooldown > 0:
            self.attack_cooldown -= 1
        if self.attack_flash_timer > 0:
            self.attack_flash_timer -= 1

        self.apply_moving_platform_carry(moving_platforms)

        self.x += self.vx
        self.rect.x = int(round(self.x))
        for s in solids:
            if self.rect.colliderect(s):
                if self.vx > 0:
                    self.rect.right = s.left
                elif self.vx < 0:
                    self.rect.left = s.right
                self.x = float(self.rect.x)

        self.vy = clamp(self.vy + GRAVITY, -999, MAX_FALL)
        self.y += self.vy
        self.rect.y = int(round(self.y))
        self.grounded = False
        for s in solids:
            if self.rect.colliderect(s):
                if self.vy > 0:
                    self.rect.bottom = s.top
                    self.grounded = True
                elif self.vy < 0:
                    self.rect.top = s.bottom
                self.vy = 0
                self.y = float(self.rect.y)

        # 坠崖检测--掉出屏幕底部300像素视为死亡
        if self.rect.top > HEIGHT + 300:
            self.dead = True

    def draw(self, surf: pygame.Surface, camera: Camera, font: pygame.font.Font,
             show_attack: bool = True, assets: Optional[Dict[str, pygame.Surface]] = None,
             model: Optional[AnimatedModel] = None, theme: str = "lumina",
             effects: Optional[EffectTextureAtlas] = None) -> None:
        r = camera.apply(self.rect)
        tick = pygame.time.get_ticks()
        state = get_animation_state(self.attacking, self.grounded, self.vx)

        pygame.draw.ellipse(surf, (7, 11, 20), pygame.Rect(r.x + 2, r.bottom - 5, r.w + 2, 9))

        img = model.get_frame(state, self.facing, tick) if model else None
        if img:
            draw_rect = img.get_rect(midbottom=(r.centerx, r.bottom + 12))
            surf.blit(img, draw_rect)
        else:
            draw_dynamic_fallback_character(surf, r, self.facing, state, tick, theme, 255)

        if show_attack and self.attacking:
            ar = camera.apply(self.attack_rect)
            attack_total = 11
            progress = max(0.0, min(1.0, (attack_total - self.attack_timer) / attack_total))
            frame_override = min(2, int(progress * 3))
            draw_attack_effect(
                surf,
                ar,
                self.facing,
                theme,
                tick,
                effects,
                235,
                frame_override=frame_override,
                progress=progress,
            )

        if self.interacting:
            draw_interact_effect(surf, r, tick, effects)
            draw_text(surf, font, "use", (r.x - 2, r.y - 20), (255, 236, 137))
class Ghost:
    """影子--逐帧回放录制数据。通过绝对坐标回放（不依赖物理引擎），实现精确的时间循环机制。

    影子与玩家无碰撞（始终可重叠穿过），攻击可命中怪物和按钮。
    """

    def __init__(self, frames: List[FrameState], index: int, role: str = ROLE_WARRIOR) -> None:
        self.frames = frames
        self.index = index
        self.role = role
        self.rect = pygame.Rect(0, 0, PLAYER_SIZE[0], PLAYER_SIZE[1])
        self.facing = 1
        self.attacking = False
        self.interacting = False
        self.grounded = False
        self.vx = 0.0
        self.attack_anim_timer = 0
        self.prev_attacking = False

    @property
    def interact_range(self) -> int:
        """交互距离--同 Player，工程师84px，其他42px。"""
        return ENGINEER_INTERACT_RANGE if self.role == ROLE_ENGINEER else 42

    def update(self, frame_index: int) -> None:
        if not self.frames:
            return
        previous_x = self.rect.x
        f = self.frames[min(frame_index, len(self.frames) - 1)]
        self.rect.topleft = (int(round(f.x)), int(round(f.y)))
        self.vx = self.rect.x - previous_x if frame_index > 0 else 0.0
        self.facing = f.facing
        self.attacking = f.attacking
        self.interacting = f.interacting
        self.grounded = f.grounded

        # 本地攻击动画计时器--回放中平滑过渡3帧特效
        # 检测攻击上升沿启动动画，避免闪烁
        if self.attacking and not self.prev_attacking:
            self.attack_anim_timer = PLAYER_ATTACK_DURATION
        elif self.attack_anim_timer > 0:
            self.attack_anim_timer -= 1
        self.prev_attacking = self.attacking

    @property
    def attack_rect(self) -> pygame.Rect:
        if self.facing >= 0:
            return pygame.Rect(self.rect.right - 2, self.rect.centery - 20, 52, 40)
        return pygame.Rect(self.rect.left - 50, self.rect.centery - 20, 52, 40)

    def view(self) -> ActorView:
        colors = [(187, 146, 255), (255, 159, 225), (149, 255, 220)]
        return ActorView(self.rect.copy(), self.facing, self.attacking, self.interacting, False, colors[(self.index - 1) % len(colors)], self.role)

    def draw(self, surf: pygame.Surface, camera: Camera, font: pygame.font.Font,
             show_attack: bool = True, model: Optional[AnimatedModel] = None,
             theme: str = "lumina", effects: Optional[EffectTextureAtlas] = None) -> None:
        r = camera.apply(self.rect)
        tick = pygame.time.get_ticks()

        # 影子纯图片渲染--无矩形色块、无边框、无名字标签
        state = get_animation_state(self.attacking, self.grounded, self.vx)
        img = model.get_frame(state, self.facing, tick) if model else None
        if img:
            img = img.copy()
            img.set_alpha(110)
            draw_rect = img.get_rect(midbottom=(r.centerx, r.bottom + 12))
            surf.blit(img, draw_rect)
        else:
            draw_dynamic_fallback_character(surf, r, self.facing, state, tick, theme, 110)

        if show_attack and self.attacking:
            ar = camera.apply(self.attack_rect)
            attack_total = 11
            progress = max(0.0, min(1.0, (attack_total - self.attack_anim_timer) / attack_total))
            frame_override = min(2, int(progress * 3))
            draw_attack_effect(
                surf,
                ar,
                self.facing,
                theme,
                tick,
                effects,
                105,
                ghost=True,
                frame_override=frame_override,
                progress=progress,
            )
class Level:
    """关卡容器--从 LEVELS 字典解析所有实体，提供统一的更新/渲染接口。"""

    def __init__(self, data: Dict) -> None:
        self.name = data["name"]
        self.tip = data["tip"]
        self.width = data.get("width", 1400)
        self.spawn = data["spawn"]
        self.exit_rect = rect_from_tuple(data["exit"])
        self.platforms = [rect_from_tuple(r) for r in data.get("platforms", [])]
        self.decoration = [rect_from_tuple(r) for r in data.get("decoration", [])]
        self.plates = [PressurePlate(p["id"], p["rect"]) for p in data.get("plates", [])]
        self.buttons = [ButtonSwitch(b["id"], b["rect"], b.get("hold", 150)) for b in data.get("buttons", [])]
        self.doors = [Door(d["rect"], d["requires"], d.get("name", "Door"),
                          d.get("role_gate"), d.get("requires_items")) for d in data.get("doors", [])]
        self.moving_platforms = [
            MovingPlatform(mp["rect"], mp["to"], mp.get("trigger"), mp.get("speed", 2.2))
            for mp in data.get("moving_platforms", [])
        ]
        self.monsters = [Monster(m["rect"], m["patrol"], m.get("hp", 3)) for m in data.get("monsters", [])]
        self.pushable_boxes = [PushableBox(b["rect"], b.get("weight", 1)) for b in data.get("pushable_boxes", [])]
        self.hazards = [HazardZone(h["rect"], h.get("type", "fire")) for h in data.get("hazards", [])]
        self.items = [Item(it["type"], it["rect"]) for it in data.get("items", [])]
        self.item_pedestals = [ItemPedestal(ip["id"], ip["rect"], ip["accepts_item"]) for ip in data.get("item_pedestals", [])]
        self.engineer_consoles = [EngineerConsole(ec["id"], ec["rect"], ec.get("hold", 150)) for ec in data.get("engineer_consoles", [])]
        self.background = data.get("background", (16, 21, 34))
        self.theme = data.get("theme", "blood_moon_ruins")

    def reset_dynamic(self) -> None:
        """重置所有动态实体--按钮、移动平台、怪物、门、压力板、控制台、箱子、底座。
        物品不重置（跨回合持久化），底座重置。
        """
        for b in self.buttons:
            b.reset()
        for mp in self.moving_platforms:
            mp.reset()
        for m in self.monsters:
            m.reset()
        for d in self.doors:
            d.open = False
            d._latched = False
        for p in self.plates:
            p.active = False
        for ec in self.engineer_consoles:
            ec.reset()
        for box in self.pushable_boxes:
            box.reset()
        # 物品不重置--跨回合持久化，使多回合谜题成为可能
        # （宝石一旦放入底座就保持激活，不需要每回合重新放置）
        for ip in self.item_pedestals:
            ip.reset()

    def triggers(self) -> Dict[str, bool]:
        states = {}
        for p in self.plates:
            states[p.id] = p.active
        for b in self.buttons:
            states[b.id] = b.active
        for ec in self.engineer_consoles:
            states[ec.id] = ec.active
        for ip in self.item_pedestals:
            states[ip.id] = ip.active
        return states

    def item_pedestal_states(self) -> Dict[str, bool]:
        return {ip.id: ip.active for ip in self.item_pedestals}

    def solid_rects(self) -> List[pygame.Rect]:
        """获取所有实体碰撞矩形--平台 + 移动平台 + 关闭的门 + 箱子。"""
        solids = list(self.platforms)
        solids.extend(mp.rect for mp in self.moving_platforms)
        for door in self.doors:
            sr = door.solid_rect()
            if sr is not None:
                solids.append(sr)
        solids.extend(box.rect for box in self.pushable_boxes)
        return solids

    def update_triggers_and_doors(self, actors: List[ActorView]) -> None:
        for plate in self.plates:
            plate.update(actors, self.pushable_boxes)
        for button in self.buttons:
            button.update(actors)
        for ec in self.engineer_consoles:
            ec.update(actors)
        for item in self.items:
            item.update(self.solid_rects())
        for ip in self.item_pedestals:
            ip.update(self.items)
        states = self.triggers()
        ip_states = self.item_pedestal_states()
        for door in self.doors:
            door.update(states, ip_states)
        for platform in self.moving_platforms:
            platform.update(states)

    def draw(self, surf: pygame.Surface, camera: Camera, fonts: Dict[str, pygame.font.Font],
             assets: Optional[Dict[str, pygame.Surface]] = None,
             skip_background: bool = False) -> None:
        tick = pygame.time.get_ticks()
        if not skip_background:
            theme_backgrounds = assets.get("theme_backgrounds", {}) if assets else {}
            bg_img = theme_backgrounds.get(self.theme) if theme_backgrounds else None
            if bg_img is None and assets:
                bg_img = assets.get("background")
            if bg_img:
                surf.blit(bg_img, (0, 0))
            else:
                draw_night_background(surf, camera, self.width, self.background)

        for hazard in self.hazards:
            hazard.draw(surf, camera, tick)

        for deco in self.decoration:
            draw_themed_decoration(surf, camera.apply(deco), self.theme)

        for p in self.platforms:
            draw_themed_platform_tile(surf, camera.apply(p), self.theme)

        for mp in self.moving_platforms:
            mp.draw(surf, camera, self.theme)

        for box in self.pushable_boxes:
            box.draw(surf, camera, self.theme)

        for item in self.items:
            item.draw(surf, camera, tick)

        for ip in self.item_pedestals:
            ip.draw(surf, camera, fonts["tiny"], tick)

        for ec in self.engineer_consoles:
            ec.draw(surf, camera, fonts["tiny"], self.theme, tick)

        er = camera.apply(self.exit_rect)
        draw_themed_exit(surf, er, fonts["small"], self.theme)

        for plate in self.plates:
            plate.draw(surf, camera, self.theme)
        for button in self.buttons:
            button.draw(surf, camera, fonts["tiny"], self.theme)
        for door in self.doors:
            door.draw(surf, camera, fonts["tiny"], self.theme)
LEVELS: List[Dict] = [
    # ═══════════════════════════════════════════════════════════════
    # L1 -- "The Sentinel"（哨兵）
    # 核心机制：怪物 + 火墙 + 桥梁 + 宝石/祭坛
    # ═══════════════════════════════════════════════════════════════
    # 一头怪物守卫唯一通道，只有战士能杀死它。
    # 一道 74px 高的火墙横贯走廊--太高无法跳过。
    # 只有战士（免疫火焰）能穿过火墙；其他角色需要桥梁。
    # 斥候从高台取得宝石。箱子压住 P1。工程师激活 BRIDGE 控制台降下桥梁跨过火墙。
    #
    # 正确顺序：战士 → 工程师 → 斥候（或 工程师 → 战士 → 斥候）
    # 斥候必须最后：需要桥梁跨火 + 战士杀怪清理通道。
    #  - 工程师：激活 BRIDGE 控制台 → 桥梁降下跨过火墙
    #  - 战士：免疫火焰，穿越火墙，击杀怪物，将箱子推到 P1 上
    #  - 斥候：过桥（安全跨越火墙），穿过死怪（战士影子已击杀），
    #          二段跳上高台取宝石，放入祭坛
    #  - 最终回合：门开（P1+ALTAR+BRIDGE），玩家通过出口
    {
        "name": "Level 1 - The Sentinel",
        "tip": "A sentinel blocks the path. A wall of fire guards its lair. Raise the bridge, strike it down. A gem glitters above.",
        "width": 1400,
        "spawn": (60, 530),
        "exit": (1280, 520, 46, 64),
        "platforms": [
            (0, 584, 1400, 56),           # ground
            (680, 374, 180, 20),           # ledge behind monster (210px, Scout 248)
        ],
        "decoration": [(60, 556, 70, 28), (1200, 556, 70, 28)],
        "plates": [
            {"id": "P1", "rect": (1000, 572, 70, 12)},  # box pushed here holds it
        ],
        "buttons": [],
        "doors": [
            {"name": "Sentinel Gate", "rect": (1100, 200, 40, 384),
             "requires": ["P1", "ALTAR", "BRIDGE"]},
        ],
        "moving_platforms": [
            # 桥梁从上方 (y=220, 不可触及) 下降到 y=496（火墙顶部 y=510 的安全高度）
            # 仅在 BRIDGE 激活时降下
            {"rect": (360, 220, 180, 18), "to": (360, 496), "trigger": "BRIDGE", "speed": 2.5},
        ],
        "monsters": [
            {"rect": (550, 434, 38, 150), "patrol": (530, 660), "hp": 1},
        ],
        "hazards": [
            # 高火墙 -- 74px。最大跳高~134px只能跳到 y=450，
            # 火墙顶在 y=510，跳不过去一定落在火里死亡。
            # 只有战士（免疫）能穿越。其他角色必须走桥梁。
            {"rect": (380, 510, 150, 74), "type": "fire"},
        ],
        "items": [
            {"type": "gem", "rect": (760, 352, 16, 16)},  # on ledge behind monster
        ],
        "item_pedestals": [
            {"id": "ALTAR", "rect": (250, 570, 40, 14), "accepts_item": "gem"},
        ],
        "pushable_boxes": [
            {"rect": (300, 550, 34, 34), "weight": 1},  # push onto P1
        ],
        "engineer_consoles": [
            {"id": "BRIDGE", "rect": (340, 556, 42, 24), "hold": 360},
        ],
        "background": (18, 18, 35),
        "theme": "blood_moon_ruins",
    },
    # ═══════════════════════════════════════════════════════════════
    # L2 -- "The Lift"（升降机）
    # 核心机制：影子合作链--斥候踏板驱动电梯，战士清路，工程师乘梯
    # ═══════════════════════════════════════════════════════════════
    # 双层结构--影子必须互相依赖才能通关：
    #
    #   回合1 斥候：二段跳到2F → 站在 P_SCOUT 上
    #               → P_SCOUT 驱动电梯升到2F
    #   回合2 战士：走路 → 杀怪 → 穿火墙（免疫）→ 踩 P_WAR
    #               → 清理1F通道给工程师
    #   回合3 工程师：走过死怪 → 乘电梯（斥候影子持续激活 P_SCOUT）
    #                  → 到达2F → 激活 E_CONSOLE
    #   最终(战士过)：走过死怪 → 穿火墙 → 门开 → 出口
    #
    #   1F: 出生 → 👹怪(320) → [电梯550] → 🔥火350px🔥 → P_WAR → 🚪 → 🚩
    #   2F:         ═══ [P_SCOUT] ═══ [E_CONSOLE] ═══
    #               ↑ 斥候二段跳     ↑ 工程师乘梯上来激活
    #
    #   依赖链：斥候(电梯) → 战士(清路) → 工程师(乘梯)
    {
        "name": "Level 2 - The Lift",
        "tip": "One must climb to raise the lift. One must fight to clear the path. One must ride -- but only when the others hold their ground.",
        "width": 1850,
        "spawn": (60, 530),
        "exit": (1650, 520, 46, 64),
        "platforms": [
            (0, 584, 1850, 56),              # 1F ground
            (450, 380, 600, 20),              # 2F platform (204px, Scout 243→can, single 141→can't)
        ],
        "decoration": [(60, 556, 80, 28), (600, 556, 50, 28), (1200, 556, 70, 28), (1550, 556, 70, 28)],
        "plates": [
            # 斥候站在2F此处 → 电梯升至2F并保持在上面
            {"id": "P_SCOUT", "rect": (750, 368, 70, 12)},
            # 战士站在火墙后方（杀怪后）
            {"id": "P_WAR", "rect": (1150, 572, 70, 12)},
        ],
        "buttons": [],
        "doors": [
            {"name": "Foundry Gate", "rect": (1400, 200, 40, 384),
             "requires": ["P_WAR", "P_SCOUT", "E_CONSOLE"]},
        ],
        "moving_platforms": [
            # 电梯在 x=550（火墙从x=650开始），工程师安全乘梯
            {"rect": (550, 560, 100, 18), "to": (550, 380), "trigger": "P_SCOUT", "speed": 1.8},
        ],
        "monsters": [
            # 挡在1F通往电梯的路上，只有战士能杀
            {"rect": (320, 434, 38, 150), "patrol": (300, 360), "hp": 1},
        ],
        "hazards": [
            # 火墙，仅战士免疫。覆盖通往P_WAR和门的通道
            {"rect": (650, 504, 350, 80), "type": "fire"},   # starts after elevator(550-650)
        ],
        "items": [],
        "item_pedestals": [],
        "pushable_boxes": [],
        "engineer_consoles": [
            # 工程师乘电梯到2F后激活此控制台
            {"id": "E_CONSOLE", "rect": (980, 356, 42, 24), "hold": 600},
        ],
        "background": (18, 18, 35),
        "theme": "blood_moon_ruins",
    },
    # ═══════════════════════════════════════════════════════════════
    # L3 -- "The Tower"（高塔）
    # 核心机制：垂直三层 + 双电梯接力 + 虚空障碍
    # ═══════════════════════════════════════════════════════════════
    # 三层高塔。地面有虚空危险（工程师免疫）。
    # 中层通过电梯1到达（工程师控制台 LIFT1）。
    # 中层有斥候控制台 LIFT2 通向顶层。
    # 虚空阻断地面通道 → 工程师必须先走。
    # 顶层有宝石 → 放入中层祭坛。
    #
    # 正确顺序：工程师 → 斥候 → 战士
    #  - 工程师：免疫虚空，穿越后激活 LIFT1
    #  - 斥候：乘 LIFT1 到中层 → 激活 LIFT2 → 乘梯到顶层 → 取宝石
    #  - 战士：可选（推箱子挡住虚空供他人通过）
    #  - 最终回合：ALTAR 激活 → 门开 → 乘两段电梯 → 顶层出口
    {
        "name": "Level 3 - The Tower",
        "tip": "The void devours the unwary. A tower of lifts waits for an engineer's spark. Who ascends first, and who follows?",
        "width": 1400,
        "spawn": (60, 530),
        "exit": (1100, 80, 46, 56),
        "platforms": [
            (0, 584, 600, 56),            # ground left of void
            (720, 584, 700, 56),           # ground right of void
            (400, 340, 300, 20),           # mid platform
            (600, 100, 280, 20),           # top platform
        ],
        "decoration": [(60, 556, 70, 28), (1250, 556, 70, 28)],
        "plates": [],
        "buttons": [],
        "doors": [
            {"name": "Summit Gate", "rect": (700, 200, 40, 200), "requires": ["ALTAR"]},
        ],
        "moving_platforms": [
            {"rect": (300, 560, 100, 18), "to": (300, 340), "trigger": "LIFT1", "speed": 4.0},
            {"rect": (500, 340, 100, 18), "to": (500, 100), "trigger": "LIFT2", "speed": 4.0},
        ],
        "monsters": [],
        "hazards": [
            {"rect": (600, 556, 120, 28), "type": "void"},  # blocks ground path
        ],
        "items": [
            {"type": "gem", "rect": (720, 78, 16, 16)},  # on top platform
        ],
        "item_pedestals": [
            {"id": "ALTAR", "rect": (480, 328, 40, 14), "accepts_item": "gem"},
        ],
        "pushable_boxes": [],
        "engineer_consoles": [
            {"id": "LIFT1", "rect": (150, 556, 42, 24), "hold": 540},
            {"id": "LIFT2", "rect": (420, 316, 42, 24), "hold": 420},
        ],
        "background": (15, 20, 33),
        "theme": "spring_castle",
    },
        # ═══════════════════════════════════════════════════════════════
    # L4 -- "The Ruined City"（雾蚀遗城）
    # 核心机制：三碑试炼--勇气(战士)、信任(工程师)、守护(斥候)
    # ═══════════════════════════════════════════════════════════════
    # 1F地面被虚空区域分割为左右两半。
    # 左区=出生+勇气走廊，右区=中央广场+出口。
    # 虚空仅工程师免疫，他人需等信任桥升起后跨越。
    #
    # 正确流程：
    # 1. 战士(第一回合) -- 左区杀怪(挡路) → 踩 P_COURAGE → 勇气碑亮
    # 2. 工程师(第二回合) -- 穿越虚空(免疫) → 到右区激活 CONSOLE_TRUST → 信任桥升起
    # 3. 斥候(第三回合) -- 走信任桥过虚空 → 右区跳高台取宝石 → 放祭坛 → 踩 P_GUARD
    # 4. 最终回合 -- 三碑全亮(P_COURAGE+P_GUARD+ALTAR) → 出口门开
    #
    # 依赖链：工程师必须先行(虚空)，然后桥升起其他角色才能过虚空
    #         斥候必须最后(需要桥过虚空+二段跳上高台)
    #         战士始终在左区活动
    {
        "name": "Level 4 - The Ruined City",
        "tip": "Three monuments lie broken in the mist. Courage to slay fear. Trust to bridge the void. Guard the heart, and the path will open.",
        "width": 1810,
        "spawn": (60, 530),
        "exit": (1660, 520, 46, 64),
        "platforms": [
            (0, 584, 600, 56),               # 1F left ground
            (760, 584, 1050, 56),            # 1F right ground (760+1050=1810)
            (280, 480, 180, 20),             # left low ledge (jump 584-480=104<134 ✓)
            (1100, 380, 180, 20),            # right high ledge (scout double-jump)
            (1500, 480, 300, 20),            # exit area ledge
        ],
        "decoration": [
            (60, 556, 70, 28), (500, 556, 50, 28),
            (1000, 556, 70, 28), (1500, 556, 70, 28),
        ],
        "plates": [
            {"id": "P_COURAGE", "rect": (480, 572, 70, 12)},   # 勇气碑：左区走廊尽头
            {"id": "P_GUARD", "rect": (1150, 368, 70, 12)},     # 守护碑：右区高台
        ],
        "buttons": [],
        "doors": [
            {"name": "Mist Gate", "rect": (1500, 200, 40, 280),
             "requires": ["P_COURAGE", "P_GUARD", "ALTAR"]},
        ],
        "moving_platforms": [
            # 信任桥：宽300，从x=460到x=760，完整跨越虚空区域(600~760)
            # 升到y=500后，角色可以站在桥上从左侧走到右侧安全落地
            {"rect": (460, 580, 300, 18), "to": (460, 500), "trigger": "CONSOLE_TRUST", "speed": 4.0},
        ],
        "monsters": [
            # 左区走廊守卫（挡在P_COURAGE前面，必须战士击杀）
            {"rect": (380, 434, 38, 150), "patrol": (350, 450), "hp": 1},
        ],
        "hazards": [
            # 虚空区域：横跨600~760，分割左右1F地面
            # 信任桥升到y=500后(在虚空上方)，角色可安全跨越
            {"rect": (600, 552, 160, 32), "type": "void"},
        ],
        "items": [
            # 宝石在右区高台--斥候二段跳上去取
            {"type": "gem", "rect": (1150, 358, 16, 16)},
        ],
        "item_pedestals": [
            # 祭坛在右区地面
            {"id": "ALTAR", "rect": (1050, 572, 40, 14), "accepts_item": "gem"},
        ],
        "pushable_boxes": [],
        "engineer_consoles": [
            # 信任碑控制台：右区地面，工程师穿越虚空后激活
            {"id": "CONSOLE_TRUST", "rect": (820, 556, 42, 24), "hold": 540},
        ],
        "background": (22, 25, 35),
        "theme": "blood_moon_ruins",
    },
        # ═══════════════════════════════════════════════════════════════
    # L5 -- "The Mountain Cottage"（云岭归屋）
    # 核心机制：放下的试炼--三段桥接力 + 归途之铃
    # ═══════════════════════════════════════════════════════════════
    # 山谷宁静，溪流蜿蜒。山路断成三截，需要三种「放下」才能重连。
    # 小屋舞台在左下方，山路从右下方盘旋而上。
    # 三层高度：地面(y=584) → 低台(y=490) → 中台(y=420) → 高台(y=350)=出口
    # 每段垂直差距约94px/70px，角色跳跃可达。
    # 三段桥分别由三种「放下」触发：
    #
    # - 战士放下力量：推重箱到花坛(P_FLOWERBED) → 桥1升起(地面→低台)
    # - 工程师放下控制：激活水车(WATER_WHEEL) → 桥2升起(低台→中台)
    # - 斥候放下捷径：屋顶取归途之铃(宝石) → 放入铃架(ALTAR) → 桥3升起(中台→高台)
    # - 最终回合：三段桥全通 → 高台出口
    {
        "name": "Level 5 - The Mountain Cottage",
        "tip": "A warm cottage waits in the valley. A bell hangs above the hearth. Lay down your burdens, one by one, and the path to the clouds will rise.",
        "width": 1500,
        "spawn": (200, 530),
        "exit": (1150, 330, 46, 56),
        "platforms": [
            # 山谷地面
            (0, 584, 900, 56),               # valley floor
            # 三层高度--与三段桥平接
            (900, 490, 280, 20),             # low platform (bridge 1 lands here)
            (900, 420, 280, 20),             # mid platform (bridge 2 lands here)
            (900, 350, 280, 20),             # high platform (bridge 3 lands here, exit)
            # 山路备用落点（右端）
            (1250, 584, 250, 56),            # far right ground (decoration)
            # 小屋屋顶--斥候取铃
            (400, 450, 160, 20),             # cottage roof
            # 花坛
            (480, 500, 80, 20),              # flowerbed
        ],
        "decoration": [
            (60, 556, 70, 28), (500, 556, 50, 28),
            (800, 556, 70, 28),
        ],
        "plates": [
            # 花坛机关--重箱推到花坛上
            {"id": "P_FLOWERBED", "rect": (500, 488, 70, 12)},
        ],
        "buttons": [],
        "doors": [
            # 出口门不需要，但保留门结构作为触发终点
        ],
        "moving_platforms": [
            # 桥1：从地面升到低台(490)
            {"rect": (780, 580, 120, 18), "to": (780, 490), "trigger": "P_FLOWERBED", "speed": 4.0},
            # 桥2：从低台(490)升到中台(420)
            {"rect": (900, 490, 120, 18), "to": (900, 420), "trigger": "WATER_WHEEL", "speed": 4.0},
            # 桥3：从中台(420)升到高台(350)
            {"rect": (900, 420, 120, 18), "to": (900, 350), "trigger": "ALTAR", "speed": 4.0},
        ],
        "monsters": [],
        "hazards": [
            # 浅浅的溪水横跨山谷右侧
            {"rect": (780, 570, 120, 14), "type": "water"},
        ],
        "items": [
            # 归途之铃在屋顶上
            {"type": "gem", "rect": (440, 428, 16, 16)},
        ],
        "item_pedestals": [
            # 铃架在小屋地面
            {"id": "ALTAR", "rect": (300, 572, 40, 14), "accepts_item": "gem"},
        ],
        "pushable_boxes": [
            # 门口重箱，推到花坛
            {"rect": (200, 550, 34, 34), "weight": 2},
        ],
        "engineer_consoles": [
            # 溪边水车控制台
            {"id": "WATER_WHEEL", "rect": (720, 556, 42, 24), "hold": 420},
        ],
        "background": (135, 185, 210),
        "theme": "spring_castle",
    },
            # ═══════════════════════════════════════════════════════════════
    # L6 -- "The Sanctum of Flame"（幽焰圣殿）
    # 核心机制：镜像试炼--光之桥 + 暗之桥 + 圣剑
    # ═══════════════════════════════════════════════════════════════
    # 圣殿完全左右镜像对称。光之侧(左)和暗之侧(右)需要分别激活。
    # 光桥和暗桥从中层升到上层汇合，连通中央圣殿出口。
    # 这与剧情「斩向光与暗之间的裂缝」呼应--两边同时发力才完整。
    #
    # 推荐顺序：战士→工程师→斥候
    # - 战士(光之试炼)：光之侧中层杀怪 → 踩 P_LIGHT → 光桥升起
    # - 工程师(暗之试炼)：下层穿越虚空 → 中层踩 P_DARK → 暗桥升起
    # - 斥候(心之试炼)：两桥通→走上层取圣剑宝石→回下层放祭坛→ALTAR激活
    # - 最终回合：出口门开(P_LIGHT+P_DARK+ALTAR) → 走上层出口
    {
        "name": "Level 6 - The Sanctum of Flame",
        "tip": "Two corridors flank the hall: one bathed in light, one veiled in shadow. The sword waits above, but only those who balance both may ascend.",
        "width": 1500,
        "spawn": (500, 530),
        "exit": (1170, 290, 46, 56),
        "platforms": [
            # 下层地面
            (0, 584, 1500, 56),              # full ground floor
            # 中层平台--从两侧延伸到中间
            (60, 440, 200, 20),              # 光之侧中层(左)
            (740, 440, 480, 20),             # 中央+暗侧中层(740~1220)
            # 上层圣殿--出口层
            (60, 310, 600, 20),              # 光之侧上层(左半, 60~660)
            (860, 310, 320, 20),             # 暗之侧上层(右半, 860~1180)
            # 中央高台（宝石位置）
            (580, 370, 100, 20),             # 上层中央高台
            # 光之侧中层低台（怪站这里）
            (60, 500, 160, 20),              # 光之侧低台
        ],
        "decoration": [
            (60, 556, 70, 28), (500, 556, 70, 28), (1000, 556, 70, 28),
        ],
        "plates": [
            {"id": "P_LIGHT", "rect": (170, 488, 70, 12)},   # 光之侧低台
            {"id": "P_DARK", "rect": (870, 428, 70, 12)},    # 暗之侧中层
        ],
        "buttons": [],
        "doors": [
            {"name": "Sanctum Gate", "rect": (800, 200, 40, 200),
             "requires": ["P_LIGHT", "P_DARK", "ALTAR"]},
        ],
        "moving_platforms": [
            # 光桥：从光之侧中层(440)升到上层(310)
            {"rect": (280, 440, 140, 18), "to": (280, 310), "trigger": "P_LIGHT", "speed": 4.0},
            # 暗桥：从中层(440)升到上层(310)
            {"rect": (600, 440, 140, 18), "to": (600, 310), "trigger": "P_DARK", "speed": 4.0},
        ],
        "monsters": [
            {"rect": (80, 470, 38, 114), "patrol": (60, 200), "hp": 1},  # 光之侧地面
        ],
        "hazards": [
            {"rect": (1200, 552, 160, 32), "type": "void"},  # 暗之侧下层远端
        ],
        "items": [
            {"type": "gem", "rect": (620, 348, 16, 16)},  # 上层中央高台
        ],
        "item_pedestals": [
            {"id": "ALTAR", "rect": (550, 572, 40, 14), "accepts_item": "gem"},
        ],
        "pushable_boxes": [],
        "engineer_consoles": [],
        "background": (20, 18, 35),
        "theme": "blood_moon_ruins",
    },
    # ═══════════════════════════════════════════════════════════════
    # L7 -- "The Misthollow Finale"（雾泽终响）
    # 核心机制：四段接力 + 双压终局（箱子压板）
    # ═══════════════════════════════════════════════════════════════
    # 最终关--高塔四层，三段升降梯接力向上。
    # 每一层需要一位角色开路，最终在塔顶以「箱子+角色」同时压板，
    # 象征光与暗的合力，开启最终出口。
    #
    # 推荐顺序：战士→工程师→斥候→战士→任意
    # 1. 战士：光之层（第1层）杀怪 → 踩 P_LIGHT → 升降梯1升起
    # 2. 工程师：暗之层（第2层）穿越虚空 → 踩 P_DARK → 升降梯2升起
    # 3. 斥候：取宝石（高台）→ 祭坛放宝石 → ALTAR激活 → 升降梯3升起
    # 4. 战士：上塔顶 → 推箱子到 P_LEFT → 箱子永久压住
    # 5. 最终：上塔顶 → 踩 P_RIGHT → 双板激活 → 门开 → 出口
    {
        "name": "Level 7 - The Misthollow Finale",
        "tip": "The summit awaits. Trust the path laid by your echoes, and let shadow and light stand together at the final gate.",
        "width": 1500,
        "spawn": (500, 530),
        "exit": (1410, 130, 46, 56),
        "platforms": [
            # 第1层（底层/光之层）
            (0, 584, 1500, 56),              # full ground floor
            # 第2层（暗之层）
            (0, 440, 1500, 20),              # full 2nd floor
            # 第3层（祭坛层）
            (0, 290, 1500, 20),              # full 3rd floor
            # 第4层（塔顶/出口层）
            (0, 150, 1500, 20),              # full 4th floor / rooftop
            # 宝石高台（第3层上方）
            (600, 210, 100, 20),             # gem pedestal (above 3rd floor)
        ],
        "decoration": [
            (60, 556, 70, 28), (500, 556, 70, 28), (1000, 556, 70, 28),
        ],
        "plates": [
            {"id": "P_LIGHT", "rect": (200, 572, 70, 12)},   # 光之层 (1F)
            {"id": "P_DARK", "rect": (1200, 428, 70, 12)},   # 暗之层 (2F)
            {"id": "P_LEFT", "rect": (200, 138, 70, 12)},    # 塔顶左板 (4F)
            {"id": "P_RIGHT", "rect": (1200, 138, 70, 12)},  # 塔顶右板 (4F)
        ],
        "buttons": [],
        "doors": [
            # 塔顶门--需要双板同时激活（箱子压左板+角色踩右板）
            {"name": "Final Gate", "rect": (800, 40, 40, 110),
             "requires": ["P_LEFT", "P_RIGHT"]},
        ],
        "moving_platforms": [
            # 升降梯1：光之层(584)→暗之层(440)
            {"rect": (500, 560, 120, 18), "to": (500, 440), "trigger": "P_LIGHT", "speed": 5.0},
            # 升降梯2：暗之层(440)→祭坛层(290)
            {"rect": (500, 440, 120, 18), "to": (500, 290), "trigger": "P_DARK", "speed": 5.0},
            # 升降梯3：祭坛层(290)→塔顶层(150)
            {"rect": (500, 290, 120, 18), "to": (500, 150), "trigger": "ALTAR", "speed": 5.0},
        ],
        "monsters": [
            # 光之层左廊守卫
            {"rect": (120, 470, 38, 114), "patrol": (80, 250), "hp": 1},
        ],
        "hazards": [
            # 暗之层虚空（右侧）
            {"rect": (1300, 438, 140, 20), "type": "void"},
        ],
        "items": [
            # 第3层高台上的宝石
            {"type": "gem", "rect": (640, 188, 16, 16)},
        ],
        "item_pedestals": [
            # 祭坛在第3层
            {"id": "ALTAR", "rect": (550, 278, 40, 14), "accepts_item": "gem"},
        ],
        "pushable_boxes": [
            # 塔顶的重箱--推到左压力板上压住
            {"rect": (200, 130, 34, 20), "weight": 2},
        ],
        "engineer_consoles": [],
        "background": (10, 8, 18),
        "theme": "blood_moon_ruins",
    },
]


# ═══════════════════════════════════════════════════════════
# 攻略数据 -- 每关的通关指南
# ═══════════════════════════════════════════════════════════
GUIDE_DATA: List[Dict[str, Any]] = [
    # ═══════════════════════════════════════════════════════════
    # 以下攻略经实际关卡数据验证，保证流程正确
    # ═══════════════════════════════════════════════════════════
    {
        "title": "1. The Sentinel -- 哨兵",
        "steps": [
            "[战士] 按 J/左键 攻击 -> 向右走击杀哨兵(约x=550) -> 继续向右踩 P1 压力板(约x=1000)",
            "[工程师] 按 E 交互 -> 走到左侧控制台(约x=340)按 E 激活 -> 桥从空中降下，跨过火墙",
            "[斥候] 走桥过火墙 -> 到高台(x=680~860)下方按空格二段跳 -> 走到宝石旁按E拾取 -> 回左侧放祭坛(约x=250) -> 门开 -> 向右走到出口(约x=1280)",
        ],
        "hint": "按 E 拾取/丢弃物品。战士免疫火焰，可直接穿越火墙(380~530)；工程师按 E 激活控制台；斥候空格+空格二段跳可上高台。门需要 P1+ALTAR+BRIDGE 三个条件。"
    },
    {
        "title": "2. The Lift -- 升降机",
        "steps": [
            "[斥候] 向右跳上中层平台(y=380, 按空格二段跳) -> 踩 P_SCOUT 压力板(约x=750) -> 电梯从地面升至中层(下回合影子会持续踩住P_SCOUT)",
            "[战士] 向左走击杀怪物(约x=320) -> 穿越火墙(免疫, x=650~1000) -> 到最右侧踩 P_WAR 压力板(约x=1150)",
            "[工程师] 走电梯(由斥候影子保持在中层)上二楼 -> 走到控制台(约x=980)按 E 激活 -> 门开 -> 向右走到出口(约x=1650)",
        ],
        "hint": "斥候跳上中层后影子会留在 P_SCOUT 上保持电梯升起；战士免疫火焰可穿越火墙；工程师需乘电梯到二层激活控制台。门需要 P_WAR+P_SCOUT+E_CONSOLE 三个条件。"
    },
    {
        "title": "3. The Tower -- 高塔",
        "steps": [
            "[工程师] 走到左侧控制台(约x=150)按 E 激活 LIFT1 -> 第一段电梯从地面升至中层",
            "[斥候] 乘第一段电梯到中层(y=340) -> 向右走到第二个控制台(约x=420)按 E 激活 LIFT2 -> 第二段电梯从中层升至顶层",
            "[斥候/任意] 乘第二段电梯到顶层(y=100) -> 跳上最高台取宝石(约x=720) -> 回中层放祭坛(约x=480) -> 门开 -> 出口(约x=1100)",
        ],
        "hint": "三段接力往上：工程师激活LIFT1→斥候乘LIFT1到中层激活LIFT2→回顶层取宝石。门只需要 ALTAR(祭坛放宝石)一个条件。"
    },
    {
        "title": "4. The Ruined City -- 废都",
        "steps": [
            "[战士] 向左走击杀怪物(约x=380) -> 踩 P_COURAGE 勇气之印(约x=480)",
            "[工程师] 走到控制台(约x=820)按 E 激活 CONSOLE_TRUST -> 桥从地面升起，跨越虚空区域(600~760)",
            "[斥候] 走桥过虚空 -> 到右侧中层平台下方(y=380) -> 空格二段跳上平台 -> 踩 P_GUARD(约x=1150) -> 按E拾取宝石 -> 回地面放祭坛(约x=1050) -> 门开 -> 出口(约x=1660)",
        ],
        "hint": "按 E 拾取/丢弃物品。三圣印分别对应三个角色：勇气(战士杀怪踩)、信任(工程师激活控制台造桥)、守护(斥候跳中台踩)。工程师免疫虚空。"
    },
    {
        "title": "5. The Mountain Cottage -- 云岭归屋",
        "steps": [
            "[战士] 走到门口重箱(约x=200)旁 -> 按方向键推向右侧花坛(P_FLOWERBED, 约x=500) -> 箱子压住花坛 -> 第一段桥升起",
            "[工程师] 向右走到溪边 -> 在控制台(约x=720)按 E 激活水车(WATER_WHEEL) -> 第二段桥升起",
            "[斥候] 走前两段桥上二层 -> 空格二段跳上屋顶(约x=440) -> 按E拾取归途之铃(宝石) -> 回屋内放铃架(约x=300)按E放入 -> 第三段桥升起 -> 三段桥到出口(约x=1150)",
        ],
        "hint": "按 E 拾取/丢弃物品。三段桥接力向上。重箱(重量2)需要战士才能推动。归途之铃在屋顶只有斥候二段跳够得到。放回铃架后第三段桥才升起。"
    },
    {
        "title": "6. The Sanctum of Flame -- 幽焰圣殿",
        "steps": [
            "[战士] 光之廊(左侧) -> 向左走击杀怪物(约x=80) -> 踩 P_LIGHT 压力板(约x=170) -> 光桥升起",
            "[工程师] 走光桥到中层(y=310) -> 向右走到暗之廊 -> 穿越虚空(约x=1200) -> 踩 P_DARK 压力板(约x=870) -> 暗桥升起",
            "[斥候] 走光桥或暗桥到上层(y=310) -> 按E拾取圣剑宝石(约x=620) -> 回下层放祭坛(约x=550)按E放入 -> 门开 -> 上层出口(约x=1170)",
        ],
        "hint": "按 E 拾取/丢弃物品。光暗双桥都从中层(y=440)上升到上层(y=310)。先激活哪座桥都可以。门需要 P_LIGHT+P_DARK+ALTAR 三个条件。"
    },
    {
        "title": "7. The Misthollow Finale -- 雾泽终响",
        "steps": [
            "[战士] 向左走击杀怪物(约x=120) -> 踩 P_LIGHT 压力板(约x=200) -> 第一段升降梯升起",
            "[工程师] 走第一段升降梯到2F(y=440) -> 向右走穿越虚空(约x=1300) -> 踩 P_DARK 压力板(约x=1200) -> 第二段升降梯升起",
            "[斥候] 走第二段升降梯到3F(y=290) -> 空格二段跳上高台(约x=640)按E拾取宝石 -> 回地面放祭坛(约x=550)按E放入 -> 第三段升降梯升起",
            "[战士] 走第三段升降梯到4F塔顶(y=150) -> 推重箱到 P_LEFT 压力板(约x=200)上压住",
            "[最终回合] 走第三段升降梯到4F塔顶 -> 踩 P_RIGHT 压力板(约x=1200) -> 双板激活 -> 门开 -> 出口(约x=1410)",
        ],
        "hint": "按 E 拾取/丢弃物品。四段接力向上，每段由一位角色开路激活。箱子(重量2)需要战士才能推动，推到左板上压住。最终回合踩右板完成双人同步。"
    },
]


# ═══════════════════════════════════════════════════════════
# 开场剧情 -- 7页幻灯片 -- 7页幻灯片
# ═══════════════════════════════════════════════════════════


class IntroCutscene:
    """7页故事开场幻灯片--每页含全屏插图和分段叙事文本。

    长文本按双换行拆分为段落，每次点击展示下一段；
    当前页所有段落展示完毕后，下一点击淡入淡出到下一页并重置段落计数。
    """

    def __init__(self, slides_data, screen_size: Tuple[int, int]) -> None:
        self.screen_size = screen_size
        self.slides = []
        for s in slides_data:
            paths = resource_candidates(
                s["image"],
                extra_dirs=[
                    # 你的开场剧情图目录：
                    # C:\Users\21587\Desktop\shadow_echo_project\assets\背景故事
                    ASSET_DIR / "背景故事",

                    BASE_DIR / "开场剧情",
                    BASE_DIR / "剧情图片",
                    ASSET_DIR / "cutscenes",
                    ASSET_DIR / "story",
                    ASSET_DIR / "剧情图片",
                    BASE_DIR.parent / "开场剧情",
                    BASE_DIR.parent / "剧情图片",
                ],
            )
            img = load_fit_image_candidates(paths, screen_size, alpha=False)
            # 按双换行拆分段落，丢弃空段落
            paragraphs = [p.strip() for p in s["text"].split("\n\n") if p.strip()]
            if not paragraphs:
                paragraphs = [s["text"].strip()]
            self.slides.append({"image": img, "paragraphs": paragraphs})
        self.current = 0
        self.paragraph_index = 0   # how many paragraphs are REVEALED in current slide
        self.total = len(self.slides)
        self.transition_timer = 0
        self.transition_duration = 420  # ms per half-fade
        self.fading_out = False
        self._pending_skip = False
        self.start_ticks = pygame.time.get_ticks()
        self.cjk_font = make_cjk_font(15)
        self.cjk_font_small = make_cjk_font(13)

    def paragraphs_in_current_slide(self) -> int:
        return len(self.slides[self.current]["paragraphs"])

    def next_slide(self) -> bool:
        """推进一段文字。当前页所有段落展示完毕后切换到下一页。返回 True 表示还有更多内容。"""
        slide = self.slides[self.current]
        if self.paragraph_index + 1 < len(slide["paragraphs"]):
            # 同一幻灯片内切换段落--无淡出，背景不变
            self.paragraph_index += 1
            return True
        if self.current + 1 < self.total:
            # 当前页最后一段--淡入淡出切换到下一张
            self.fading_out = True
            self.transition_timer = pygame.time.get_ticks()
            self._pending_skip = False
            return True
        return False

    def skip_all(self) -> None:
        self.current = self.total  # mark done

    def is_done(self) -> bool:
        return self.current >= self.total

    def update(self) -> None:
        if not self.fading_out:
            return
        elapsed = pygame.time.get_ticks() - self.transition_timer
        if elapsed >= self.transition_duration:
            self.fading_out = False
            self.current += 1
            self.paragraph_index = 0   # start fresh on new slide
            self.transition_timer = 0

    def _get_fade_alpha(self) -> int:
        if not self.fading_out:
            return 0
        elapsed = pygame.time.get_ticks() - self.transition_timer
        half = self.transition_duration / 2
        if elapsed <= half:
            return int(255 * (elapsed / half))
        else:
            return int(255 * max(0.0, 1.0 - (elapsed - half) / half))

    def _wrap_text(self, text: str, font: pygame.font.Font, max_width: int) -> List[str]:
        """CJK文字换行--逐字测量宽度，超出时折行。"""
        lines = []
        for paragraph in text.split("\n"):
            if paragraph == "":
                lines.append("")
                continue
            words = list(paragraph)  # character-level for CJK
            current_line = ""
            for ch in words:
                test = current_line + ch
                if font.size(test)[0] <= max_width:
                    current_line = test
                else:
                    lines.append(current_line)
                    current_line = ch
            if current_line:
                lines.append(current_line)
        return lines

    def draw(self, surf: pygame.Surface, fonts: Dict[str, pygame.font.Font]) -> None:
        sw, sh = self.screen_size
        tick = pygame.time.get_ticks()

        # ── 当前幻灯片背景图 ──
        slide = self.slides[min(self.current, self.total - 1)]
        bg_img = slide["image"]
        if bg_img:
            surf.blit(bg_img, (0, 0))
        else:
            surf.fill((13, 13, 24))

        # ── 底部渐变遮罩，确保白字清晰可读 ──
        gradient_height = int(sh * 0.36)
        gradient = pygame.Surface((sw, gradient_height), pygame.SRCALPHA)
        for y in range(gradient_height):
            alpha = int(200 * (y / gradient_height) ** 1.6)
            pygame.draw.line(gradient, (4, 4, 12, alpha), (0, y), (sw, y))
        surf.blit(gradient, (0, sh - gradient_height))

        # ── 文字面板 ──
        # 只显示当前段落（点击替换，不累积）
        visible_text = slide["paragraphs"][self.paragraph_index]

        text_font = self.cjk_font
        max_text_width = sw - 80
        wrapped = self._wrap_text(visible_text, text_font, max_text_width)
        line_height = text_font.get_linesize()
        panel_padding = 18
        panel_height = len(wrapped) * line_height + panel_padding * 2
        panel_height = min(panel_height, int(sh * 0.34))

        panel_rect = pygame.Rect(
            (sw - max_text_width - 60) // 2,
            sh - panel_height - 22,
            max_text_width + 60,
            panel_height,
        )

        # 面板半透明背景
        panel = pygame.Surface(panel_rect.size, pygame.SRCALPHA)
        panel.fill((10, 8, 18, 178))
        surf.blit(panel, panel_rect)
        pygame.draw.rect(surf, (92, 80, 110), panel_rect, 1, border_radius=14)

        # 面板上方金色装饰线
        deco_y = panel_rect.y - 8
        pygame.draw.line(surf, (219, 178, 91),
                         (panel_rect.x + 16, deco_y),
                         (panel_rect.right - 16, deco_y), 1)
        pygame.draw.circle(surf, (242, 210, 132),
                           (panel_rect.centerx, deco_y), 2)

        # 渲染换行后的文字
        visible_lines = (panel_height - panel_padding * 2) // line_height
        text_start_y = panel_rect.y + panel_padding
        for i, line in enumerate(wrapped[:visible_lines]):
            draw_text(
                surf, text_font, line,
                (panel_rect.centerx, text_start_y + i * line_height),
                (242, 232, 220),
                center=True,
            )

        # 文字超出可视区域时显示省略号
        if len(wrapped) > visible_lines:
            draw_text(
                surf, fonts["tiny"], "···",
                (panel_rect.centerx, panel_rect.bottom - 16),
                (160, 150, 170),
                center=True,
            )

        # ── 右上角幻灯片计数器 ──
        total_paras = len(slide["paragraphs"])
        if total_paras > 1:
            indicator_text = f"● {self.current + 1}/{self.total}   ¶ {self.paragraph_index + 1}/{total_paras}"
        else:
            indicator_text = f"● {self.current + 1} / {self.total}"
        indicator_w = 180 if total_paras > 1 else 120
        indicator_bg = pygame.Surface((indicator_w, 28), pygame.SRCALPHA)
        indicator_bg.fill((8, 6, 14, 140))
        ix = sw - indicator_w - 30
        iy = 20
        pygame.draw.rect(surf, (72, 64, 90), (ix, iy, indicator_w, 28), border_radius=14)
        surf.blit(indicator_bg, (ix, iy))
        draw_text(surf, fonts["tiny"], indicator_text,
                  (ix + indicator_w // 2, iy + 6), (219, 178, 91), center=True)

        # ── 底部提示文字 ──
        if (tick // 600) % 2 == 0:
            more_paragraphs = self.paragraph_index + 1 < len(slide["paragraphs"])
            more_slides = self.current + 1 < self.total
            if more_paragraphs:
                hint = "Click or press any key to continue  ·  Esc to skip"
            elif more_slides:
                hint = "Click or press any key for next scene  ·  Esc to skip"
            else:
                hint = "Click or press any key to finish  ·  Esc to skip"
            draw_text(surf, fonts["tiny"], hint,
                      (sw // 2, sh - 14), (180, 170, 190), center=True)

        # ── 淡入淡出遮罩层 ──
        fade_alpha = self._get_fade_alpha()
        if fade_alpha > 0:
            overlay = pygame.Surface((sw, sh), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, fade_alpha))
            surf.blit(overlay, (0, 0))


# --------------- UI 组件 ---------------

class MenuButton:
    def __init__(self, text: str, rect: Tuple[int, int, int, int], action: str) -> None:
        self.text = text
        self.rect = pygame.Rect(*rect)
        self.action = action

    def draw(self, surf: pygame.Surface, font: pygame.font.Font) -> None:
        mouse = pygame.mouse.get_pos()
        hover = self.rect.collidepoint(mouse)

        glow_pad = 12 if hover else 8
        glow = pygame.Surface((self.rect.w + glow_pad * 2, self.rect.h + glow_pad * 2), pygame.SRCALPHA)
        pygame.draw.rect(
            glow,
            (255, 208, 220, 96 if hover else 46),
            glow.get_rect(),
            border_radius=22,
        )
        surf.blit(glow, (self.rect.x - glow_pad, self.rect.y - glow_pad))

        panel = pygame.Surface(self.rect.size, pygame.SRCALPHA)
        panel.fill((30, 18, 32, 148 if hover else 120))
        surf.blit(panel, self.rect)

        inner = pygame.Rect(self.rect.x + 4, self.rect.y + 4, self.rect.w - 8, self.rect.h - 8)
        shine = pygame.Surface((inner.w, max(4, inner.h // 2)), pygame.SRCALPHA)
        shine.fill((255, 248, 242, 34 if hover else 22))
        surf.blit(shine, (inner.x, inner.y))

        pygame.draw.rect(surf, (248, 231, 225), self.rect, 2, border_radius=18)
        pygame.draw.rect(surf, (122, 78, 92), inner, 1, border_radius=14)

        deco_y = self.rect.centery
        pygame.draw.line(surf, (255, 214, 220), (self.rect.x + 18, deco_y), (self.rect.x + 54, deco_y), 1)
        pygame.draw.line(surf, (255, 214, 220), (self.rect.right - 54, deco_y), (self.rect.right - 18, deco_y), 1)
        pygame.draw.circle(surf, (255, 228, 231), (self.rect.x + 64, deco_y), 2)
        pygame.draw.circle(surf, (255, 228, 231), (self.rect.right - 64, deco_y), 2)

        text_color = (255, 246, 242) if hover else (247, 234, 228)
        draw_styled_text(
            surf,
            font,
            self.text,
            self.rect.center,
            text_color,
            shadow=(219, 178, 91),
            glow=(219, 178, 91) if hover else None,
            center=True,
        )

    def clicked(self, event: pygame.event.Event) -> bool:
        return event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.rect.collidepoint(event.pos)


# --------------- 游戏主控制器 ---------------


class UISoundManager:
    """UI音效管理器--音效文件缺失或 mixer 初始化失败时静默运行。"""
    def __init__(self) -> None:
        self.enabled = False
        self.click = None
        self.confirm = None
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            self.enabled = True
        except Exception:
            self.enabled = False

        if self.enabled:
            self.click = self._load_sound("ui_click.wav")
            self.confirm = self._load_sound("ui_confirm.wav")
            for snd, vol in ((self.click, 0.42), (self.confirm, 0.50)):
                if snd is not None:
                    snd.set_volume(vol)

    def _load_sound(self, name: str):
        candidates = [
            BASE_DIR / name,
            ASSET_DIR / name,
            ASSET_DIR / "audio" / name,
            ASSET_DIR / "ui" / name,
        ]
        return load_sound_candidates(candidates)

    def play_click(self) -> None:
        if self.click is not None:
            try:
                self.click.play()
            except Exception:
                pass

    def play_confirm(self) -> None:
        sound = self.confirm or self.click
        if sound is not None:
            try:
                sound.play()
            except Exception:
                pass


@dataclass
class SplashParticle:

    x: float
    y: float
    vx: float
    vy: float
    size: float
    angle: float
    angle_speed: float
    alpha: int
    sway: float
    phase: float


class StartupSplash:
    """启动画面--全屏艺术插画 + 樱花飘落 + 蔷薇粒子 + 加载进度条。"""
    def __init__(self, size: Tuple[int, int], artwork: Optional[pygame.Surface]) -> None:
        self.width, self.height = size
        self.artwork = scale_surface_cover(artwork, size) if artwork else None
        self.loading_duration_ms = 3200
        self.auto_enter_delay_ms = 1200
        self.start_ticks = pygame.time.get_ticks()
        self.ready_tick: Optional[int] = None
        self.progress = 0.0
        self.intro_fade_ms = 950
        self.cherry_particles = [self._spawn_cherry(initial=True) for _ in range(30)]
        self.rose_particles = [self._spawn_rose(initial=True) for _ in range(26)]

    def _spawn_cherry(self, initial: bool = False) -> SplashParticle:
        x = float((pygame.time.get_ticks() * 0.013 + (17 if initial else 31)) % (self.width + 40))
        y = float((self.height * 0.58) * ((x * 0.37) % 1.0)) if initial else float(-20 - ((x * 13) % 80))
        return SplashParticle(
            x=x,
            y=y,
            vx=-0.25 - ((x * 0.007) % 0.55),
            vy=0.55 + ((x * 0.009) % 0.85),
            size=6.0 + ((x * 0.017) % 6.0),
            angle=(x * 0.8) % 360,
            angle_speed=-1.0 + ((x * 0.03) % 2.0),
            alpha=int(130 + ((x * 0.11) % 70)),
            sway=0.35 + ((x * 0.005) % 0.55),
            phase=(x * 0.2) % (math.pi * 2),
        )

    def _spawn_rose(self, initial: bool = False) -> SplashParticle:
        x = float((pygame.time.get_ticks() * 0.017 + (53 if initial else 89)) % (self.width + 80))
        y_base = self.height * 0.60
        y = float(y_base + ((x * 0.43) % (self.height * 0.34))) if initial else float(y_base - 50 - ((x * 11) % 60))
        return SplashParticle(
            x=x,
            y=y,
            vx=-0.45 + ((x * 0.013) % 0.9),
            vy=0.55 + ((x * 0.019) % 0.95),
            size=7.0 + ((x * 0.021) % 8.0),
            angle=(x * 1.2) % 360,
            angle_speed=-2.0 + ((x * 0.07) % 4.0),
            alpha=int(110 + ((x * 0.09) % 85)),
            sway=0.45 + ((x * 0.006) % 0.75),
            phase=(x * 0.18) % (math.pi * 2),
        )

    def is_ready(self) -> bool:
        return self.ready_tick is not None

    def update(self) -> bool:
        ticks = pygame.time.get_ticks()
        elapsed = max(0, ticks - self.start_ticks)
        raw = clamp(elapsed / self.loading_duration_ms, 0.0, 1.0)
        self.progress = 1.0 - (1.0 - raw) ** 2
        if raw >= 1.0 and self.ready_tick is None:
            self.ready_tick = ticks

        for p in self.cherry_particles:
            p.phase += 0.035
            p.x += p.vx + math.sin(p.phase) * p.sway
            p.y += p.vy
            p.angle += p.angle_speed
            if p.y > self.height * 0.60 or p.x < -50 or p.x > self.width + 50:
                fresh = self._spawn_cherry(initial=False)
                p.x, p.y, p.vx, p.vy, p.size, p.angle, p.angle_speed, p.alpha, p.sway, p.phase = (
                    fresh.x, fresh.y, fresh.vx, fresh.vy, fresh.size, fresh.angle, fresh.angle_speed, fresh.alpha, fresh.sway, fresh.phase
                )

        for p in self.rose_particles:
            p.phase += 0.045
            p.x += p.vx + math.sin(p.phase) * p.sway
            p.y += p.vy
            p.angle += p.angle_speed
            if p.y > self.height + 40 or p.x < -60 or p.x > self.width + 60:
                fresh = self._spawn_rose(initial=False)
                p.x, p.y, p.vx, p.vy, p.size, p.angle, p.angle_speed, p.alpha, p.sway, p.phase = (
                    fresh.x, fresh.y, fresh.vx, fresh.vy, fresh.size, fresh.angle, fresh.angle_speed, fresh.alpha, fresh.sway, fresh.phase
                )

        return self.ready_tick is not None and ticks - self.ready_tick >= self.auto_enter_delay_ms

    def handle_event(self, event: pygame.event.Event) -> bool:
        if not self.is_ready():
            return False
        if event.type == pygame.KEYDOWN:
            return True
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            return True
        return False

    def _draw_cherry_particle(self, surf: pygame.Surface, particle: SplashParticle) -> None:
        w = max(10, int(particle.size * 2.3))
        h = max(8, int(particle.size * 1.5))
        petal = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.ellipse(petal, (255, 208, 226, particle.alpha), (0, 1, w - 2, h - 2))
        pygame.draw.ellipse(petal, (255, 239, 244, min(255, particle.alpha + 20)), (2, 1, max(2, w // 3), max(2, h // 2)))
        rotated = pygame.transform.rotate(petal, particle.angle)
        surf.blit(rotated, rotated.get_rect(center=(int(particle.x), int(particle.y))))

    def _draw_rose_particle(self, surf: pygame.Surface, particle: SplashParticle) -> None:
        size = int(particle.size)
        petal = pygame.Surface((size * 3, size * 3), pygame.SRCALPHA)
        cx = petal.get_width() // 2
        cy = petal.get_height() // 2
        tone = (154, 32, 52, particle.alpha)
        shade = (92, 10, 28, max(70, particle.alpha - 35))
        pts = [(cx, cy - size), (cx + size, cy - 1), (cx + size // 3, cy + size), (cx - size, cy + 1)]
        pygame.draw.polygon(petal, tone, pts)
        pygame.draw.circle(petal, shade, (cx, cy), max(2, size // 2), 1)
        rotated = pygame.transform.rotate(petal, particle.angle)
        surf.blit(rotated, rotated.get_rect(center=(int(particle.x), int(particle.y))))

    def draw(self, surf: pygame.Surface, fonts: Dict[str, pygame.font.Font]) -> None:
        if self.artwork:
            surf.blit(self.artwork, (0, 0))
        else:
            surf.fill((18, 18, 28))

        # cinematic overlays
        top_overlay = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        top_overlay.fill((10, 10, 18, 35))
        surf.blit(top_overlay, (0, 0))
        vignette = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        pygame.draw.rect(vignette, (9, 6, 14, 90), (0, self.height - 170, self.width, 170))
        surf.blit(vignette, (0, 0))

        for p in self.cherry_particles:
            self._draw_cherry_particle(surf, p)

        for p in self.rose_particles:
            self._draw_rose_particle(surf, p)

        band = pygame.Rect(0, self.height - 76, self.width, 76)
        panel = pygame.Surface(band.size, pygame.SRCALPHA)
        panel.fill((8, 8, 12, 120))
        surf.blit(panel, band)

        label = "Loading Shadow Echo..." if not self.is_ready() else "Loading complete"
        draw_styled_text(
            surf,
            fonts["small"],
            label,
            (self.width // 2, self.height - 60),
            (248, 233, 224),
            shadow=(219, 178, 91),
            glow=(255, 221, 228),
            center=True,
        )

        bar_outer = pygame.Rect(self.width // 2 - 270, self.height - 34, 540, 16)
        pygame.draw.rect(surf, (30, 20, 28), bar_outer, border_radius=9)
        glow = pygame.Surface((bar_outer.w + 16, bar_outer.h + 16), pygame.SRCALPHA)
        pygame.draw.rect(glow, (255, 199, 205, 45), glow.get_rect(), border_radius=12)
        surf.blit(glow, (bar_outer.x - 8, bar_outer.y - 8))
        inner_w = max(0, int((bar_outer.w - 4) * self.progress))
        if inner_w > 0:
            fill_rect = pygame.Rect(bar_outer.x + 2, bar_outer.y + 2, inner_w, bar_outer.h - 4)
            pygame.draw.rect(surf, (255, 214, 220), fill_rect, border_radius=8)
            highlight = pygame.Rect(fill_rect.x, fill_rect.y, min(90, fill_rect.w), fill_rect.h // 2)
            pygame.draw.rect(surf, (255, 243, 245), highlight, border_radius=6)
        pygame.draw.rect(surf, (255, 227, 214), bar_outer, 2, border_radius=9)

        draw_styled_text(
            surf,
            fonts["tiny"],
            f"{int(self.progress * 100):02d}%",
            (bar_outer.centerx, bar_outer.y - 16),
            (255, 241, 227),
            shadow=(219, 178, 91),
            center=True,
        )

        title_panel = pygame.Rect(self.width // 2 - 270, 16, 540, 46)
        panel = pygame.Surface(title_panel.size, pygame.SRCALPHA)
        panel.fill((12, 8, 14, 78))
        surf.blit(panel, title_panel)
        tick = pygame.time.get_ticks()
        pulse = 0.5 + 0.5 * math.sin(tick / 340)
        draw_styled_text(
            surf,
            fonts["small"],
            "A story of self-redemption and self-growth",
            title_panel.center,
            (255, 229, 216),
            shadow=(219, 178, 91),
            glow=(255, int(205 + 38 * pulse), int(214 + 24 * pulse)),
            center=True,
        )

        intro_elapsed = pygame.time.get_ticks() - self.start_ticks
        if intro_elapsed < self.intro_fade_ms:
            alpha = int(255 * (1.0 - intro_elapsed / self.intro_fade_ms))
            overlay = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, max(0, min(255, alpha))))
            surf.blit(overlay, (0, 0))

        if self.is_ready() and (pygame.time.get_ticks() // 400) % 2 == 0:
            draw_styled_text(
                surf,
                fonts["tiny"],
                "Press any key or click to continue",
                (self.width // 2, self.height - 12),
                (255, 228, 202),
                shadow=(219, 178, 91),
                center=True,
            )


class LevelCutscene:
    """每关前置剧情--展示背景图和分段文字，按 Esc 或点击跳过。"""

    def __init__(self, paragraphs: List[str], background_paths: List[str], screen_size: Tuple[int, int]) -> None:
        self.screen_size = screen_size
        self.paragraphs = paragraphs
        self.current_para = 0
        self.done = False
        self.bg_images: List[pygame.Surface] = []
        for p in background_paths:
            paths = resource_candidates(p, extra_dirs=LEVEL_BACKGROUND_DIRS)
            img = load_fit_image_candidates(paths, screen_size, alpha=False)
            if img is not None:
                self.bg_images.append(img)
        if not self.bg_images:
            # 回退
            self.bg_images = [pygame.Surface(screen_size)]
            self.bg_images[0].fill((13, 13, 24))
        self.bg_index = 0  # 当前使用的背景图索引
        self.cjk_font = make_cjk_font(15)
        self.cjk_font_title = make_cjk_font(18, bold=True)
        self._wrap = IntroCutscene._wrap_text  # 复用换行方法

    def advance(self) -> None:
        """推进到下一段。如果已经是最后一段，标记完成。"""
        if self.current_para + 1 < len(self.paragraphs):
            self.current_para += 1
            # 按段落比例分配背景图--确保每张图占比均匀
            total = len(self.paragraphs)
            # 使用 floor 分配：段落0~x用图0，x+1~y用图1，以此类推
            target = int(self.current_para / total * len(self.bg_images))
            self.bg_index = min(target, len(self.bg_images) - 1)
        else:
            self.done = True

    def skip(self) -> None:
        self.done = True

    def is_done(self) -> bool:
        return self.done

    def draw(self, surf: pygame.Surface) -> None:
        sw, sh = self.screen_size

        # ── 背景图 ──
        bg = self.bg_images[self.bg_index]
        surf.blit(bg, (0, 0))

        # ── 底部渐变遮罩 ──
        gradient_height = int(sh * 0.36)
        gradient = pygame.Surface((sw, gradient_height), pygame.SRCALPHA)
        for y in range(gradient_height):
            alpha = int(200 * (y / gradient_height) ** 1.6)
            pygame.draw.line(gradient, (4, 4, 12, alpha), (0, y), (sw, y))
        surf.blit(gradient, (0, sh - gradient_height))

        # ── 当前段落文字 ──
        text = self.paragraphs[self.current_para]
        max_text_width = sw - 80
        wrapped = self._wrap(self, text, self.cjk_font, max_text_width)
        line_height = self.cjk_font.get_linesize()
        panel_padding = 18
        panel_height = len(wrapped) * line_height + panel_padding * 2
        panel_height = min(panel_height, int(sh * 0.34))

        panel_rect = pygame.Rect(
            (sw - max_text_width - 60) // 2,
            sh - panel_height - 22,
            max_text_width + 60,
            panel_height,
        )

        panel_surf = pygame.Surface(panel_rect.size, pygame.SRCALPHA)
        panel_surf.fill((10, 8, 18, 178))
        surf.blit(panel_surf, panel_rect)
        pygame.draw.rect(surf, (92, 80, 110), panel_rect, 1, border_radius=14)

        # 逐行渲染；超出面板时截断并显示省略号，避免长剧情文字叠到屏幕底部。
        visible_lines = max(1, (panel_height - panel_padding * 2) // line_height)
        text_y = panel_rect.y + panel_padding
        for line_text in wrapped[:visible_lines]:
            if line_text == "":
                text_y += line_height
                continue
            img = self.cjk_font.render(line_text, True, (235, 241, 255))
            surf.blit(img, (panel_rect.x + 30, text_y))
            text_y += line_height

        if len(wrapped) > visible_lines:
            ellipsis_img = self.cjk_font.render("……", True, (160, 150, 170))
            surf.blit(ellipsis_img, ellipsis_img.get_rect(center=(panel_rect.centerx, panel_rect.bottom - 16)))

        # ── 底部提示 ──
        hint = "Click or press Space/Enter to continue | Esc to skip"
        hint_font = make_cjk_font(12)
        hint_img = hint_font.render(hint, True, (160, 160, 180))
        hint_rect = hint_img.get_rect(center=(sw // 2, sh - 12))
        surf.blit(hint_img, hint_rect)


# ═══════════════════════════════════════════════════════════
class Game:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption(TITLE)
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.fonts = {
            # 常规 UI 也使用 CJK 字体，避免结算/提示中的中文变成方块或乱码。
            "title": make_cjk_font(56, bold=True),
            "big": make_cjk_font(36, bold=True),
            "medium": make_cjk_font(28),
            "small": make_cjk_font(20),
            "tiny": make_cjk_font(16),
            # 艺术衬线字体--用于菜单和标题
            "title_art": make_art_font(64, bold=True),
            "menu_art": make_art_font(30, bold=True),
            "small_art": make_art_font(21, italic=True),
        }

        self.assets = {
            "player": load_image("player.png", PLAYER_SIZE),
            "ghost": load_image("ghost.png", PLAYER_SIZE),
            "monster": load_image("monster.png", (38, 36)),
            "platform": load_image("platform.png"),
            "door": load_image("door.png", (40, 120)),
            "plate": load_image("plate.png", (75, 12)),
            "button": load_image("button.png", (42, 24)),
            "background": load_image("background.png", (WIDTH, HEIGHT), alpha=False),
            "theme_backgrounds": {
                "spring_castle": load_cover_image_candidates([
                    ASSET_DIR / "level1_bg.png",
                    BASE_DIR / "level1_bg.png",
                ], (WIDTH, HEIGHT), alpha=False),
                "blood_moon_ruins": load_cover_image_candidates([
                    ASSET_DIR / "level2_bg.png",
                    BASE_DIR / "level2_bg.png",
                ], (WIDTH, HEIGHT), alpha=False),
            },
        }

        self.models = {
            "lumina": AnimatedModel("lumina", MODEL_DRAW_SIZE),
            "noctis": AnimatedModel("noctis", MODEL_DRAW_SIZE),
        }
        self.effects = EffectTextureAtlas()
        self.sounds = UISoundManager()

        startup_candidates = [
            BASE_DIR / "startup_splash.png",
            BASE_DIR / "startup_screen.png",
            ASSET_DIR / "startup_splash.png",
            ASSET_DIR / "ui" / "startup_splash.png",
        ]
        self.assets["startup_splash"] = load_image_candidates(startup_candidates, alpha=False)
        self.splash = StartupSplash((WIDTH, HEIGHT), self.assets["startup_splash"])
        self.intro = IntroCutscene(CUTSCENE_SLIDES, (WIDTH, HEIGHT))

        self.state = "splash"
        self.transition_active = False
        self.transition_started = 0
        self.transition_duration = 700
        self.transition_switched = False
        self.transition_callback = None
        self.level_index = 0
        self.level = Level(LEVELS[self.level_index])
        self.player = Player(self.level.spawn)
        self.camera = Camera()

        self.ghosts: List[Ghost] = []
        self.recording: List[FrameState] = []
        self.frame_in_round = 0
        self.round_number = 1
        self.message = f"Plan each {ROUND_SECONDS}-second round. Saved shadows replay your past actions."
        self.message_timer = 240

        self.show_ghost_attacks = True
        self.shake_enabled = True
        self.running = True

        # 角色系统初始化
        self.available_roles: List[str] = list(ROLES)
        self.used_roles: List[str] = []
        self.player_role: str = ROLE_WARRIOR
        self.choosing_role = True
        self.final_round = False
        # 前置剧情 & 背景系统
        self.level_cutscene_seen: set = set()
        self.show_guide = False
        self.level_cutscene: Optional[LevelCutscene] = None
        self.level_backgrounds: List[pygame.Surface] = []
        self.current_bg_index: int = 0
        self._update_player_for_role()

        self.menu_buttons = [
            MenuButton("Start Game", (WIDTH // 2 - 160, 254, 320, 58), "start"),
            MenuButton("Level Select", (WIDTH // 2 - 160, 324, 320, 58), "levels"),
            MenuButton("Settings", (WIDTH // 2 - 160, 394, 320, 58), "settings"),
            MenuButton("Quit", (WIDTH // 2 - 160, 464, 320, 58), "quit"),
        ]

    def begin_transition(self, callback, duration: int = 780) -> None:
        """启动渐变过渡动画--duration 毫秒内淡入淡出，中点执行 callback。"""
        if self.transition_active:
            return
        self.transition_active = True
        self.transition_started = pygame.time.get_ticks()
        self.transition_duration = max(240, duration)
        self.transition_switched = False
        self.transition_callback = callback

    def update_transition(self) -> None:
        if not self.transition_active:
            return
        elapsed = pygame.time.get_ticks() - self.transition_started
        half = self.transition_duration / 2
        if elapsed >= half and not self.transition_switched:
            self.transition_switched = True
            if self.transition_callback is not None:
                self.transition_callback()
        if elapsed >= self.transition_duration:
            self.transition_active = False
            self.transition_callback = None

    def draw_transition_overlay(self) -> None:
        if not self.transition_active:
            return
        elapsed = pygame.time.get_ticks() - self.transition_started
        half = self.transition_duration / 2
        if elapsed <= half:
            alpha = int(255 * (elapsed / half))
        else:
            alpha = int(255 * max(0.0, 1.0 - ((elapsed - half) / half)))
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, max(0, min(255, alpha))))
        self.screen.blit(overlay, (0, 0))

    def transition_to_state(self, next_state: str, duration: int = 780, sound: str = "click") -> None:
        if sound == "confirm":
            self.sounds.play_confirm()
        else:
            self.sounds.play_click()
        self.begin_transition(lambda: setattr(self, "state", next_state), duration)

    def transition_to_level(self, index: int, duration: int = 820) -> None:
        self.sounds.play_confirm()
        self.begin_transition(lambda: self.load_level(index), duration)

    def get_current_model_key(self) -> str:
        """返回当前关卡的角色模型键--奇数关 Lumina，偶数关 Noctis。"""
        if self.level_index % 2 == 0:
            return "lumina"
        return "noctis"

    def get_current_model(self) -> Optional[AnimatedModel]:
        return self.models.get(self.get_current_model_key())

    def load_level(self, index: int) -> None:
        """加载指定关卡--重置全部状态、解析数据、初始化角色池。"""
        self.level_index = index
        self.level = Level(LEVELS[self.level_index])
        self.player = Player(self.level.spawn)
        self.ghosts = []
        self.recording = []
        self.frame_in_round = 0
        self.round_number = 1
        self.available_roles = list(ROLES)
        self.used_roles = []
        self.player_role = ROLE_WARRIOR
        self.choosing_role = True
        self.final_round = False
        self._update_player_for_role()
        self.level.reset_dynamic()
        self.camera = Camera()
        # 加载本关背景图
        self._load_level_backgrounds(index)
        self.current_bg_index = 0
        # 如果本关剧情还没看过，先播放剧情
        if index not in self.level_cutscene_seen:
            self.level_cutscene = LevelCutscene(
                LEVEL_CUTSCENES[index] if index < len(LEVEL_CUTSCENES) else ["进入关卡..."],
                LEVEL_BACKGROUND_FILES[index] if index < len(LEVEL_BACKGROUND_FILES) else [],
                (WIDTH, HEIGHT),
            )
            self.state = "level_cutscene"
        else:
            self.message = self.level.tip
            self.message_timer = 300
            self.state = "playing"

    def _load_level_backgrounds(self, index: int) -> None:
        """从 LEVEL_BACKGROUND_FILES 加载本关所有背景图。"""
        self.level_backgrounds = []
        self.current_bg_index = 0
        if index < len(LEVEL_BACKGROUND_FILES):
            for fname in LEVEL_BACKGROUND_FILES[index]:
                paths = resource_candidates(fname, extra_dirs=LEVEL_BACKGROUND_DIRS)
                img = load_cover_image_candidates(paths, (WIDTH, HEIGHT), alpha=False)
                if img is not None:
                    self.level_backgrounds.append(img)
        # 如果没有背景图，用 default
        if not self.level_backgrounds:
            self.level_backgrounds = [pygame.Surface((WIDTH, HEIGHT))]
            self.level_backgrounds[0].fill((13, 13, 24))

    def _update_player_for_role(self) -> None:
        """用当前选中角色重建 Player，保持位置不变。"""
        old_rect = self.player.rect if hasattr(self, 'player') and self.player else None
        self.player = Player(self.level.spawn, role=self.player_role)
        if old_rect is not None:
            self.player.rect.topleft = old_rect.topleft
            self.player.x = float(old_rect.x)
            self.player.y = float(old_rect.y)

    def select_role(self, role: str) -> bool:
        """为当前回合选择角色--从可用池移除，标记已用。返回 True 表示成功。"""
        if role not in self.available_roles:
            return False
        self.player_role = role
        self.available_roles.remove(role)
        self.used_roles.append(role)
        self.choosing_role = False
        self._update_player_for_role()
        if self.final_round:
            self.message = f"Role: {role.title()}. FINAL ROUND -- Reach the exit!"
        else:
            self.message = f"Role: {role.title()}. Round {self.round_number} -- Record your actions."
        self.message_timer = 120
        return True

    def enter_final_round(self) -> None:
        """进入最终回合--不再录制新影子，所有角色重新可用。"""
        self.final_round = True
        self.available_roles = list(ROLES)
        self.used_roles = []  # reset so all role cards show as available in UI
        self.choosing_role = True
        self.frame_in_round = 0  # restart ghost replay from frame 0
        self.message = "Final round! Pick your role and reach the exit."
        self.message_timer = 180

    def start_round(self, save_recording: bool) -> None:
        """开始新回合--save_recording=True时保存录制为影子，否则丢弃。"""
        # 最终回合不保存、不重置--只让玩家重试
        if self.final_round:
            self.player.reset(self.level.spawn)
            self.frame_in_round = 0
            self.message = "Retry! Reach the exit."
            self.message_timer = 120
            return

        if save_recording and self.recording:
            if len(self.ghosts) < MAX_SHADOWS:
                frames = list(self.recording[:ROUND_FRAMES])
                ghost_role = self.player_role  # use the role that was being played
                self.ghosts.append(Ghost(frames, len(self.ghosts) + 1, role=ghost_role))
                self.message = f"Shadow {len(self.ghosts)} ({ghost_role.title()}) saved."
            else:
                self.message = "Shadow limit reached. Round restarted without saving."
        else:
            # 录制失败（死亡/取消）--退还当前角色
            if self.player_role in self.used_roles:
                self.used_roles.remove(self.player_role)
            self.message = "Round restarted. Current recording discarded."

        self.message_timer = 180
        self.recording = []
        self.frame_in_round = 0
        # 重新开放角色选择
        self.available_roles = [r for r in ROLES if r not in self.used_roles]
        # 有影子记录时始终显示角色选择（让玩家可以按N进入最终回合）
        self.choosing_role = True
        self.round_number += 1
        self.level.reset_dynamic()
        for item in self.level.items:
            item.reset()
        for box in self.level.pushable_boxes:
            box.reset()
        for ip in self.level.item_pedestals:
            ip.reset()
        self.player.reset(self.level.spawn)
        self.level.reset_dynamic()
        for ghost in self.ghosts:
            ghost.update(0)

    def restart_round(self) -> None:
        # 退还当前角色到可用池，让玩家可以用同一角色重试
        if self.player_role in self.used_roles:
            self.used_roles.remove(self.player_role)
        self.start_round(save_recording=False)

    def full_reset(self) -> None:
        """完全重置当前关卡--清除所有影子、录制、物品、箱子，回到第1回合。"""
        self.ghosts.clear()
        self.recording = []
        self.frame_in_round = 0
        self.round_number = 1
        self.available_roles = list(ROLES)
        self.used_roles = []
        self.player_role = ROLE_WARRIOR
        self.choosing_role = True
        self.final_round = False
        self.player.reset(self.level.spawn)
        self.player.role = ROLE_WARRIOR
        self.player.air_jump_used = False
        self.player._jump_prev = False
        self.level.reset_dynamic()
        # 额外重置物品和箱子（它们通常跨回合持久化）
        for item in self.level.items:
            item.reset()
        for box in self.level.pushable_boxes:
            box.reset()
        for ip in self.level.item_pedestals:
            ip.reset()
        for ghost in self.ghosts:
            ghost.update(0)
        self.message = "Level fully reset. Start fresh."
        self.message_timer = 180

    def clear_shadows(self) -> None:
        self.full_reset()

    def attack_hits(self, actors: List[ActorView]) -> None:
        """遍历怪物，检查所有角色（玩家+影子）的攻击框是否命中。"""
        for monster in self.level.monsters:
            if not monster.alive:
                continue
            for actor in actors:
                if actor.attacking and actor.attack_rect.colliderect(monster.rect):
                    monster.take_damage(1)
                    if actor.is_player:
                        self.camera.shake = 4
                    break

    def update_playing(self, attack_pressed: bool, interact_pressed: bool) -> None:
        """每帧更新--跳过角色选择中、更新影子回放、更新玩家物理、处理触发器/怪物/危险区/录制。"""
        # 角色选择中跳过游戏逻辑
        if self.choosing_role:
            return

        for ghost in self.ghosts:
            ghost.update(self.frame_in_round)

        solids = self.level.solid_rects()

        keys = pygame.key.get_pressed()
        self.player.update(keys, attack_pressed, interact_pressed, solids, self.level.moving_platforms)

        actors = [self.player.view()] + [ghost.view() for ghost in self.ghosts]

        # 物品拾取/丢弃--按E键切换携带状态
        if interact_pressed:
            carrying = next((it for it in self.level.items if it.carrier is self.player), None)
            if carrying:
                carrying.drop()
            else:
                for it in self.level.items:
                    if it.on_ground and self.player.rect.colliderect(it.rect.inflate(24, 24)):
                        it.pickup(self.player)
                        break

        # 更新可推箱子
        for box in self.level.pushable_boxes:
            box.update(actors, solids)

        self.level.update_triggers_and_doors(actors)

        self.attack_hits(actors)
        solids_for_monsters = [p for p in self.level.platforms] + [d.rect for d in self.level.doors if not d.open] + [b.rect for b in self.level.pushable_boxes]
        for monster in self.level.monsters:
            killed = monster.update(self.player.rect, solids_for_monsters)
            if killed:
                self.player.dead = True

        # 危险区域检测--非免疫角色接触即死
        for hazard in self.level.hazards:
            if hazard.kills(self.player):
                self.player.dead = True
                break

        # 抵达出口--关卡完成或全部通关
        if self.player.rect.colliderect(self.level.exit_rect):
            if self.level_index + 1 < len(LEVELS):
                self.state = "level_complete"
                self.message = "Level complete! Press N for next level."
            else:
                self.state = "game_complete"
                self.message = "You cleared all prototype levels!"
            self.message_timer = 9999
            return

        # 玩家死亡--最终回合重置位置，其他回合丢弃当前录制
        if self.player.dead:
            self.camera.shake = 12
            if self.final_round:
                # 最终回合死亡--重置位置和影子时间线
                self.player.reset(self.level.spawn)
                self.frame_in_round = 0
                self.camera.shake = 8
            else:
                self.start_round(save_recording=False)
            return

        if not self.final_round:
            self.recording.append(self.player.as_frame())
        self.frame_in_round += 1
        if not self.final_round and self.frame_in_round >= ROUND_FRAMES:
            self.start_round(save_recording=True)
            return

        self.camera.update(self.player.rect, self.level.width, self.shake_enabled)
        if self.message_timer > 0:
            self.message_timer -= 1

    # 角色展示信息--名称、能力描述、主题色
    ROLE_DISPLAY = {
        ROLE_WARRIOR: ("⚔ Warrior", "Attack & kill  |  Immune to fire  |  Push heavy crates", (255, 180, 120)),
        ROLE_SCOUT:  ("🏹 Scout", "Double jump  |  Immune to water", (120, 220, 255)),
        ROLE_ENGINEER: ("🔧 Engineer", "Extended interact  |  Console access  |  Immune to void", (120, 255, 180)),
    }

    def draw_role_select(self) -> None:
        """绘制角色选择界面--三张卡片，已用角色灰色锁定。"""
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((8, 6, 16, 190))
        self.screen.blit(overlay, (0, 0))

        if self.final_round:
            draw_styled_text(
                self.screen, self.fonts["big"], "FINAL ROUND",
                (WIDTH // 2, 130), (255, 220, 100), shadow=(219, 150, 40), center=True,
            )
            draw_text(self.screen, self.fonts["small"],
                      f"Pick your role and reach the exit!  Shadows: {len(self.ghosts)}/{MAX_SHADOWS}",
                      (WIDTH // 2, 170), (255, 210, 150), center=True)
        else:
            draw_styled_text(
                self.screen, self.fonts["big"], "Choose Your Role",
                (WIDTH // 2, 130), (255, 238, 224), shadow=(219, 178, 91), center=True,
            )
            draw_text(self.screen, self.fonts["small"],
                      f"Shadow {len(self.ghosts) + 1} of {MAX_SHADOWS}  |  Round {self.round_number}",
                      (WIDTH // 2, 170), (210, 200, 220), center=True)

        all_used = len(self.available_roles) == 0
        if all_used:
            draw_text(self.screen, self.fonts["medium"],
                      "All roles used!  Press  N  to enter the FINAL ROUND",
                      (WIDTH // 2, 200), (255, 220, 100), center=True)

        mouse = pygame.mouse.get_pos()
        tick = pygame.time.get_ticks()
        for i, role in enumerate(ROLES):
            x = WIDTH // 2 - 240 + i * 170
            y = 240
            w, h = 150, 200
            rect = pygame.Rect(x, y, w, h)
            used = role in self.used_roles
            hover = rect.collidepoint(mouse) and not used

            # 卡片光晕--hover时更亮
            glow = pygame.Surface((w + 20, h + 20), pygame.SRCALPHA)
            card_color = self.ROLE_DISPLAY[role][2]
            glow_alpha = 55 if hover else 25
            pygame.draw.rect(glow, (*card_color, glow_alpha), glow.get_rect(), border_radius=18)
            self.screen.blit(glow, (x - 10, y - 10))

            # 卡片本体--已用角色半透明
            alpha = 185 if not used else 80
            panel = pygame.Surface((w, h), pygame.SRCALPHA)
            panel.fill((20, 14, 28, alpha))
            self.screen.blit(panel, rect)
            border_color = card_color if not used else (60, 60, 70)
            pygame.draw.rect(self.screen, border_color, rect, 2, border_radius=14)

            # 角色名称
            name_color = card_color if not used else (100, 100, 110)
            draw_text(self.screen, self.fonts["medium"], self.ROLE_DISPLAY[role][0],
                      (rect.centerx, rect.y + 35), name_color, center=True)

            # 能力描述
            desc_lines = self.ROLE_DISPLAY[role][1].split("  |  ")
            for j, line in enumerate(desc_lines):
                line_color = (180, 200, 220) if not used else (80, 80, 90)
                draw_text(self.screen, self.fonts["tiny"], line,
                          (rect.centerx, rect.y + 80 + j * 22), line_color, center=True)

            # 按键提示--已用的显示 USED
            key_label = f"Press {i + 1}" if not used else "USED"
            key_color = (255, 220, 180) if not used else (100, 80, 60)
            draw_text(self.screen, self.fonts["small"], key_label,
                      (rect.centerx, rect.bottom - 28), key_color, center=True)

            # hover 时边框脉冲动画
            if hover:
                pulse = int(math.sin(tick / 300) * 15)
                pygame.draw.rect(self.screen, (*card_color, 160 + pulse), rect, 3, border_radius=14)

        # 底部操作提示
        draw_text(self.screen, self.fonts["small"],
                  "1/2/3 pick role  |  N final round  |  C undo shadow  |  R reset level  |  T end recording  |  = skip level",
                  (WIDTH // 2, HEIGHT - 40), (190, 185, 200), center=True)

    def handle_role_select_event(self, event: pygame.event.Event) -> None:
        """处理角色选择输入--数字键1/2/3、鼠标点击、N进最终回合、R重置。"""
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_1:
                self.select_role(ROLES[0])
            elif event.key == pygame.K_2:
                self.select_role(ROLES[1])
            elif event.key == pygame.K_3:
                self.select_role(ROLES[2])
            elif event.key == pygame.K_n:
                # 进入最终回合--用已录制的影子和玩家所选角色尝试通关
                self.enter_final_round()
            elif event.key == pygame.K_c:
                # 删除最近录制的影子
                self.sounds.play_click()
                if self.ghosts:
                    removed = self.ghosts.pop()
                    if removed.role in self.used_roles:
                        self.used_roles.remove(removed.role)
                    self.available_roles = [r for r in ROLES if r not in self.used_roles]
                    # 重置物品、箱子、祭坛回原位
                    for item in self.level.items:
                        item.reset()
                    for box in self.level.pushable_boxes:
                        box.reset()
                    for ip in self.level.item_pedestals:
                        ip.reset()
                    # 额外强制清除祭坛上的吸附物品
                    for ip in self.level.item_pedestals:
                        ip._snap_item = None
                    self.message = f"Shadow {removed.role.title()} undone."
                    self.message_timer = 120
                else:
                    self.message = "No shadow to undo."
                    self.message_timer = 90
            elif event.key == pygame.K_r:
                self.sounds.play_click()
                self.full_reset()
            elif event.key == pygame.K_EQUALS:
                self.sounds.play_click()
                if self.level_index + 1 < len(LEVELS):
                    self.transition_to_level(self.level_index + 1, duration=620)
                else:
                    self.state = "game_complete"
            elif event.key in (pygame.K_ESCAPE, pygame.K_p):
                self.sounds.play_click()
                self.state = "paused"
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mouse = pygame.mouse.get_pos()
            for i, role in enumerate(ROLES):
                x = WIDTH // 2 - 240 + i * 170
                rect = pygame.Rect(x, 240, 150, 200)
                if rect.collidepoint(mouse) and role not in self.used_roles:
                    self.select_role(role)
                    break

    def draw_hud(self) -> None:
        # 左上角信息面板--时间、角色、回合、影子数量、关卡编号
        remaining = max(0, ROUND_SECONDS - self.frame_in_round / FPS)
        panel = pygame.Rect(14, 12, 480, 128)
        draw_panel(self.screen, panel, 170)

        if self.final_round:
            draw_text(self.screen, self.fonts["small"], "*** FINAL ROUND -- Reach the exit! ***", (30, 25), (255, 220, 100))
        else:
            draw_text(self.screen, self.fonts["small"], f"Time: {remaining:04.1f}s / {ROUND_SECONDS:.1f}s", (30, 25), (245, 248, 255))

        # 第二行：关卡编号 + 关卡名
        level_display = f"Level {self.level_index + 1}: {self.level.name}"
        draw_text(self.screen, self.fonts["tiny"], level_display, (30, 44), (148, 210, 255))

        role_color = self.ROLE_DISPLAY.get(self.player_role, ("?", "?", (200, 200, 200)))[2]
        draw_text(self.screen, self.fonts["small"], f"Role: {self.player_role.title()}    Round: {self.round_number}    Shadows: {len(self.ghosts)}/{MAX_SHADOWS}", (30, 62), role_color)
        draw_text(self.screen, self.fonts["tiny"], "A/D move  Space jump  Mouse/J attack  E interact  N final round  R reset  Esc pause", (30, 86), (197, 207, 229))
        if self.player.role == ROLE_SCOUT and not self.player.grounded and not self.player.air_jump_used:
            draw_text(self.screen, self.fonts["tiny"], "🔹 Double jump ready (Space)", (30, 101), (160, 220, 255))
        draw_text(self.screen, self.fonts["tiny"], "C cancel/undo  |  T end recording  |  = skip level", (30, 115), (197, 207, 229))

        if not self.final_round:
            # 右侧录制进度条
            bar = pygame.Rect(WIDTH - 340, 25, 300, 16)
            pygame.draw.rect(self.screen, (31, 42, 64), bar, border_radius=8)
            fill = pygame.Rect(bar.x, bar.y, int(bar.w * (self.frame_in_round / ROUND_FRAMES)), bar.h)
            pygame.draw.rect(self.screen, (105, 223, 255), fill, border_radius=8)
            pygame.draw.rect(self.screen, (148, 170, 210), bar, 2, border_radius=8)
            draw_text(self.screen, self.fonts["tiny"], "recording", (bar.x, bar.y + 22), (202, 213, 232))

        if self.message_timer > 0 or self.state in {"level_complete", "game_complete"}:
            msg_rect = pygame.Rect(WIDTH // 2 - 330, HEIGHT - 60, 660, 40)
            draw_panel(self.screen, msg_rect, 165)
            draw_text(self.screen, self.fonts["small"], self.message, msg_rect.center, (255, 236, 148), center=True)

    def draw_world(self) -> None:
        # 背景图：根据当前已成功录制的影子数循环切换
        if self.level_backgrounds:
            bg_idx = len(self.ghosts) % len(self.level_backgrounds)
            self.screen.blit(self.level_backgrounds[bg_idx], (0, 0))
        else:
            self.screen.fill((13, 13, 24))
        self.level.draw(self.screen, self.camera, self.fonts, self.assets, skip_background=True)

        current_model = self.get_current_model()
        current_theme = self.get_current_model_key()

        for ghost in self.ghosts:
            ghost.draw(
                self.screen,
                self.camera,
                self.fonts["tiny"],
                self.show_ghost_attacks,
                current_model,
                current_theme,
                self.effects,
            )

        for monster in self.level.monsters:
            monster.draw(self.screen, self.camera, self.fonts["tiny"], self.level.theme)

        self.player.draw(
            self.screen,
            self.camera,
            self.fonts["tiny"],
            self.show_ghost_attacks,
            self.assets,
            current_model,
            current_theme,
            self.effects,
        )

        self.draw_hud()

    def update_splash(self) -> None:
        if self.splash.update() and not self.transition_active:
            self.transition_to_state("intro", duration=900, sound="confirm")

    def draw_splash(self) -> None:
        self.splash.draw(self.screen, self.fonts)

    def draw_intro(self) -> None:
        self.intro.draw(self.screen, self.fonts)

    def handle_splash_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.running = False
            return
        if self.splash.handle_event(event) and not self.transition_active:
            self.transition_to_state("intro", duration=900, sound="confirm")

    def handle_intro_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self.running = False
            return
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.sounds.play_click()
                self.intro.skip_all()
                self.transition_to_state("menu", duration=700, sound="confirm")
                return
            # 其他任意键推进内容
            self.sounds.play_click()
            if not self.intro.next_slide():
                self.transition_to_state("menu", duration=700, sound="confirm")
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.sounds.play_click()
            if not self.intro.next_slide():
                self.transition_to_state("menu", duration=700, sound="confirm")

    def draw_title_shimmer(
        self,
        text: str,
        pos: Tuple[int, int],
        font: pygame.font.Font,
        color: Color = (249, 233, 225),
        shadow: Color = (219, 178, 91),
    ) -> None:
        """绘制艺术字标题--衬线字体 + 金色微光闪烁。"""
        title_font = self.fonts.get("title_art", font) if hasattr(self, "fonts") else font
        if text == "Shadow Echo":
            draw_art_title(self.screen, title_font, text, pos, color=(255, 238, 224), gold=shadow, spacing=4)
        else:
            draw_styled_text(self.screen, title_font, text, pos, color, shadow=shadow, center=True)

        # 小幅金色星点闪烁--两条十字线
        tick = pygame.time.get_ticks()
        for i in range(2):
            phase = tick / 760 + i * 3.2
            x = pos[0] + int(math.sin(phase) * (150 + i * 42))
            y = pos[1] - 4 + int(math.cos(phase * 1.1) * 14)
            glint_alpha = int(42 + 42 * (0.5 + 0.5 * math.sin(phase * 2.0)))
            star = pygame.Surface((14, 14), pygame.SRCALPHA)
            pygame.draw.line(star, (226, 187, 88, glint_alpha), (7, 2), (7, 12), 1)
            pygame.draw.line(star, (226, 187, 88, glint_alpha), (2, 7), (12, 7), 1)
            self.screen.blit(star, (x - 7, y - 7))

    def draw_ui_background(self, title: str = "", subtitle: str = "", show_title: bool = True) -> None:
        bg = self.assets.get("startup_splash")
        if bg:
            if bg.get_size() != (WIDTH, HEIGHT):
                bg = scale_surface_cover(bg, (WIDTH, HEIGHT))
            self.screen.blit(bg, (0, 0))
        else:
            self.screen.fill((13, 18, 31))

        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((9, 7, 14, 128))
        self.screen.blit(overlay, (0, 0))

        top_fade = pygame.Surface((WIDTH, 170), pygame.SRCALPHA)
        top_fade.fill((12, 8, 14, 82))
        self.screen.blit(top_fade, (0, 0))
        bottom_fade = pygame.Surface((WIDTH, 150), pygame.SRCALPHA)
        bottom_fade.fill((12, 8, 14, 90))
        self.screen.blit(bottom_fade, (0, HEIGHT - 150))

        self.draw_ambient_menu_particles()

        halo = pygame.Surface((520, 210), pygame.SRCALPHA)
        pygame.draw.ellipse(halo, (255, 226, 214, 48), halo.get_rect())
        self.screen.blit(halo, (WIDTH // 2 - 260, 26))

        if show_title and title:
            self.draw_title_shimmer(title, (WIDTH // 2, 90), self.fonts["title"])
            deco_y = 124
            pygame.draw.line(self.screen, (255, 221, 216), (WIDTH // 2 - 210, deco_y), (WIDTH // 2 - 60, deco_y), 1)
            pygame.draw.line(self.screen, (255, 221, 216), (WIDTH // 2 + 60, deco_y), (WIDTH // 2 + 210, deco_y), 1)
            pygame.draw.circle(self.screen, (255, 233, 224), (WIDTH // 2 - 48, deco_y), 2)
            pygame.draw.circle(self.screen, (255, 233, 224), (WIDTH // 2 + 48, deco_y), 2)
        if show_title and subtitle:
            draw_styled_text(
                self.screen,
                self.fonts["small"],
                subtitle,
                (WIDTH // 2, 145),
                (252, 227, 204),
                shadow=(219, 178, 91),
                center=True,
            )

    def draw_ambient_menu_particles(self) -> None:
        tick = pygame.time.get_ticks()

        # upper cherry blossoms
        for i in range(18):
            x = (i * 83 + tick * 0.11) % (WIDTH + 80) - 40
            y = 22 + ((i * 41 + tick * 0.06) % 230)
            angle = (tick * 0.09 + i * 23) % 360
            wobble = math.sin(tick * 0.003 + i) * 16
            self._draw_menu_petal((x + wobble, y), 8 + (i % 5), angle, upper=True)

        # lower rose fragments
        for i in range(14):
            x = (i * 101 + tick * 0.08) % (WIDTH + 110) - 55
            y = HEIGHT * 0.63 + ((i * 29 + tick * 0.045) % 180)
            angle = (tick * 0.12 + i * 31) % 360
            wobble = math.sin(tick * 0.0025 + i * 0.7) * 12
            self._draw_menu_petal((x + wobble, y), 9 + (i % 4), angle, upper=False)

    def _draw_menu_petal(self, center: Tuple[float, float], size: float, angle: float, upper: bool = True) -> None:
        w = max(10, int(size * 2.2))
        h = max(8, int(size * 1.5))
        surf = pygame.Surface((w * 2, h * 2), pygame.SRCALPHA)
        if upper:
            pygame.draw.ellipse(surf, (255, 214, 228, 168), (w // 2, h // 2, w, h))
            pygame.draw.ellipse(surf, (255, 241, 244, 142), (w // 2 + 2, h // 2 + 1, max(3, w // 3), max(3, h // 2)))
        else:
            pts = [(w, h // 2), (w + w // 2, h), (w, h + h // 2), (w // 2, h)]
            pygame.draw.polygon(surf, (150, 28, 46, 154), pts)
            pygame.draw.circle(surf, (89, 10, 24, 132), (w, h), max(2, h // 4), 1)
        rotated = pygame.transform.rotate(surf, angle)
        self.screen.blit(rotated, rotated.get_rect(center=(int(center[0]), int(center[1]))))

    def draw_menu(self) -> None:
        self.draw_ui_background(
            "Shadow Echo",
            "",
            show_title=True,
        )

        menu_frame = pygame.Rect(WIDTH // 2 - 210, 218, 420, 322)
        frame_glow = pygame.Surface((menu_frame.w + 20, menu_frame.h + 20), pygame.SRCALPHA)
        pygame.draw.rect(frame_glow, (255, 216, 224, 38), frame_glow.get_rect(), border_radius=24)
        self.screen.blit(frame_glow, (menu_frame.x - 10, menu_frame.y - 10))
        draw_panel(self.screen, menu_frame, 104)
        pygame.draw.rect(self.screen, (247, 230, 224), menu_frame, 1, border_radius=22)

        draw_styled_text(
            self.screen,
            self.fonts.get("small_art", self.fonts["small"]),
            "Record · Replay · Redeem",
            (menu_frame.centerx, menu_frame.y + 22),
            (246, 224, 201),
            shadow=(219, 178, 91),
            center=True,
        )

        for b in self.menu_buttons:
            b.draw(self.screen, self.fonts.get("menu_art", self.fonts["medium"]))


    def draw_level_select(self) -> None:
        self.draw_ui_background("Select Level", "Choose a stage to enter the echo", show_title=True)
        for i, data in enumerate(LEVELS):
            rect = pygame.Rect(WIDTH // 2 - 310, 150 + i * 62, 620, 52)
            hover = rect.collidepoint(pygame.mouse.get_pos())

            glow = pygame.Surface((rect.w + 16, rect.h + 16), pygame.SRCALPHA)
            pygame.draw.rect(glow, (255, 209, 214, 60 if hover else 30), glow.get_rect(), border_radius=18)
            self.screen.blit(glow, (rect.x - 8, rect.y - 8))

            panel = pygame.Surface(rect.size, pygame.SRCALPHA)
            panel.fill((22, 16, 24, 148 if hover else 120))
            self.screen.blit(panel, rect)

            pygame.draw.rect(self.screen, (247, 230, 224), rect, 2, border_radius=16)
            pygame.draw.rect(self.screen, (92, 58, 70), rect, 1, border_radius=16)

            draw_styled_text(self.screen, self.fonts["medium"], f"{i + 1}. {data['name']}", (rect.x + 24, rect.y + 14), (250, 243, 237), shadow=(219, 178, 91))
            # 自动截断显示关卡简介（卡片宽620-24=596px，预留边距）
            tip_text = data["tip"]
            tip_font = self.fonts["small"]
            tip_rect = tip_font.render(tip_text, True, (0,0,0)).get_rect()
            max_w = rect.w - 48
            if tip_rect.w > max_w:
                while tip_font.render(tip_text + "...", True, (0,0,0)).get_rect().w > max_w and len(tip_text) > 5:
                    tip_text = tip_text[:-1]
                tip_text += "..."
            draw_text(self.screen, tip_font, tip_text, (rect.x + 24, rect.y + 28), (227, 211, 208))

        bottom = pygame.Rect(WIDTH // 2 - 180, HEIGHT - 62, 360, 30)
        draw_panel(self.screen, bottom, 104)
        draw_text(self.screen, self.fonts["small"], "Press Esc to return", bottom.center, (238, 223, 218), center=True)

    def draw_settings(self) -> None:
        self.draw_ui_background("Settings", "Fine-tune the presentation", show_title=True)
        box = pygame.Rect(WIDTH // 2 - 280, 190, 560, 230)
        draw_panel(self.screen, box, 210)
        draw_styled_text(self.screen, self.fonts["medium"], f"1. Ghost attack overlay: {'ON' if self.show_ghost_attacks else 'OFF'}", (box.x + 40, box.y + 48), (245, 237, 232), shadow=(219, 178, 91))
        draw_styled_text(self.screen, self.fonts["medium"], f"2. Screen shake: {'ON' if self.shake_enabled else 'OFF'}", (box.x + 40, box.y + 96), (245, 237, 232), shadow=(219, 178, 91))
        draw_text(self.screen, self.fonts["small"], "Press 1 / 2 to toggle. Press Esc to return.", (box.x + 40, box.y + 165), (229, 215, 214))

    def draw_vn_modal(self, title: str, lines: List[str], footer: str = "", width: int = 560, height: int = 310) -> None:
        """视觉小说风格弹窗--暂停、过关、通关界面共用。"""
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((10, 6, 14, 168))
        self.screen.blit(overlay, (0, 0))

        self.draw_ambient_menu_particles()

        rect = pygame.Rect(WIDTH // 2 - width // 2, HEIGHT // 2 - height // 2, width, height)

        glow = pygame.Surface((rect.w + 30, rect.h + 30), pygame.SRCALPHA)
        pygame.draw.rect(glow, (255, 216, 224, 52), glow.get_rect(), border_radius=28)
        self.screen.blit(glow, (rect.x - 15, rect.y - 15))

        panel = pygame.Surface(rect.size, pygame.SRCALPHA)
        panel.fill((20, 13, 24, 218))
        self.screen.blit(panel, rect)
        pygame.draw.rect(self.screen, (250, 232, 224), rect, 2, border_radius=24)
        pygame.draw.rect(self.screen, (120, 76, 90), rect.inflate(-10, -10), 1, border_radius=18)

        self.draw_title_shimmer(title, (rect.centerx, rect.y + 52), self.fonts["big"], color=(255, 238, 232))

        deco_y = rect.y + 84
        pygame.draw.line(self.screen, (255, 221, 216), (rect.x + 55, deco_y), (rect.centerx - 55, deco_y), 1)
        pygame.draw.line(self.screen, (255, 221, 216), (rect.centerx + 55, deco_y), (rect.right - 55, deco_y), 1)
        pygame.draw.circle(self.screen, (255, 236, 226), (rect.centerx - 44, deco_y), 2)
        pygame.draw.circle(self.screen, (255, 236, 226), (rect.centerx + 44, deco_y), 2)

        start_y = rect.y + 116
        for i, line in enumerate(lines):
            draw_styled_text(
                self.screen,
                self.fonts["medium"] if i == 0 and len(lines) <= 3 else self.fonts["small"],
                line,
                (rect.centerx, start_y + i * 34),
                (243, 229, 225),
                shadow=(219, 178, 91),
                center=True,
            )

        if footer:
            footer_rect = pygame.Rect(rect.x + 70, rect.bottom - 54, rect.w - 140, 32)
            small_panel = pygame.Surface(footer_rect.size, pygame.SRCALPHA)
            small_panel.fill((255, 232, 220, 28))
            self.screen.blit(small_panel, footer_rect)
            pygame.draw.rect(self.screen, (255, 226, 216), footer_rect, 1, border_radius=14)
            draw_styled_text(
                self.screen,
                self.fonts["tiny"],
                footer,
                footer_rect.center,
                (255, 229, 214),
                shadow=(219, 178, 91),
                center=True,
            )

    def draw_pause(self) -> None:
        self.draw_vn_modal(
            "Paused",
            [
                "Esc / P   Resume",
                "R   Restart current round",
                "C   Cancel recording / Undo shadow",
                "T   End recording early",
                "=   Skip to next level",
                "M   Back to main menu",
                "S   Settings",
            ],
            footer="The echo waits in silence.",
            width=560,
            height=400,
        )

    def draw_level_complete_overlay(self) -> None:
        """每关通关结算--显示关名、进度、诗句。"""
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((10, 6, 14, 168))
        self.screen.blit(overlay, (0, 0))
        self.draw_ambient_menu_particles()
        
        progress = f"Level {self.level_index + 1} of {len(LEVELS)}"
        lv_name = LEVELS[self.level_index]["name"]
        
        # 诗句按关卡不同
        quotes = [
            ("The first step is always the hardest.", "第一步总是最难的。"),
            ("Trust is the bridge between echoes.", "信任是回响之间的桥。"),
            ("Courage is not the absence of fear.", "勇气并非没有恐惧。"),
            ("Three monuments, one heart.", "三座丰碑，一颗心。"),
            ("Let go, and the path will rise.", "放下执念，道路自现。"),
            ("Light and shadow, balanced as one.", "光与暗，合二为一。"),
            ("The echo ends where it began -- within you.", "回响的终点即起点--在你心中。"),
        ]
        en_quote, cn_quote = quotes[self.level_index] if self.level_index < len(quotes) else ("The echo fades.", "回响渐逝。")
        
        width, height = 660, 380
        rect = pygame.Rect(WIDTH // 2 - width // 2, HEIGHT // 2 - height // 2, width, height)
        
        glow = pygame.Surface((rect.w + 30, rect.h + 30), pygame.SRCALPHA)
        pygame.draw.rect(glow, (255, 216, 224, 52), glow.get_rect(), border_radius=28)
        self.screen.blit(glow, (rect.x - 15, rect.y - 15))
        
        panel = pygame.Surface(rect.size, pygame.SRCALPHA)
        panel.fill((20, 13, 24, 218))
        self.screen.blit(panel, rect)
        pygame.draw.rect(self.screen, (250, 232, 224), rect, 2, border_radius=24)
        pygame.draw.rect(self.screen, (120, 76, 90), rect.inflate(-10, -10), 1, border_radius=18)
        
        # 标题
        self.draw_title_shimmer("✦ Level Complete ✦", (rect.centerx, rect.y + 36), self.fonts["big"], color=(255, 238, 232))
        
        deco_y = rect.y + 68
        pygame.draw.line(self.screen, (255, 221, 216), (rect.x + 55, deco_y), (rect.centerx - 55, deco_y), 1)
        pygame.draw.line(self.screen, (255, 221, 216), (rect.centerx + 55, deco_y), (rect.right - 55, deco_y), 1)
        
        # 进度
        draw_text(self.screen, self.fonts["small"], progress, (rect.centerx, rect.y + 90), (210, 200, 215), center=True)
        draw_text(self.screen, self.fonts["medium"], lv_name, (rect.centerx, rect.y + 120), (255, 230, 215), center=True)
        
        # 诗句
        draw_styled_text(self.screen, self.fonts["tiny"], f'"{en_quote}"', 
                         (rect.centerx, rect.y + 168), (200, 190, 210), center=True)
        draw_text(self.screen, self.fonts["small"], cn_quote, 
                  (rect.centerx, rect.y + 200), (255, 210, 170), center=True)
        
        # 底部操作
        footer_y = rect.y + 250
        draw_text(self.screen, self.fonts["medium"], "Press  N  for next level", (rect.centerx, footer_y), (255, 220, 180), center=True)
        draw_text(self.screen, self.fonts["small"], "Esc for menu", (rect.centerx, footer_y + 30), (190, 180, 185), center=True)

    def draw_game_complete_overlay(self) -> None:
        """全关通关终章--显示完整诗句和关卡回顾。"""
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((8, 4, 14, 190))
        self.screen.blit(overlay, (0, 0))
        self.draw_ambient_menu_particles()
        
        width, height = 720, 520
        rect = pygame.Rect(WIDTH // 2 - width // 2, HEIGHT // 2 - height // 2, width, height)
        
        # 大光晕
        glow = pygame.Surface((rect.w + 40, rect.h + 40), pygame.SRCALPHA)
        pygame.draw.rect(glow, (255, 200, 180, 40), glow.get_rect(), border_radius=30)
        self.screen.blit(glow, (rect.x - 20, rect.y - 20))
        
        # 面板
        panel = pygame.Surface(rect.size, pygame.SRCALPHA)
        panel.fill((16, 10, 22, 225))
        self.screen.blit(panel, rect)
        pygame.draw.rect(self.screen, (220, 180, 160), rect, 2, border_radius=24)
        pygame.draw.rect(self.screen, (100, 60, 80), rect.inflate(-12, -12), 1, border_radius=18)
        
        # 标题
        self.draw_title_shimmer("✦ Shadow Echo ✦", (rect.centerx, rect.y + 30), self.fonts["title"], color=(255, 238, 224))
        
        # 副标题
        tick = pygame.time.get_ticks()
        sub_alpha = 180 + int(math.sin(tick / 400) * 60)
        draw_text(self.screen, self.fonts["small"], "故事已终，回响永存", 
                  (rect.centerx, rect.y + 72), (255, 210, 150, sub_alpha), center=True)
        
        deco_y = rect.y + 96
        pygame.draw.line(self.screen, (255, 200, 180, 60), (rect.x + 60, deco_y), (rect.centerx - 40, deco_y), 1)
        pygame.draw.line(self.screen, (255, 200, 180, 60), (rect.centerx + 40, deco_y), (rect.right - 60, deco_y), 1)
        pygame.draw.circle(self.screen, (255, 220, 190, 80), (rect.centerx, deco_y), 3)
        
        # 终章诗句
        poem = [
            "在雾泽之巅，光与暗终于和解。",
            "你对抗的从来不是黑暗，",
            "而是被恐惧囚禁的自己。",
            "",
            "三个影子，七段回响，",
            "每一步都是过去的你，",
            "为现在的你铺成的路。",
        ]
        poem_font = make_cjk_font(14)
        for i, line in enumerate(poem):
            color = (243, 229, 225) if i < 3 else (210, 195, 210)
            draw_text(self.screen, poem_font, line, (rect.centerx, rect.y + 118 + i * 24), color, center=True)
        
        # 关卡回顾
        retro_y = rect.y + 320
        pygame.draw.line(self.screen, (255, 200, 180, 40), (rect.x + 50, retro_y - 4), (rect.right - 50, retro_y - 4), 1)
        retro_font = make_cjk_font(12)
        level_names_short = [
            "引路", "信任", "守护", "三碑", "归屋", "幽焰", "终响"
        ]
        for i, name in enumerate(level_names_short):
            x = rect.x + 60 + i * 88
            done_color = (255, 200, 130) if i < 6 else (255, 220, 100)
            draw_text(self.screen, retro_font, f"  {i+1}. {name}", (x, retro_y + 6), done_color)
        
        # 底部
        footer_y = retro_y + 40
        draw_text(self.screen, self.fonts["medium"], '"The echo ends where it began -- within you."', 
                  (rect.centerx, footer_y), (220, 210, 225), center=True)
        draw_text(self.screen, self.fonts["small"], "Press Esc for menu", 
                  (rect.centerx, footer_y + 36), (190, 180, 185), center=True)

    def draw_guide_popup(self) -> None:
        """绘制攻略弹窗--显示当前关卡的步骤和小提示。"""
        guide = GUIDE_DATA[self.level_index]
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((10, 6, 14, 168))
        self.screen.blit(overlay, (0, 0))
        
        self.draw_ambient_menu_particles()
        
        width, height = 720, 520
        rect = pygame.Rect(WIDTH // 2 - width // 2, HEIGHT // 2 - height // 2, width, height)
        
        glow = pygame.Surface((rect.w + 30, rect.h + 30), pygame.SRCALPHA)
        pygame.draw.rect(glow, (255, 216, 224, 52), glow.get_rect(), border_radius=28)
        self.screen.blit(glow, (rect.x - 15, rect.y - 15))
        
        panel = pygame.Surface(rect.size, pygame.SRCALPHA)
        panel.fill((20, 13, 24, 218))
        self.screen.blit(panel, rect)
        pygame.draw.rect(self.screen, (250, 232, 224), rect, 2, border_radius=24)
        pygame.draw.rect(self.screen, (120, 76, 90), rect.inflate(-10, -10), 1, border_radius=18)
        
        # 标题
        self.draw_title_shimmer(guide["title"], (rect.centerx, rect.y + 26), self.fonts["big"], color=(255, 238, 232))
        
        deco_y = rect.y + 56
        pygame.draw.line(self.screen, (255, 221, 216), (rect.x + 55, deco_y), (rect.centerx - 55, deco_y), 1)
        pygame.draw.line(self.screen, (255, 221, 216), (rect.centerx + 55, deco_y), (rect.right - 55, deco_y), 1)
        
        # 步骤列表 -- 使用小字体+自动换行
        step_font = make_cjk_font(13)
        left_margin = rect.x + 24
        right_bound = rect.right - 24
        content_width = right_bound - left_margin
        
        # 估算每行可容纳字符数（中文字符约13px宽，英文字符约7px宽）
        avg_char_w = 10  # 中英混合平均
        chars_per_line = int(content_width / avg_char_w)
        
        start_y = rect.y + 70
        line_h = 26
        current_y = start_y
        
        for i, step in enumerate(guide["steps"]):
            step_text = f"{i + 1}. {step}"
            color = (255, 220, 180) if i >= 3 else (243, 229, 225)
            
            # 按字符数换行（保守点每行50字符）
            if len(step_text) > 50:
                # 找"->"分两行
                lines = []
                remaining = step_text
                while len(remaining) > 0:
                    if len(remaining) <= 50:
                        lines.append(remaining)
                        break
                    # 尝试在"->"后换行
                    split_at = remaining.rfind(" -> ", 0, 50)
                    if split_at <= 0:
                        split_at = 48
                    lines.append(remaining[:split_at])
                    remaining = "    " + remaining[split_at:]
                
                for line in lines:
                    draw_text(self.screen, step_font, line, (left_margin, current_y), color)
                    current_y += line_h
            else:
                draw_text(self.screen, step_font, step_text, (left_margin, current_y), color)
                current_y += line_h
        
        # 提示行 -- 多行显示
        hint_y = current_y + 8
        if hint_y > rect.bottom - 60:
            hint_y = rect.bottom - 60
        
        pygame.draw.line(self.screen, (255, 200, 180, 60), (rect.x + 40, hint_y - 4), (rect.right - 40, hint_y - 4), 1)
        
        hint_color = (255, 210, 150)
        hint_text = f"\U0001f4a1 {guide['hint']}"
        hint_font = make_cjk_font(11)
        
        # hint 换行显示
        hint_lines = []
        remaining = hint_text
        while len(remaining) > 0:
            if len(remaining) <= 55:
                hint_lines.append(remaining)
                break
            split_at = remaining.find("；", 20)
            if split_at <= 0 or split_at > 55:
                split_at = 50
            hint_lines.append(remaining[:split_at+1])
            remaining = remaining[split_at+1:]
        
        hint_line_y = hint_y + 6
        for line in hint_lines:
            draw_text(self.screen, hint_font, line, (left_margin, hint_line_y), hint_color)
            hint_line_y += 18
        
        # 底部提示
        footer_text = "G close  |  T end recording early"
        draw_text(self.screen, self.fonts["tiny"], footer_text, (rect.centerx, rect.bottom - 16), (190, 180, 185), center=True)


    def handle_menu_event(self, event: pygame.event.Event) -> None:
        for b in self.menu_buttons:
            if b.clicked(event):
                if b.action == "start":
                    self.transition_to_level(0, duration=860)
                elif b.action == "levels":
                    self.transition_to_state("level_select", duration=680)
                elif b.action == "settings":
                    self.transition_to_state("settings", duration=680)
                elif b.action == "quit":
                    self.sounds.play_click()
                    self.running = False

    def handle_level_select_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.sounds.play_click()
            self.transition_to_state("menu", duration=620)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, _ in enumerate(LEVELS):
                rect = pygame.Rect(WIDTH // 2 - 310, 150 + i * 62, 620, 52)
                if rect.collidepoint(event.pos):
                    self.transition_to_level(i, duration=860)

    def handle_settings_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.sounds.play_click()
                self.transition_to_state("menu", duration=620)
            elif event.key == pygame.K_1:
                self.show_ghost_attacks = not self.show_ghost_attacks
                self.sounds.play_click()
            elif event.key == pygame.K_2:
                self.shake_enabled = not self.shake_enabled
                self.sounds.play_click()

    def handle_keydown_common(self, key: int) -> None:
        if self.state == "playing":
            if key in (pygame.K_ESCAPE, pygame.K_p):
                self.sounds.play_click()
                self.state = "paused"
            elif key == pygame.K_r:
                self.sounds.play_click()
                self.full_reset()
            elif key == pygame.K_c:
                # 录制过程中按C--取消当前录制，回选人页面
                self.sounds.play_click()
                # 退还当前角色
                if self.player_role in self.used_roles:
                    self.used_roles.remove(self.player_role)
                self.recording = []
                self.frame_in_round = 0
                self.available_roles = [r for r in ROLES if r not in self.used_roles]
                self.choosing_role = True
                self.player.reset(self.level.spawn)
                self.level.reset_dynamic()
                for item in self.level.items:
                    item.reset()
                for box in self.level.pushable_boxes:
                    box.reset()
                for ip in self.level.item_pedestals:
                    ip.reset()
                self.message = "Recording cancelled. Choose a role."
                self.message_timer = 120
            elif key == pygame.K_g:
                self.sounds.play_click()
                self.show_guide = not self.show_guide
            elif key == pygame.K_t:
                # 提前结束录制
                if self.state == "playing" and not self.choosing_role and not self.final_round:
                    self.sounds.play_click()
                    self.start_round(save_recording=True)
            elif key == pygame.K_EQUALS:
                self.sounds.play_click()
                if self.level_index + 1 < len(LEVELS):
                    self.transition_to_level(self.level_index + 1, duration=620)
                else:
                    self.state = "game_complete"
        elif self.state == "paused":
            if key in (pygame.K_ESCAPE, pygame.K_p):
                self.sounds.play_click()
                self.state = "playing"
            elif key == pygame.K_r:
                self.sounds.play_click()
                self.full_reset()
                self.state = "playing"
            elif key == pygame.K_m:
                self.transition_to_state("menu", duration=620)
            elif key == pygame.K_s:
                self.transition_to_state("settings", duration=620)
            elif key == pygame.K_EQUALS:
                self.sounds.play_click()
                if self.level_index + 1 < len(LEVELS):
                    self.transition_to_level(self.level_index + 1, duration=620)
                else:
                    self.state = "game_complete"
        elif self.state == "level_complete":
            if key == pygame.K_n:
                self.transition_to_level(self.level_index + 1, duration=860)
            elif key == pygame.K_ESCAPE:
                self.transition_to_state("menu", duration=620)
        elif self.state == "game_complete":
            if key == pygame.K_ESCAPE:
                self.transition_to_state("menu", duration=620)

    def run(self) -> None:
        while self.running:
            attack_pressed = False
            interact_pressed = False

            for event in pygame.event.get():
                # 事件路由--根据当前状态分发到对应处理器
                if event.type == pygame.QUIT:
                    self.running = False
                elif self.state == "splash":
                    self.handle_splash_event(event)
                elif self.state == "intro":
                    self.handle_intro_event(event)
                elif self.state == "level_cutscene":
                    if event.type == pygame.KEYDOWN:
                        if event.key == pygame.K_ESCAPE:
                            self.sounds.play_click()
                            self.level_cutscene.skip()
                        elif event.key in (pygame.K_SPACE, pygame.K_RETURN):
                            self.sounds.play_click()
                            self.level_cutscene.advance()
                    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        self.sounds.play_click()
                        self.level_cutscene.advance()
                elif self.state == "menu":
                    self.handle_menu_event(event)
                elif self.state == "level_select":
                    self.handle_level_select_event(event)
                elif self.state == "settings":
                    self.handle_settings_event(event)
                elif self.state == "playing" and self.choosing_role:
                    self.handle_role_select_event(event)

            # N 键全局有效--从任何位置进入最终回合
                if event.type == pygame.KEYDOWN and event.key == pygame.K_n:
                    if self.state == "playing" and not self.final_round:
                        self.sounds.play_confirm()
                        self.enter_final_round()

                # 非角色选择时的通用按键处理
                if not (self.state == "playing" and self.choosing_role):
                    if event.type == pygame.KEYDOWN:
                        if event.key == pygame.K_e:
                            interact_pressed = True
                        if event.key == pygame.K_j:
                            attack_pressed = True
                        self.handle_keydown_common(event.key)
                    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        # 攻略按钮点击
                        guide_btn = pygame.Rect(WIDTH - 56, 56, 28, 28)
                        if guide_btn.collidepoint(event.pos):
                            self.sounds.play_click()
                            self.show_guide = not self.show_guide
                        elif self.show_guide:
                            # 攻略打开时，点击弹窗外部关闭
                            guide_rect = pygame.Rect(WIDTH // 2 - 330, HEIGHT // 2 - 220, 660, 440)
                            if not guide_rect.collidepoint(event.pos):
                                self.sounds.play_click()
                                self.show_guide = False
                        else:
                            attack_pressed = True

            # 只有战士能攻击--非战士角色的攻击输入被屏蔽，一击必杀
            if attack_pressed and self.state == "playing" and self.player.role != ROLE_WARRIOR:
                attack_pressed = False

            if self.state == "splash":
                self.update_splash()
            elif self.state == "intro":
                self.intro.update()
                if self.intro.is_done() and not self.transition_active:
                    self.transition_to_state("menu", duration=700, sound="confirm")
            elif self.state == "level_cutscene":
                if self.level_cutscene and self.level_cutscene.is_done():
                    self.level_cutscene_seen.add(self.level_index)
                    self.message = self.level.tip
                    self.message_timer = 300
                    self.state = "playing"
            elif self.state == "playing":
                if not self.show_guide:
                    self.update_playing(attack_pressed, interact_pressed)

            self.update_transition()

            if self.state == "splash":
                self.draw_splash()
            elif self.state == "intro":
                self.draw_intro()
            elif self.state == "level_cutscene":
                if self.level_cutscene:
                    self.level_cutscene.draw(self.screen)
            elif self.state == "menu":
                self.draw_menu()
            elif self.state == "level_select":
                self.draw_level_select()
            elif self.state == "settings":
                self.draw_settings()
            elif self.state == "playing":
                self.draw_world()
                # ── 攻略按钮（右上角「?」）──
                guide_btn = pygame.Rect(WIDTH - 56, 56, 28, 28)
                mouse_pos = pygame.mouse.get_pos()
                guide_hover = guide_btn.collidepoint(mouse_pos)
                draw_glow(self.screen, guide_btn, (255, 220, 180) if guide_hover else (255, 200, 160), 60 if guide_hover else 30, 18)
                pygame.draw.rect(self.screen, (255, 235, 220) if guide_hover else (255, 215, 190), guide_btn, border_radius=6)
                pygame.draw.rect(self.screen, (180, 140, 120) if guide_hover else (120, 100, 85), guide_btn, 1, border_radius=6)
                guide_font = make_cjk_font(18)
                guide_surf = guide_font.render("?", True, (80, 50, 40) if guide_hover else (50, 35, 30))
                guide_rect = guide_surf.get_rect(center=guide_btn.center)
                self.screen.blit(guide_surf, guide_rect)
                # ── 攻略弹窗 ──
                if self.show_guide and 0 <= self.level_index < len(GUIDE_DATA):
                    self.draw_guide_popup()
                if self.choosing_role:
                    self.draw_role_select()
            elif self.state == "paused":
                self.draw_world()
                self.draw_pause()
            elif self.state == "level_complete":
                self.draw_world()
                self.draw_level_complete_overlay()
            elif self.state == "game_complete":
                self.draw_world()
                self.draw_game_complete_overlay()

            self.draw_transition_overlay()
            pygame.display.flip()
            self.clock.tick(FPS)

        pygame.quit()


def main() -> None:
    Game().run()


if __name__ == "__main__":
    main()
