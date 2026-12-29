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
  movement_note optional explanation that people physically changed places
                into this shot, excusing an actual screen-order flip
  people        {name: {screen_x 0..1, eye_y 0..1,
                        gaze_target: person name | "offscreen" | "camera",
                        gaze_dir: -1 (screen-left) | 0 (at camera) | 1 (screen-right),
                        offscreen_side: "left"|"right"  (only when target off-screen),
                        height_note: optional, e.g. "standing vs seated"}}
  intentional   optional [{rule, person, reason}] -- a declared break for
                that person is reported as a note, not a break. Each entry
                excuses at most one break. No person/reason, no excuse.

Rules:
  direction   gaze_dir must point toward the target's screen position
              (in-frame), toward the declared offscreen_side, or be 0
              only for a camera/audience address.
  reverse     adjacent single-person shots of two people looking at each
              other must have opposite gaze_dir, or they are not facing
              each other on screen.
  eye_height  in a reverse pair, or when two people in the same frame look
              at each other, eye_y differing by more than EYE_Y_MAX reads
              as one person looking over/under the other, unless either
              person carries a height_note.
  axis        axis_side flipping left<->right between adjacent shots
              without a neutral shot between or crossing_shot on the
              later shot swaps everyone's screen side at once. The same
              applies when the declared side stays put but a pair who are
              in both shots actually swap relative screen order, unless
              a neutral/crossing shot bridges it or movement_note says
              the people themselves changed places.

Exit codes: 0 = no breaks, 1 = breaks found, 2 = bad input.
Thresholds are starting hypotheses for human calibration, not textbook law.
"""
import itertools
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
        if "movement_note" in s and not (
                isinstance(s["movement_note"], str) and s["movement_note"].strip()):
            bad(f"shot {sid}: movement_note must be a non-empty string")
        people = s.get("people")
        if not isinstance(people, dict) or not people:
            bad(f"shot {sid}: 'people' must be a non-empty object")
        for name, p in people.items():
            if not isinstance(p, dict):
                bad(f"shot {sid}: {name} is not an object")
            for field in ("screen_x", "eye_y"):
                if not is_num(p.get(field)) or not 0 <= p[field] <= 1:
                    bad(f"shot {sid}: {name}.{field} must be a number in 0..1")
            if not isinstance(p.get("gaze_dir"), int) or isinstance(p.get("gaze_dir"), bool) \
                    or p["gaze_dir"] not in (-1, 0, 1):
                bad(f"shot {sid}: {name}.gaze_dir must be integer -1, 0 or 1")
            if "height_note" in p and not (
                    isinstance(p["height_note"], str) and p["height_note"].strip()):
                bad(f"shot {sid}: {name}.height_note must be a non-empty string")
            if not isinstance(p.get("gaze_target"), str) or not p["gaze_target"]:
                bad(f"shot {sid}: {name}.gaze_target missing")
            if p["gaze_target"] == "offscreen" and p.get("offscreen_side") not in ("left", "right"):
                bad(f"shot {sid}: {name} looks offscreen but offscreen_side is not left/right")
        if not isinstance(s.get("intentional", []), list):
            bad(f"shot {sid}: intentional must be a list")
        for item in s.get("intentional", []):
            if (not isinstance(item, dict)
                    or item.get("rule") not in ("direction", "reverse", "eye_height", "axis")
                    or not isinstance(item.get("person"), str) or not item["person"].strip()
                    or not isinstance(item.get("reason"), str) or not item["reason"].strip()):
                bad(f"shot {sid}: intentional entries need a valid rule name, person "
                    "and a non-empty string reason")
    return shots


def check(shots):
    breaks, notes = [], []

    used_intentional = set()

    def report(shot, rule, msg, people=()):
        declared = None
        for idx, item in enumerate(shot.get("intentional", [])):
            key = (id(shot), idx)
            if key in used_intentional:
                continue
            if item["rule"] == rule and item["person"] in people:
                declared = item
                used_intentional.add(key)
                break
        if declared:
            notes.append(
                f"shot {shot['shot']} [{rule}] declared for {declared['person']}: "
                f"{msg} (reason: {declared['reason']})")
        else:
            breaks.append(f"shot {shot['shot']} [{rule}] {msg}")

    for s in shots:
        people = s["people"]
        for name, p in people.items():
            target, d = p["gaze_target"], p["gaze_dir"]
            if target == "camera":
                if d != 0:
                    report(s, "direction",
                           f"{name} addresses the camera but gaze_dir is {d}, not 0",
                           people=(name,))
            elif target == "offscreen":
                want = -1 if p["offscreen_side"] == "left" else 1
                if d != want:
                    report(s, "direction",
                           f"{name} looks offscreen-{p['offscreen_side']} but gaze_dir is {d}",
                           people=(name,))
            elif target in people:
                dx = people[target]["screen_x"] - p["screen_x"]
                if abs(dx) <= ALIGN_EPS:
                    if d != 0:
                        report(s, "direction",
                               f"{name} and {target} share screen_x, gaze_dir should be 0, is {d}",
                               people=(name,))
                elif d != (1 if dx > 0 else -1):
                    report(s, "direction",
                           f"{name} looks at {target} who is screen-{'right' if dx > 0 else 'left'} "
                           f"of them, but gaze_dir is {d}",
                           people=(name,))
            else:
                # Target is a person outside this frame: needs a declared side.
                if p.get("offscreen_side") not in ("left", "right"):
                    report(s, "direction",
                           f"{name} looks at {target}, who is not in frame, with no offscreen_side",
                           people=(name,))
                else:
                    want = -1 if p["offscreen_side"] == "left" else 1
                    if d != want:
                        report(s, "direction",
                               f"{name} looks at off-frame {target} on the {p['offscreen_side']}, "
                               f"but gaze_dir is {d}",
                               people=(name,))

        # Same-frame mutual gaze: horizontal eyes cannot meet across a
        # large eye-height gap, even though this is not a reverse pair.
        for a_name, b_name in itertools.combinations(sorted(people), 2):
            a, b = people[a_name], people[b_name]
            if a["gaze_target"] != b_name or b["gaze_target"] != a_name:
                continue
            if abs(a["eye_y"] - b["eye_y"]) > EYE_Y_MAX and not (
                    a.get("height_note") or b.get("height_note")):
                report(s, "eye_height",
                       f"same-frame mutual gaze: eye_y {a_name} {a['eye_y']} vs "
                       f"{b_name} {b['eye_y']} differ by "
                       f"{abs(a['eye_y'] - b['eye_y']):.2f} (> {EYE_Y_MAX}) "
                       f"with no height_note",
                       people=(a_name, b_name))

    for prev, cur in zip(shots, shots[1:]):
        # Declared axis flip without a bridge.
        declared_flip = {prev["axis_side"], cur["axis_side"]} == {"left", "right"}
        if declared_flip and not cur.get("crossing_shot"):
            report(cur, "axis",
                   f"axis_side flips {prev['axis_side']}->{cur['axis_side']} from shot "
                   f"{prev['shot']} with no neutral or crossing shot; screen sides swap",
                   people=tuple(cur["people"]))
        elif not declared_flip and "neutral" not in (
                prev["axis_side"], cur["axis_side"]) and not cur.get("movement_note"):
            # crossing_shot only excuses a declared axis flip (camera really
            # crossed, axis_side changed). With axis_side unchanged, an
            # actual order flip is people changing places: movement_note
            # is the excuse, crossing_shot cannot swallow it.
            # Do not merely trust axis_side: if the same pair are in both
            # shots and their relative screen order flips, the audience
            # sees the same swap whether the camera crossed or the form
            # was filled in wrong. A movement_note is the honest excuse
            # when the people themselves changed places.
            common = sorted(set(prev["people"]) & set(cur["people"]))
            for a_name, b_name in itertools.combinations(common, 2):
                prev_dx = prev["people"][b_name]["screen_x"] - prev["people"][a_name]["screen_x"]
                cur_dx = cur["people"][b_name]["screen_x"] - cur["people"][a_name]["screen_x"]
                if abs(prev_dx) > ALIGN_EPS and abs(cur_dx) > ALIGN_EPS and (
                        (prev_dx > 0) != (cur_dx > 0)):
                    report(cur, "axis",
                           f"{a_name}/{b_name} relative screen order flips from shot "
                           f"{prev['shot']} ({a_name} screen-{'left' if prev_dx > 0 else 'right'} "
                           f"of {b_name}) to shot {cur['shot']} ({a_name} screen-"
                           f"{'left' if cur_dx > 0 else 'right'} of {b_name}) with no "
                           f"neutral/crossing shot or movement_note",
                           people=(a_name, b_name))
        # Reverse pair: one person per shot, looking at each other.
        if len(prev["people"]) == 1 and len(cur["people"]) == 1:
            (a_name, a), = prev["people"].items()
            (b_name, b), = cur["people"].items()
            if a["gaze_target"] == b_name and b["gaze_target"] == a_name:
                if a["gaze_dir"] == 0 or b["gaze_dir"] == 0 or a["gaze_dir"] != -b["gaze_dir"]:
                    report(cur, "reverse",
                           f"{a_name} (shot {prev['shot']}, gaze_dir {a['gaze_dir']}) and {b_name} "
                           f"gaze_dir {b['gaze_dir']}: reverse shots must point opposite ways",
                           people=(a_name, b_name))
                if abs(a["eye_y"] - b["eye_y"]) > EYE_Y_MAX and not (
                        a.get("height_note") or b.get("height_note")):
                    report(cur, "eye_height",
                           f"eye_y {a_name} {a['eye_y']} vs {b_name} {b['eye_y']} differ by "
                           f"{abs(a['eye_y'] - b['eye_y']):.2f} (> {EYE_Y_MAX}) with no height_note",
                           people=(a_name, b_name))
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
