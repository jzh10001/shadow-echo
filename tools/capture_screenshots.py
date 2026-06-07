"""Capture actual game screenshots using the real display driver.

A small pygame window opens briefly while screenshots are taken, then closes.
"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame
pygame.init()

from shadow_echo import Game, LEVELS, WIDTH, HEIGHT, ROLE_WARRIOR, ROLE_SCOUT, ROLE_ENGINEER, ROLES

OUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/screenshots"
os.makedirs(OUT, exist_ok=True)

# Create a real window (hidden-ish — small, then resize)
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Shadow Echo — screenshot capture")

def save(name):
    pygame.image.save(screen, os.path.join(OUT, name))
    print(f"  saved {name}")

def pump():
    """Process events so pygame doesn't freeze."""
    pygame.event.pump()
    pygame.display.flip()
    time.sleep(0.05)

print("Creating Game instance...")
g = Game()
pump()

# ── 1. Splash ──
print("\n[1/13] Splash screen")
g.splash.draw(screen, g.fonts)
pygame.display.flip(); save("01_splash.png"); pump()

# ── 2. Intro slide 1 ──
print("[2/13] Intro Slide 1")
g.state = "intro"
g.draw_intro()
pygame.display.flip(); save("02_intro_slide1.png"); pump()

# ── 3. Intro slide 3 ──
print("[3/13] Intro Slide 3")
g.intro.current = 2
g.intro.paragraph_index = 0
g.draw_intro()
pygame.display.flip(); save("03_intro_slide3.png"); pump()

# ── 4. Main menu ──
print("[4/13] Main menu")
g.state = "menu"
g.draw_menu()
pygame.display.flip(); save("04_menu.png"); pump()

# ── 5. Level select ──
print("[5/13] Level select")
g.state = "level_select"
g.draw_level_select()
pygame.display.flip(); save("05_level_select.png"); pump()

# ── 6. Settings ──
print("[6/13] Settings")
g.state = "settings"
g.draw_settings()
pygame.display.flip(); save("06_settings.png"); pump()

# ── 7. Level 1 — role select overlay ──
print("[7/13] Role select")
g.load_level(0)
g.state = "playing"
g.choosing_role = True
g.draw_world()
g.draw_role_select()
pygame.display.flip(); save("07_role_select.png"); pump()

# ── 8. Level 1 — gameplay ──
print("[8/13] Level 1 gameplay")
g.select_role(ROLE_WARRIOR)
g.player.rect.topleft = (200, 500)
g.player.x = 200; g.player.y = 500
g.camera.update(g.player.rect, g.level.width)
g.frame_in_round = 150
g.draw_world()
pygame.display.flip(); save("08_gameplay_l1.png"); pump()

# ── 9. Level 2 gameplay ──
print("[9/13] Level 2 gameplay")
g.load_level(1)
g.choosing_role = False
g.select_role(ROLE_SCOUT)
g.player.rect.topleft = (200, 500)
g.player.x = 200; g.player.y = 500
g.camera.update(g.player.rect, g.level.width)
g.frame_in_round = 200
g.draw_world()
pygame.display.flip(); save("09_gameplay_l2.png"); pump()

# ── 10. Level 3 gameplay ──
print("[10/13] Level 3 gameplay")
g.load_level(2)
g.choosing_role = False
g.select_role(ROLE_ENGINEER)
g.player.rect.topleft = (200, 500)
g.player.x = 200; g.player.y = 500
g.camera.update(g.player.rect, g.level.width)
g.frame_in_round = 100
g.draw_world()
pygame.display.flip(); save("10_gameplay_l3.png"); pump()

# ── 11. Pause ──
print("[11/13] Pause screen")
g.state = "paused"
g.draw_world()
g.draw_pause()
pygame.display.flip(); save("11_pause.png"); pump()

# ── 12. Level complete ──
print("[12/13] Level complete")
g.state = "level_complete"
g.message = "Level complete! Press N for next level."
g.message_timer = 9999
g.draw_world()
g.draw_level_complete_overlay()
pygame.display.flip(); save("12_level_complete.png"); pump()

# ── 13. Game complete ──
print("[13/13] Game complete")
g.state = "game_complete"
g.message = "You cleared all prototype levels!"
g.draw_world()
g.draw_game_complete_overlay()
pygame.display.flip(); save("13_game_complete.png"); pump()

print(f"\nAll 13 screenshots saved to {OUT}/")
pygame.quit()
