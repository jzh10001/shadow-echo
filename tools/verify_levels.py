"""Static structural checks for Shadow Echo levels.

Run: python tools/verify_levels.py
Exits non-zero and prints failures if any hard level-design rule is violated.
These checks catch gross coordinate mistakes; subtle tuning (combat window,
sword-gap margins, lift timing) still requires manual playtest per the spec.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from shadow_echo import LEVELS


def trigger_rects(level):
    rects = {}
    for p in level.get("plates", []):
        rects[p["id"]] = p["rect"]
    for b in level.get("buttons", []):
        rects[b["id"]] = b["rect"]
    for ec in level.get("engineer_consoles", []):
        rects[ec["id"]] = ec["rect"]
    for ip in level.get("item_pedestals", []):
        rects[ip["id"]] = ip["rect"]
    return rects


def check_level(level):
    errors = []
    name = level["name"]
    trig = trigger_rects(level)

    for door in level.get("doors", []):
        dx, dy, dw, dh = door["rect"]
        for tid in door["requires"]:
            if tid not in trig:
                errors.append(f"{name}: door {door.get('name')} requires '{tid}' which does not exist")
                continue
            tx = trig[tid][0]
            if tx >= dx:
                errors.append(f"{name}: trigger '{tid}' x={tx} is not before door x={dx}")
        # classify by whether the door reaches the floor, not by its top
        bottom = dy + dh
        if bottom >= 560:  # ground door: must start high enough to not be jumped over
            if dy > 200:
                errors.append(f"{name}: ground door {door.get('name')} top y={dy} too low (need <=200)")
        else:  # elevated door: must be tall enough to not be jumped over from its ledge
            if dh < 145:
                errors.append(f"{name}: elevated door {door.get('name')} too short (h={dh}, need >=145)")

    for m in level.get("monsters", []):
        mx, my, mw, mh = m["rect"]
        if mh < 145 or my > 440:
            errors.append(f"{name}: monster at x={mx} jumpable (h={mh}, top={my}; need h>=145, top<=440)")

    ex = level["exit"][0]
    if not (0 <= ex <= level["width"]):
        errors.append(f"{name}: exit x={ex} outside width={level['width']}")

    return errors


def main():
    all_errors = []
    for level in LEVELS:
        all_errors.extend(check_level(level))
    if all_errors:
        print("LEVEL VERIFICATION FAILED:")
        for e in all_errors:
            print("  -", e)
        sys.exit(1)
    print(f"OK: {len(LEVELS)} levels passed structural checks.")


if __name__ == "__main__":
    main()
