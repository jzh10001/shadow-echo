

"""
Shadow Echo - 2D action puzzle prototype
Author: generated for a Python + pygame course assignment

Run:
    pip install pygame
    python shadow_echo.py

Controls:
    A / D or Left / Right  : move
    W / Space / Up         : jump
    Left mouse / J         : melee attack
    E                      : interact with buttons
    Esc / P                : pause
    R                      : restart current round
    C                      : clear all saved shadows
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple, Optional
import math
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ASSET_DIR = BASE_DIR / "assets"

def load_image(name, size=None, alpha=True):
    path = ASSET_DIR / name
    try:
        img = pygame.image.load(str(path))
        img = img.convert_alpha() if alpha else img.convert()
        if size is not None:
            img = pygame.transform.scale(img, size)
        return img
    except Exception:
        return None


def load_image_candidates(paths, size=None, alpha=True):
    """Load the first existing image from a list of absolute/relative candidate paths."""
    for raw_path in paths:
        try:
            path = Path(raw_path)
        except TypeError:
            continue
        if not path.exists():
            continue
        try:
            img = pygame.image.load(str(path))
            img = img.convert_alpha() if alpha else img.convert()
            if size is not None:
                img = pygame.transform.smoothscale(img, size)
            return img
        except Exception:
            continue
    return None


def load_sound_candidates(paths):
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
    """Scale an image to cover the target area while keeping aspect ratio."""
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


def load_cover_image_candidates(paths, size: Tuple[int, int], alpha: bool = False):
    """Load an image and scale it to cover the requested size without distortion."""
    img = load_image_candidates(paths, alpha=alpha)
    if img is None:
        return None
    return scale_surface_cover(img, size)

try:
    import pygame
except ModuleNotFoundError as exc:
    print("pygame is required. Install it with: pip install pygame")
    raise exc


# ----------------------------- Config -----------------------------

WIDTH, HEIGHT = 1100, 640
FPS = 60
ROUND_SECONDS = 20
ROUND_FRAMES = ROUND_SECONDS * FPS
MAX_SHADOWS = 3

PLAYER_SIZE = (34, 54)
GRAVITY = 0.85
MOVE_SPEED = 5.2
JUMP_SPEED = -15.5
MAX_FALL = 18

TITLE = "Shadow Echo - pygame prototype"


# ----------------------------- Utility -----------------------------

Vec2 = Tuple[float, float]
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
    """Draw one translucent text layer."""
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
    """Draw a soft, faint golden afterimage behind UI text."""
    # Very light gold duplicate, offset down-right. This restores style without strong blur/ghosting.
    draw_text_alpha(surface, font, text, (pos[0] + 1, pos[1] + 1), shadow, 72, center=center)
    if glow is not None:
        # Extremely faint gold hover halo, kept subtle to avoid heavy ghosting.
        draw_text_alpha(surface, font, text, (pos[0] - 1, pos[1]), glow, 30, center=center)
        draw_text_alpha(surface, font, text, (pos[0] + 1, pos[1]), glow, 30, center=center)
    return draw_text(surface, font, text, pos, color, center=center)


def make_art_font(size: int, bold: bool = False, italic: bool = False) -> pygame.font.Font:
    """Pick a more elegant installed serif font, with a Windows-safe fallback.

    Some pygame versions on Windows can crash inside pygame.font.SysFont(...)
    when scanning system fonts, so this function never calls SysFont.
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

    # Safe built-in pygame font fallback. It is less decorative, but it will not
    # trigger the Windows SysFont scanning bug.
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
    """Draw an artistic letter-spaced title with a soft gold afterimage."""
    glyphs = [font.render(ch, True, color) for ch in text]
    widths = [g.get_width() for g in glyphs]
    total_w = sum(widths) + spacing * max(0, len(text) - 1)
    max_h = max((g.get_height() for g in glyphs), default=0)

    x = center[0] - total_w // 2
    y = center[1] - max_h // 2
    tick = pygame.time.get_ticks()

    # Soft gold duplicate, intentionally very subtle.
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

    # Main letters.
    px = x
    for i, img in enumerate(glyphs):
        wave = int(math.sin(tick / 720 + i * 0.7) * 1)
        surface.blit(img, (px, y + wave))
        px += widths[i] + spacing

    # Fine gold underline to make the title look more ornamental.
    underline_y = center[1] + max_h // 2 + 6
    pygame.draw.line(surface, gold, (center[0] - total_w // 2 + 16, underline_y), (center[0] + total_w // 2 - 16, underline_y), 1)
    pygame.draw.circle(surface, (242, 210, 132), (center[0], underline_y), 2)
    return pygame.Rect(center[0] - total_w // 2, y, total_w, max_h + 12)


def draw_panel(surface: pygame.Surface, rect: pygame.Rect, alpha: int = 185) -> None:
    panel = pygame.Surface(rect.size, pygame.SRCALPHA)
    panel.fill((9, 16, 28, alpha))
    surface.blit(panel, rect)
    pygame.draw.rect(surface, (92, 115, 153), rect, 2, border_radius=12)


def draw_glow(surface: pygame.Surface, rect: pygame.Rect, color: Color, alpha: int = 45, spread: int = 12) -> None:
    """Draw a soft glow. Used by portal, doors, buttons and shadows."""
    glow_rect = rect.inflate(spread * 2, spread * 2)
    glow = pygame.Surface(glow_rect.size, pygame.SRCALPHA)
    pygame.draw.rect(glow, (*color, alpha), glow.get_rect(), border_radius=14)
    surface.blit(glow, glow_rect.topleft)


def draw_platform_tile(surface: pygame.Surface, rect: pygame.Rect) -> None:
    """Draw a brick-like platform while keeping the original collision rectangle unchanged."""
    pygame.draw.rect(surface, (26, 35, 52), rect.move(3, 5), border_radius=6)
    pygame.draw.rect(surface, (68, 78, 96), rect, border_radius=6)
    pygame.draw.rect(surface, (128, 150, 178), (rect.x, rect.y, rect.w, 6), border_radius=4)

    for x in range(rect.x + 16, rect.right, 32):
        pygame.draw.line(surface, (45, 55, 72), (x, rect.y + 8), (x, rect.bottom - 4), 1)
    for y in range(rect.y + 20, rect.bottom, 18):
        pygame.draw.line(surface, (45, 55, 72), (rect.x + 4, y), (rect.right - 4, y), 1)

    pygame.draw.rect(surface, (30, 38, 54), rect, 2, border_radius=6)


def draw_night_background(surface: pygame.Surface, camera: "Camera", level_width: int, background: Color) -> None:
    """Layered parallax background: stars, moon, buildings, fog and time-grid."""
    surface.fill(background)

    # Stars / particles
    tick = pygame.time.get_ticks() // 250
    for i in range(34):
        x = (i * 137 + tick * 2 - camera.x // 4) % WIDTH
        y = 38 + (i * 53) % 235
        size = 1 + (i % 2)
        shade = 90 + (i * 17) % 80
        pygame.draw.rect(surface, (shade, shade + 15, min(255, shade + 45)), (x, y, size, size))

    # Moon
    mx = 900 - camera.x // 6
    pygame.draw.circle(surface, (45, 58, 88), (mx, 90), 48)
    pygame.draw.circle(surface, background, (mx - 20, 80), 48)

    # Distant buildings
    for i in range(0, level_width + 240, 120):
        x = i - camera.x // 3
        h = 80 + (i % 180)
        r = pygame.Rect(x, HEIGHT - 56 - h, 80, h)
        pygame.draw.rect(surface, (18, 26, 44), r)
        for wx in range(r.x + 12, r.right - 8, 22):
            wy = r.y + 18 + (wx % 21)
            pygame.draw.rect(surface, (29, 40, 63), (wx, wy, 6, 10), border_radius=2)

    # Fog
    fog = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    fog.fill((80, 120, 180, 18))
    surface.blit(fog, (0, 0))

    # Subtle grid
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



# ----------------------------- Dynamic Character Model -----------------------------

ANIMATION_STATES = ("idle", "run", "jump", "attack")
ANIMATION_FRAME_COUNT = 3
EFFECT_FRAME_COUNT = 3
MODEL_DRAW_SIZE = (120, 150)


class AnimatedModel:
    """
    2D动态模型/三帧动画系统。
    目录示例：
        assets/lumina/idle_0.png, idle_1.png, idle_2.png
        assets/noctis/run_0.png, run_1.png, run_2.png
    每个动作固定使用三帧；如果某些素材缺失，会自动补齐或生成三帧兜底贴图。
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
                img = pygame.image.load(str(path)).convert_alpha()
                img = pygame.transform.smoothscale(img, self.size)
                frames.append(img)
            except Exception:
                pass
        return frames

    def get_frame(self, state: str, facing: int, tick: int) -> Optional[pygame.Surface]:
        frames = self.animations.get(state) or self.animations.get("idle")
        if not frames:
            return None
        speed = 90 if state == "run" else 65 if state == "attack" else 160 if state == "jump" else 180
        img = frames[(tick // speed) % len(frames)]
        return pygame.transform.flip(img, True, False) if facing < 0 else img

def get_animation_state(attacking: bool, grounded: bool, vx: float) -> str:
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
    """没有PNG动画帧时，用pygame自绘一个会动的Lumina/Noctis模型。"""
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
    """Make sure every animation has exactly three frames."""
    if not frames:
        return []
    fixed = [frame.copy() for frame in frames[:count]]
    while len(fixed) < count:
        fixed.append(fixed[-1].copy())
    return fixed


def build_procedural_character_frames(theme: str, state: str, size: Tuple[int, int]) -> List[pygame.Surface]:
    """Generate three transparent PNG-like character frames when external art is absent."""
    ticks = {
        "idle": (0, 180, 360),
        "run": (0, 90, 180),
        "jump": (0, 160, 320),
        "attack": (0, 65, 130),
    }.get(state, (0, 120, 240))
    frames: List[pygame.Surface] = []
    for tick in ticks[:ANIMATION_FRAME_COUNT]:
        full = pygame.Surface(MODEL_DRAW_SIZE, pygame.SRCALPHA)
        # The dummy rect makes draw_dynamic_fallback_character place its internal canvas exactly inside MODEL_DRAW_SIZE.
        dummy_rect = pygame.Rect(43, 82, PLAYER_SIZE[0], PLAYER_SIZE[1])
        draw_dynamic_fallback_character(full, dummy_rect, 1, state, tick, theme, 255)
        if full.get_size() != size:
            full = pygame.transform.smoothscale(full, size)
        frames.append(full)
    return frames


def make_slash_effect_frame(color: Color, frame_index: int, size: Tuple[int, int] = (92, 66)) -> pygame.Surface:
    """Procedural three-frame slash texture. Transparent background, no rectangle fill."""
    surf = pygame.Surface(size, pygame.SRCALPHA)
    w, h = size
    alpha = [105, 175, 85][frame_index % EFFECT_FRAME_COUNT]
    thickness = [3, 5, 2][frame_index % EFFECT_FRAME_COUNT]
    offset = [-10, 0, 10][frame_index % EFFECT_FRAME_COUNT]
    arc_rect = pygame.Rect(8 + offset // 3, 5, w - 16, h - 12)
    pygame.draw.arc(surf, (*color, alpha), arc_rect, math.radians(205), math.radians(338), thickness)
    pygame.draw.line(surf, (*color, min(230, alpha + 55)), (18 + offset, h - 15), (w - 18 + offset // 2, 13), thickness)
    pygame.draw.circle(surf, (255, 255, 255, min(210, alpha + 70)), (w - 24 + offset // 2, 18), max(2, thickness - 1))
    pygame.draw.circle(surf, (*color, max(45, alpha // 2)), (22 + offset // 2, h - 20), 7 + frame_index * 2, 1)
    return surf


def make_interact_effect_frame(color: Color, frame_index: int, size: Tuple[int, int] = (58, 58)) -> pygame.Surface:
    """Small three-frame interaction sparkle texture."""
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
    """Three-frame effect texture atlas, with optional external PNG override."""
    def __init__(self) -> None:
        self.effects: Dict[str, List[pygame.Surface]] = {}
        # Lumina uses large sakura-and-golden-light attack frames.
        self.effects["slash_lumina"] = self.load_or_generate(
            "slash_lumina", (220, 220), lambda i: make_slash_effect_frame((255, 226, 145), i, (170, 130))
        )
        # Noctis also uses large custom three-frame attack textures.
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
                img = pygame.image.load(str(path)).convert_alpha()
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
    # Lumina and Noctis both use their own themed three-frame effects,
    # including for ghost replays.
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


# ----------------------------- Replay State -----------------------------

@dataclass
class FrameState:
    x: float
    y: float
    facing: int
    attacking: bool
    interacting: bool
    grounded: bool


@dataclass
class ActorView:
    rect: pygame.Rect
    facing: int
    attacking: bool
    interacting: bool
    is_player: bool
    tint: Color

    @property
    def attack_rect(self) -> pygame.Rect:
        if self.facing >= 0:
            return pygame.Rect(self.rect.right - 2, self.rect.centery - 20, 52, 40)
        return pygame.Rect(self.rect.left - 50, self.rect.centery - 20, 52, 40)


# ----------------------------- World Objects -----------------------------

class Camera:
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
    def __init__(self, trigger_id: str, rect: Tuple[int, int, int, int]) -> None:
        self.id = trigger_id
        self.rect = rect_from_tuple(rect)
        self.active = False

    def update(self, actors: List[ActorView]) -> None:
        probe = self.rect.inflate(0, 22)
        self.active = any(a.rect.colliderect(probe) and a.rect.bottom <= self.rect.top + 24 for a in actors)

    def draw(self, surf: pygame.Surface, camera: Camera, theme: str = "default") -> None:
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
        self.just_pressed = False
        near = self.rect.inflate(42, 32)
        for actor in actors:
            interact_hit = actor.interacting and actor.rect.colliderect(near)
            attack_hit = actor.attacking and actor.attack_rect.colliderect(self.rect.inflate(4, 4))
            if interact_hit or attack_hit:
                self.timer = self.hold_frames
                self.just_pressed = True

        if self.timer > 0:
            self.timer -= 1
        self.active = self.timer > 0

    def draw(self, surf: pygame.Surface, camera: Camera, font: pygame.font.Font, theme: str = "default") -> None:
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
    def __init__(self, rect: Tuple[int, int, int, int], requires: List[str], name: str = "Door") -> None:
        self.rect = rect_from_tuple(rect)
        self.requires = requires
        self.name = name
        self.open = False

    def update(self, triggers: Dict[str, bool]) -> None:
        self.open = all(triggers.get(t, False) for t in self.requires)

    def solid_rect(self) -> Optional[pygame.Rect]:
        return None if self.open else self.rect

    def draw(self, surf: pygame.Surface, camera: Camera, font: pygame.font.Font, theme: str = "default") -> None:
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
class MovingPlatform:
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
        self.last_pos.update(self.pos)
        powered = True if self.trigger is None else triggers.get(self.trigger, False)
        goal = self.target if powered else self.base
        delta = goal - self.pos
        dist = delta.length()
        if dist > 0.01:
            step = min(self.speed, dist)
            delta.scale_to_length(step)
            self.pos += delta
        self.rect.topleft = (int(round(self.pos.x)), int(round(self.pos.y)))
        self.dx = self.pos.x - self.last_pos.x
        self.dy = self.pos.y - self.last_pos.y

    def draw(self, surf: pygame.Surface, camera: Camera, theme: str = "default") -> None:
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
        if not self.alive:
            return False

        if self.attack_cooldown > 0:
            self.attack_cooldown -= 1
        if self.hurt_cooldown > 0:
            self.hurt_cooldown -= 1
        if self.flash > 0:
            self.flash -= 1

        killed_player = False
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

        for s in solids:
            if self.rect.colliderect(s):
                if self.facing > 0:
                    self.rect.right = s.left
                    self.facing = -1
                else:
                    self.rect.left = s.right
                    self.facing = 1

        attack_zone = self.rect.inflate(26, 16)
        if attack_zone.colliderect(player_rect) and self.attack_cooldown <= 0:
            self.attack_cooldown = 45
            killed_player = True

        return killed_player

    def take_damage(self, amount: int = 1) -> None:
        if not self.alive or self.hurt_cooldown > 0:
            return
        self.hp -= amount
        self.hurt_cooldown = 10
        self.flash = 8
        if self.hp <= 0:
            self.alive = False

    def draw(self, surf: pygame.Surface, camera: Camera, font: pygame.font.Font, theme: str = "default") -> None:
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
    def __init__(self, spawn: Tuple[int, int]) -> None:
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

    @property
    def attacking(self) -> bool:
        return self.attack_timer > 0

    @property
    def attack_rect(self) -> pygame.Rect:
        if self.facing >= 0:
            return pygame.Rect(self.rect.right - 2, self.rect.centery - 20, 52, 40)
        return pygame.Rect(self.rect.left - 50, self.rect.centery - 20, 52, 40)

    def view(self) -> ActorView:
        return ActorView(self.rect.copy(), self.facing, self.attacking, self.interacting, True, (104, 227, 255))

    def as_frame(self) -> FrameState:
        return FrameState(float(self.rect.x), float(self.rect.y), self.facing, self.attacking, self.interacting, self.grounded)

    def apply_moving_platform_carry(self, platforms: List[MovingPlatform]) -> None:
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

        if jump and self.grounded:
            self.vy = JUMP_SPEED
            self.grounded = False

        if attack_pressed and self.attack_cooldown <= 0:
            self.attack_timer = 11
            self.attack_cooldown = 18
            self.attack_flash_timer = 5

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

        if self.rect.top > HEIGHT + 300:
            self.dead = True

    def draw(self, surf, camera, font, show_attack=True, assets=None, model=None, theme="lumina", effects=None):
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
    def __init__(self, frames: List[FrameState], index: int) -> None:
        self.frames = frames
        self.index = index
        self.rect = pygame.Rect(0, 0, PLAYER_SIZE[0], PLAYER_SIZE[1])
        self.facing = 1
        self.attacking = False
        self.interacting = False
        self.grounded = False
        self.vx = 0.0
        self.attack_anim_timer = 0
        self.prev_attacking = False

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

        # Keep a short local attack animation timer so the visual effect can
        # animate smoothly across the three frames instead of flickering.
        if self.attacking and not self.prev_attacking:
            self.attack_anim_timer = 11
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
        return ActorView(self.rect.copy(), self.facing, self.attacking, self.interacting, False, colors[(self.index - 1) % len(colors)])

    def draw(self, surf: pygame.Surface, camera: Camera, font: pygame.font.Font,
             show_attack: bool = True, model=None, theme="lumina", effects=None) -> None:
        r = camera.apply(self.rect)
        tick = pygame.time.get_ticks()

        # Ghost is now image-only: no rectangular body block, no border, no name tag.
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
    def __init__(self, data: Dict) -> None:
        self.name = data["name"]
        self.tip = data["tip"]
        self.width = data.get("width", 1400)
        self.spawn = data["spawn"]
        self.exit_rect = rect_from_tuple(data["exit"])
        self.platforms = [rect_from_tuple(r) for r in data["platforms"]]
        self.decoration = [rect_from_tuple(r) for r in data.get("decoration", [])]
        self.plates = [PressurePlate(p["id"], p["rect"]) for p in data.get("plates", [])]
        self.buttons = [ButtonSwitch(b["id"], b["rect"], b.get("hold", 150)) for b in data.get("buttons", [])]
        self.doors = [Door(d["rect"], d["requires"], d.get("name", "Door")) for d in data.get("doors", [])]
        self.moving_platforms = [
            MovingPlatform(mp["rect"], mp["to"], mp.get("trigger"), mp.get("speed", 2.2))
            for mp in data.get("moving_platforms", [])
        ]
        self.monsters = [Monster(m["rect"], m["patrol"], m.get("hp", 3)) for m in data.get("monsters", [])]
        self.background = data.get("background", (16, 21, 34))
        self.theme = data.get("theme", "default")

    def reset_dynamic(self) -> None:
        for b in self.buttons:
            b.reset()
        for mp in self.moving_platforms:
            mp.reset()
        for m in self.monsters:
            m.reset()
        for d in self.doors:
            d.open = False
        for p in self.plates:
            p.active = False

    def triggers(self) -> Dict[str, bool]:
        states = {}
        for p in self.plates:
            states[p.id] = p.active
        for b in self.buttons:
            states[b.id] = b.active
        return states

    def solid_rects(self) -> List[pygame.Rect]:
        solids = list(self.platforms)
        solids.extend(mp.rect for mp in self.moving_platforms)
        for door in self.doors:
            sr = door.solid_rect()
            if sr is not None:
                solids.append(sr)
        return solids

    def update_triggers_and_doors(self, actors: List[ActorView]) -> None:
        for plate in self.plates:
            plate.update(actors)
        for button in self.buttons:
            button.update(actors)
        states = self.triggers()
        for door in self.doors:
            door.update(states)
        for platform in self.moving_platforms:
            platform.update(states)

    def draw(self, surf: pygame.Surface, camera: Camera, fonts: Dict[str, pygame.font.Font],
             assets: Optional[Dict[str, pygame.Surface]] = None) -> None:
        theme_backgrounds = assets.get("theme_backgrounds", {}) if assets else {}
        bg_img = theme_backgrounds.get(self.theme) if theme_backgrounds else None
        if bg_img is None and assets:
            bg_img = assets.get("background")
        if bg_img:
            surf.blit(bg_img, (0, 0))
        else:
            draw_night_background(surf, camera, self.width, self.background)

        for deco in self.decoration:
            draw_themed_decoration(surf, camera.apply(deco), self.theme)

        platform_img = assets.get("platform") if assets else None
        for p in self.platforms:
            r = camera.apply(p)
            if platform_img and self.theme == "default":
                tile_w = max(1, platform_img.get_width())
                for x in range(r.x, r.right, tile_w):
                    surf.blit(platform_img, (x, r.y))
                pygame.draw.rect(surf, (30, 38, 54), r, 2, border_radius=6)
            else:
                draw_themed_platform_tile(surf, r, self.theme)

        for mp in self.moving_platforms:
            mp.draw(surf, camera, self.theme)

        er = camera.apply(self.exit_rect)
        draw_themed_exit(surf, er, fonts["small"], self.theme)

        for plate in self.plates:
            plate.draw(surf, camera, self.theme)
        for button in self.buttons:
            button.draw(surf, camera, fonts["tiny"], self.theme)
        for door in self.doors:
            door.draw(surf, camera, fonts["tiny"], self.theme)
LEVELS: List[Dict] = [
    {
        "name": "Level 1 - Echo Gate",
        "tip": "Record a shadow standing on the plate, then pass the open door in the next round.",
        "width": 1320,
        "spawn": (70, 530),
        "exit": (1215, 520, 46, 64),
        "platforms": [
            (0, 584, 1320, 56),
            (165, 506, 160, 22),
            (380, 452, 170, 22),
            (690, 520, 150, 22),
            (895, 470, 180, 22),
        ],
        "decoration": [(20, 560, 130, 24), (590, 556, 88, 28), (1110, 550, 70, 34)],
        "plates": [{"id": "P1", "rect": (240, 572, 75, 12)}],
        "buttons": [{"id": "B1", "rect": (430, 426, 42, 24), "hold": 180}],
        "doors": [{"name": "Gate", "rect": (618, 464, 38, 120), "requires": ["P1"]}],
        "moving_platforms": [{"rect": (760, 520, 110, 18), "to": (900, 470), "trigger": "B1", "speed": 2.4}],
        "monsters": [
            {"rect": (455, 548, 38, 36), "patrol": (410, 570), "hp": 3},
            {"rect": (940, 434, 38, 36), "patrol": (900, 1065), "hp": 2},
        ],
        "background": (15, 20, 33),
        "theme": "spring_castle",
    },
    {
        "name": "Level 2 - Triple Timing",
        "tip": "Use up to three shadows: hold plates, press the button, then move through the final gate.",
        "width": 1550,
        "spawn": (60, 530),
        "exit": (1450, 520, 46, 64),
        "platforms": [
            (0, 584, 1550, 56),
            (270, 505, 140, 22),
            (520, 458, 150, 22),
            (760, 410, 150, 22),
            (1010, 520, 150, 22),
            (1240, 468, 130, 22),
        ],
        "decoration": [(180, 555, 80, 29), (675, 562, 80, 22), (1172, 552, 55, 32)],
        "plates": [
            {"id": "P1", "rect": (195, 572, 70, 12)},
            {"id": "P2", "rect": (485, 572, 70, 12)},
        ],
        "buttons": [{"id": "B1", "rect": (807, 384, 42, 24), "hold": 210}],
        "doors": [{"name": "Final Gate", "rect": (1185, 464, 40, 120), "requires": ["P1", "P2", "B1"]}],
        "moving_platforms": [
            {"rect": (905, 520, 105, 18), "to": (1028, 472), "trigger": "B1", "speed": 2.0},
        ],
        "monsters": [
            {"rect": (610, 548, 38, 36), "patrol": (560, 710), "hp": 4},
            {"rect": (1080, 484, 38, 36), "patrol": (1010, 1160), "hp": 3},
        ],
        "background": (18, 18, 35),
        "theme": "blood_moon_ruins",
    },
]


# ----------------------------- UI -----------------------------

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


# ----------------------------- Game -----------------------------


class UISoundManager:
    """Optional UI sounds. If the sound files are missing or mixer fails, the game stays silent."""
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
    """Opening splash screen with a themed artwork, petals, rose decay particles and a loading bar."""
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


class Game:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption(TITLE)
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.fonts = {
            "title": pygame.font.Font(None, 56),
            "big": pygame.font.Font(None, 36),
            "medium": pygame.font.Font(None, 28),
            "small": pygame.font.Font(None, 20),
            "tiny": pygame.font.Font(None, 16),
            # Artistic serif fonts for the main interface.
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
                    Path("/mnt/data/ghostwriter_images/context/a18337d7-494a-5a86-89b6-6a07dad93e4b.png"),
                ], (WIDTH, HEIGHT), alpha=False),
                "blood_moon_ruins": load_cover_image_candidates([
                    ASSET_DIR / "level2_bg.png",
                    BASE_DIR / "level2_bg.png",
                    Path("/mnt/data/ghostwriter_images/context/17bbc658-9aea-5d2a-94c8-8ec5a249d045.png"),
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
            Path("/mnt/data/ghostwriter_images/context/761641a4-a3a7-54e5-afa2-272a63fa6785.png"),
        ]
        self.assets["startup_splash"] = load_image_candidates(startup_candidates, alpha=False)
        self.splash = StartupSplash((WIDTH, HEIGHT), self.assets["startup_splash"])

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
        self.message = "Plan each 20-second round. Saved shadows replay your past actions."
        self.message_timer = 240

        self.show_ghost_attacks = True
        self.shake_enabled = True
        self.running = True

        self.menu_buttons = [
            MenuButton("Start Game", (WIDTH // 2 - 160, 254, 320, 58), "start"),
            MenuButton("Level Select", (WIDTH // 2 - 160, 324, 320, 58), "levels"),
            MenuButton("Settings", (WIDTH // 2 - 160, 394, 320, 58), "settings"),
            MenuButton("Quit", (WIDTH // 2 - 160, 464, 320, 58), "quit"),
        ]

    def begin_transition(self, callback, duration: int = 780) -> None:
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
        """第一关使用Lumina，第二关使用Noctis。"""
        if self.level_index == 0:
            return "lumina"
        if self.level_index == 1:
            return "noctis"
        return "lumina"

    def get_current_model(self) -> Optional[AnimatedModel]:
        return self.models.get(self.get_current_model_key())

    def load_level(self, index: int) -> None:
        self.level_index = index
        self.level = Level(LEVELS[self.level_index])
        self.player = Player(self.level.spawn)
        self.ghosts = []
        self.recording = []
        self.frame_in_round = 0
        self.round_number = 1
        self.level.reset_dynamic()
        self.camera = Camera()
        self.message = self.level.tip
        self.message_timer = 300
        self.state = "playing"

    def start_round(self, save_recording: bool) -> None:
        if save_recording and self.recording:
            if len(self.ghosts) < MAX_SHADOWS:
                frames = list(self.recording[:ROUND_FRAMES])
                self.ghosts.append(Ghost(frames, len(self.ghosts) + 1))
                self.message = f"Round saved as Shadow {len(self.ghosts)}."
            else:
                self.message = "Shadow limit reached. Round restarted without saving."
        else:
            self.message = "Round restarted. Current recording discarded."

        self.message_timer = 180
        self.recording = []
        self.frame_in_round = 0
        self.round_number += 1
        self.player.reset(self.level.spawn)
        self.level.reset_dynamic()
        for ghost in self.ghosts:
            ghost.update(0)

    def restart_round(self) -> None:
        self.start_round(save_recording=False)

    def clear_shadows(self) -> None:
        self.ghosts.clear()
        self.round_number = 1
        self.message = "All shadows cleared. Design a new strategy."
        self.message_timer = 180
        self.start_round(save_recording=False)
        self.round_number = 1

    def attack_hits(self, actors: List[ActorView]) -> None:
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
        for ghost in self.ghosts:
            ghost.update(self.frame_in_round)

        solids = self.level.solid_rects()

        keys = pygame.key.get_pressed()
        self.player.update(keys, attack_pressed, interact_pressed, solids, self.level.moving_platforms)

        actors = [self.player.view()] + [ghost.view() for ghost in self.ghosts]

        self.level.update_triggers_and_doors(actors)

        self.attack_hits(actors)
        solids_for_monsters = [p for p in self.level.platforms] + [d.rect for d in self.level.doors if not d.open]
        for monster in self.level.monsters:
            killed = monster.update(self.player.rect, solids_for_monsters)
            if killed:
                self.player.dead = True

        if self.player.rect.colliderect(self.level.exit_rect):
            if self.level_index + 1 < len(LEVELS):
                self.state = "level_complete"
                self.message = "Level complete! Press N for next level."
            else:
                self.state = "game_complete"
                self.message = "You cleared all prototype levels!"
            self.message_timer = 9999
            return

        if self.player.dead:
            self.camera.shake = 12
            self.start_round(save_recording=False)
            return

        self.recording.append(self.player.as_frame())
        self.frame_in_round += 1
        if self.frame_in_round >= ROUND_FRAMES:
            self.start_round(save_recording=True)
            return

        self.camera.update(self.player.rect, self.level.width, self.shake_enabled)
        if self.message_timer > 0:
            self.message_timer -= 1

    def draw_hud(self) -> None:
        remaining = max(0, ROUND_SECONDS - self.frame_in_round / FPS)
        panel = pygame.Rect(14, 12, 430, 92)
        draw_panel(self.screen, panel, 170)
        draw_text(self.screen, self.fonts["small"], f"Time: {remaining:04.1f}s / 20.0s", (30, 25), (245, 248, 255))
        draw_text(self.screen, self.fonts["small"], f"Round: {self.round_number}    Shadows: {len(self.ghosts)}/{MAX_SHADOWS}", (30, 48), (245, 248, 255))
        draw_text(self.screen, self.fonts["tiny"], "A/D move  Space jump  Mouse/J attack  E use  R retry  C clear  Esc pause", (30, 73), (197, 207, 229))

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

    def draw_lumina_attack_flash(self) -> None:
        """Screen micro flash disabled for both Lumina and Noctis."""
        return

    def draw_world(self) -> None:
        self.level.draw(self.screen, self.camera, self.fonts, self.assets)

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
        self.draw_lumina_attack_flash()

    def update_splash(self) -> None:
        if self.splash.update() and not self.transition_active:
            self.transition_to_state("menu", duration=900, sound="confirm")

    def draw_splash(self) -> None:
        self.splash.draw(self.screen, self.fonts)

    def handle_splash_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.running = False
            return
        if self.splash.handle_event(event) and not self.transition_active:
            self.transition_to_state("menu", duration=900, sound="confirm")

    def draw_title_shimmer(
        self,
        text: str,
        pos: Tuple[int, int],
        font: pygame.font.Font,
        color: Color = (249, 233, 225),
        shadow: Color = (219, 178, 91),
    ) -> None:
        """Draw title with an artistic serif style and faint golden afterimage."""
        title_font = self.fonts.get("title_art", font) if hasattr(self, "fonts") else font
        if text == "Shadow Echo":
            draw_art_title(self.screen, title_font, text, pos, color=(255, 238, 224), gold=shadow, spacing=4)
        else:
            draw_styled_text(self.screen, title_font, text, pos, color, shadow=shadow, center=True)

        # Small, soft gold glints only; no strong sweeping layer.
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
            rect = pygame.Rect(WIDTH // 2 - 310, 190 + i * 105, 620, 78)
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
            draw_text(self.screen, self.fonts["small"], data["tip"], (rect.x + 24, rect.y + 45), (227, 211, 208))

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
        """Unified visual-novel style modal used by pause, level clear and game clear screens."""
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
                "C   Clear all shadows",
                "M   Back to main menu",
                "S   Settings",
            ],
            footer="The echo waits in silence.",
            width=560,
            height=330,
        )

    def draw_level_complete_overlay(self) -> None:
        self.draw_vn_modal(
            "Level Complete",
            [
                "The gate opens beneath the echo of your past self.",
                "Press N for next level",
                "Press Esc for menu",
            ],
            footer="Another memory has been redeemed.",
            width=640,
            height=320,
        )

    def draw_game_complete_overlay(self) -> None:
        self.draw_vn_modal(
            "All Levels Cleared",
            [
                "Your shadows solved the echo.",
                "Self-redemption becomes self-growth.",
                "Press Esc for menu",
            ],
            footer="Thank you for playing Shadow Echo.",
            width=660,
            height=340,
        )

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
            for i, _data in enumerate(LEVELS):
                rect = pygame.Rect(WIDTH // 2 - 310, 190 + i * 105, 620, 78)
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
                self.restart_round()
            elif key == pygame.K_c:
                self.sounds.play_click()
                self.clear_shadows()
        elif self.state == "paused":
            if key in (pygame.K_ESCAPE, pygame.K_p):
                self.sounds.play_click()
                self.state = "playing"
            elif key == pygame.K_r:
                self.sounds.play_click()
                self.restart_round()
                self.state = "playing"
            elif key == pygame.K_c:
                self.sounds.play_click()
                self.clear_shadows()
                self.state = "playing"
            elif key == pygame.K_m:
                self.transition_to_state("menu", duration=620)
            elif key == pygame.K_s:
                self.transition_to_state("settings", duration=620)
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
                if event.type == pygame.QUIT:
                    self.running = False
                elif self.state == "splash":
                    self.handle_splash_event(event)
                elif self.state == "menu":
                    self.handle_menu_event(event)
                elif self.state == "level_select":
                    self.handle_level_select_event(event)
                elif self.state == "settings":
                    self.handle_settings_event(event)

                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_e:
                        interact_pressed = True
                    if event.key == pygame.K_j:
                        attack_pressed = True
                    self.handle_keydown_common(event.key)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    attack_pressed = True

            if self.state == "splash":
                self.update_splash()
            elif self.state == "playing":
                self.update_playing(attack_pressed, interact_pressed)

            self.update_transition()

            if self.state == "splash":
                self.draw_splash()
            elif self.state == "menu":
                self.draw_menu()
            elif self.state == "level_select":
                self.draw_level_select()
            elif self.state == "settings":
                self.draw_settings()
            elif self.state == "playing":
                self.draw_world()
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
