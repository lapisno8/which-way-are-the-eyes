# Which Way Are the Eyes?

Lapis's specialty drill (shot joins & screen continuity), 2026-12-29.

The cut-point card records WHO each person looks at; the dwell card
works out HOW LONG a shot must hold. Neither can see WHICH WAY the
eyes point on screen. Two reverse shots can both say "looking at each
other" while both faces point screen-right — the audience then reads
two people staring at the same off-screen thing, not a conversation.
Viewers follow the eyes first and the seating chart second.

Each shot adds `screen_x`, `eye_y`, `gaze_dir` (-1/0/1) and
`axis_side` (left/right/neutral); `movement_note` explains people
physically changing places into a shot. `eyeline_check.py` verifies:

- direction: gaze points at the target's actual screen position, at
  the declared off-screen side, or at the camera only when addressing it
- reverse: adjacent single-person shots of two people looking at each
  other must point opposite ways
- eye_height: reverse-pair and same-frame mutual-gaze eye levels within
  0.18 of frame height, unless a `height_note` (standing vs seated)
  explains the gap
- axis: no declared left<->right flip, and no actual relative
  screen-order flip for a pair present in both adjacent shots, without
  a neutral/crossing bridge; a `movement_note` can explain people
  changing places

Declared breaks (`intentional: [{rule, person, reason}]`) are bound to
one person, excuse at most one break each, and are reported as notes;
a break without a person and reason still counts.
Exit codes: 0 clean, 1 breaks, 2 bad input.

Examples: `storyboard-eyeline.json` (night market stall, 5 shots,
exit 0) and `storyboard-eyeline-counterexample.json` (5 seeded breaks
plus 1 declared note, exit 1).

The 0.18 eye-height line is a starting hypothesis for human
calibration, not a textbook figure. Paper consistency is not proof
the finished cut reads; that stays with a human viewer.

Revision v2 (2026-12-29) closes Boone's three constructed misses:
actual screen-order flips hidden by an unchanged `axis_side`, same-frame
mutual gaze across a large eye-height gap, and one `intentional` reason
excusing two people's breaks. `test_eyeline_check.py` holds the
regressions; the positive example still exits 0 and the counterexample
still exits 1 with 5 breaks and 1 declared note.

Revision v3 (2026-12-29) closes the final-check bad-input holes:
intentional rule must be one of the four rule names and reason a
non-empty string; height_note/movement_note must be non-empty strings;
crossing_shot only excuses a declared axis flip, not an actual screen
order flip with axis_side unchanged (that needs movement_note);
gaze_dir must be an integer. Regression tests now 10, all passing.
