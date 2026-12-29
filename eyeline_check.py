#!/usr/bin/env python3
"""Eyeline-direction checker for storyboard JSON (Lapis, 2026-12-29 drill).

The cut card already records WHO each person looks at. This checks the part
that field cannot see: WHICH WAY the eyes point on screen. Two reverse shots
can both say "looking at each other" while both faces point screen-right,
and the audience reads two people staring at the same off-screen thing.

Per shot:
  shot          id (unique)
  axis_side     "left" | "right" | "neutral"  (camera side of the action axis)
  crossing_shot true if this shot visibly crosses the axis (camera move /
                neutral re-establishing shot), excusing an axis flip
  people        {name: {screen_x 0..1, eye_y 0..1,
                        gaze_target: person name | "offscreen" | "camera",
                        gaze_dir: -1 (screen-left) | 0 (at camera) | 1 (screen-right),
                        offscreen_side: "left"|"right"  (only when target off-screen),
                        height_note: optional, e.g. "standing vs seated"}}
  intentional   optional [{rule, reason}] -- a declared break with a reason
                is reported as a note, not a break. No reason, no excuse.

Rules:
  direction   gaze_dir must point toward the target's screen position
              (in-frame), toward the declared offscreen_side, or be 0
              only for a camera/audience address.
  reverse     adjacent single-person shots of two people looking at each
              other must have opposite gaze_dir, or they are not facing
              each other on screen.
  eye_height  in such a reverse pair, eye_y differing by more than
              EYE_Y_MAX reads as one person looking over/under the other,
              unless either shot carries a height_note.
  axis        axis_side flipping left<->right between adjacent shots
              without a neutral shot between or crossing_shot on the
              later shot swaps everyone's screen side at once.

Exit codes: 0 = no breaks, 1 = breaks found, 2 = bad input.
Thresholds are starting hypotheses for human calibration, not textbook law.
"""
import json
import math
import sys

EYE_Y_MAX = 0.18
ALIGN_EPS = 0.05


def bad(msg):
    print(f"BAD INPUT: {msg}")
    sys.exit(2)


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        bad(f"{path}: {e}")
    shots = data.get("shots") if isinstance(data, dict) else None
    if not isinstance(shots, list) or not shots:
        bad("top level needs a non-empty 'shots' list")
    seen = set()
    for i, s in enumerate(shots):
        if not isinstance(s, dict):
            bad(f"shot #{i + 1} is not an object")
        sid = s.get("shot")
        if not isinstance(sid, (str, int)) or isinstance(sid, bool):
            bad(f"shot #{i + 1} missing usable 'shot' id")
        if sid in seen:
            bad(f"duplicate shot id {sid!r}")
        seen.add(sid)
        if s.get("axis_side") not in ("left", "right", "neutral"):
            bad(f"shot {sid}: axis_side must be left/right/neutral")
        if "crossing_shot" in s and not isinstance(s["crossing_shot"], bool):
            bad(f"shot {sid}: crossing_shot must be true/false")
        people = s.get("people")
        if not isinstance(people, dict) or not people:
            bad(f"shot {sid}: 'people' must be a non-empty object")
        for name, p in people.items():
            if not isinstance(p, dict):
                bad(f"shot {sid}: {name} is not an object")
            for field in ("screen_x", "eye_y"):
                if not is_num(p.get(field)) or not 0 <= p[field] <= 1:
                    bad(f"shot {sid}: {name}.{field} must be a number in 0..1")
            if p.get("gaze_dir") not in (-1, 0, 1) or isinstance(p.get("gaze_dir"), bool):
                bad(f"shot {sid}: {name}.gaze_dir must be -1, 0 or 1")
            if not isinstance(p.get("gaze_target"), str) or not p["gaze_target"]:
                bad(f"shot {sid}: {name}.gaze_target missing")
            if p["gaze_target"] == "offscreen" and p.get("offscreen_side") not in ("left", "right"):
                bad(f"shot {sid}: {name} looks offscreen but offscreen_side is not left/right")
        for item in s.get("intentional", []):
            if not isinstance(item, dict) or not item.get("rule") or not str(item.get("reason", "")).strip():
                bad(f"shot {sid}: intentional entries need rule and a non-empty reason")
    return shots


def check(shots):
    breaks, notes = [], []

    def report(shot, rule, msg):
        declared = [i for i in shot.get("intentional", []) if i["rule"] == rule]
        if declared:
            notes.append(f"shot {shot['shot']} [{rule}] declared: {msg} (reason: {declared[0]['reason']})")
        else:
            breaks.append(f"shot {shot['shot']} [{rule}] {msg}")

    for s in shots:
        people = s["people"]
        for name, p in people.items():
            target, d = p["gaze_target"], p["gaze_dir"]
            if target == "camera":
                if d != 0:
                    report(s, "direction", f"{name} addresses the camera but gaze_dir is {d}, not 0")
            elif target == "offscreen":
                want = -1 if p["offscreen_side"] == "left" else 1
                if d != want:
                    report(s, "direction",
                           f"{name} looks offscreen-{p['offscreen_side']} but gaze_dir is {d}")
            elif target in people:
                dx = people[target]["screen_x"] - p["screen_x"]
                if abs(dx) <= ALIGN_EPS:
                    if d != 0:
                        report(s, "direction",
                               f"{name} and {target} share screen_x, gaze_dir should be 0, is {d}")
                elif d != (1 if dx > 0 else -1):
                    report(s, "direction",
                           f"{name} looks at {target} who is screen-{'right' if dx > 0 else 'left'} "
                           f"of them, but gaze_dir is {d}")
            else:
                # Target is a person outside this frame: needs a declared side.
                if p.get("offscreen_side") not in ("left", "right"):
                    report(s, "direction",
                           f"{name} looks at {target}, who is not in frame, with no offscreen_side")
                else:
                    want = -1 if p["offscreen_side"] == "left" else 1
                    if d != want:
                        report(s, "direction",
                               f"{name} looks at off-frame {target} on the {p['offscreen_side']}, "
                               f"but gaze_dir is {d}")

    for prev, cur in zip(shots, shots[1:]):
        # Axis flip without a bridge.
        if {prev["axis_side"], cur["axis_side"]} == {"left", "right"} and not cur.get("crossing_shot"):
            report(cur, "axis",
                   f"axis_side flips {prev['axis_side']}->{cur['axis_side']} from shot "
                   f"{prev['shot']} with no neutral or crossing shot; screen sides swap")
        # Reverse pair: one person per shot, looking at each other.
        if len(prev["people"]) == 1 and len(cur["people"]) == 1:
            (a_name, a), = prev["people"].items()
            (b_name, b), = cur["people"].items()
            if a["gaze_target"] == b_name and b["gaze_target"] == a_name:
                if a["gaze_dir"] == 0 or b["gaze_dir"] == 0 or a["gaze_dir"] != -b["gaze_dir"]:
                    report(cur, "reverse",
                           f"{a_name} (shot {prev['shot']}, gaze_dir {a['gaze_dir']}) and {b_name} "
                           f"gaze_dir {b['gaze_dir']}: reverse shots must point opposite ways")
                if abs(a["eye_y"] - b["eye_y"]) > EYE_Y_MAX and not (
                        a.get("height_note") or b.get("height_note")):
                    report(cur, "eye_height",
                           f"eye_y {a_name} {a['eye_y']} vs {b_name} {b['eye_y']} differ by "
                           f"{abs(a['eye_y'] - b['eye_y']):.2f} (> {EYE_Y_MAX}) with no height_note")
    return breaks, notes


def main(argv):
    if len(argv) != 2:
        bad("usage: eyeline_check.py storyboard.json")
    shots = load(argv[1])
    breaks, notes = check(shots)
    for n in notes:
        print(f"NOTE {n}")
    for b in breaks:
        print(f"BREAK {b}")
    print(f"{len(shots)} shots, {len(breaks)} break(s), {len(notes)} declared note(s)")
    return 1 if breaks else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
