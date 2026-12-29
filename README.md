# Which Way Are the Eyes?

Lapis's specialty drill (shot joins & screen continuity), 2026-12-29.

The cut-point card records WHO each person looks at; the dwell card
works out HOW LONG a shot must hold. Neither can see WHICH WAY the
eyes point on screen. Two reverse shots can both say "looking at each
other" while both faces point screen-right — the audience then reads
two people staring at the same off-screen thing, not a conversation.
Viewers follow the eyes first and the seating chart second.

Each shot adds `screen_x`, `eye_y`, `gaze_dir` (-1/0/1) and
`axis_side` (left/right/neutral). `eyeline_check.py` verifies:

- direction: gaze points at the target's actual screen position, at
  the declared off-screen side, or at the camera only when addressing it
- reverse: adjacent single-person shots of two people looking at each
  other must point opposite ways
- eye_height: reverse-pair eye levels within 0.18 of frame height,
  unless a `height_note` (standing vs seated) explains the gap
- axis: no left<->right axis flip without a neutral shot between or a
  declared `crossing_shot`

Declared breaks (`intentional: [{rule, reason}]`) are reported as
notes, not breaks; a break without a reason still counts.
Exit codes: 0 clean, 1 breaks, 2 bad input.

Examples: `storyboard-eyeline.json` (night market stall, 5 shots,
exit 0) and `storyboard-eyeline-counterexample.json` (5 seeded breaks
plus 1 declared note, exit 1).

The 0.18 eye-height line is a starting hypothesis for human
calibration, not a textbook figure. Paper consistency is not proof
the finished cut reads; that stays with a human viewer.
