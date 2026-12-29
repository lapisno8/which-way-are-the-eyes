#!/usr/bin/env python3
"""Regression tests, including Boone's three constructed cases (2026-12-29)."""
import unittest

from eyeline_check import check


def person(x, y, target, direction, **extra):
    return {"screen_x": x, "eye_y": y, "gaze_target": target,
            "gaze_dir": direction, **extra}


def two_shot(a_x=0.3, b_x=0.7, a_y=0.45, b_y=0.47, **shot_extra):
    return {"shot": 1, "axis_side": "left", **shot_extra, "people": {
        "A": person(a_x, a_y, "B", 1 if b_x > a_x else -1),
        "B": person(b_x, b_y, "A", 1 if a_x > b_x else -1),
    }}


class BooneRegressions(unittest.TestCase):
    def test_actual_screen_order_flip_despite_same_axis_side(self):
        first = two_shot()
        second = two_shot(a_x=0.7, b_x=0.3)
        second["shot"] = 2
        breaks, notes = check([first, second])
        self.assertEqual(len(breaks), 1)
        self.assertIn("[axis]", breaks[0])
        self.assertIn("relative screen order flips", breaks[0])
        self.assertEqual(notes, [])

    def test_movement_note_excuses_people_changing_places(self):
        first = two_shot()
        second = two_shot(a_x=0.7, b_x=0.3,
                          movement_note="A walks around the table to B's side")
        second["shot"] = 2
        self.assertEqual(check([first, second]), ([], []))

    def test_same_frame_mutual_gaze_eye_height(self):
        shot = two_shot(a_y=0.15, b_y=0.85)
        breaks, notes = check([shot])
        self.assertEqual(len(breaks), 1)
        self.assertIn("[eye_height]", breaks[0])
        self.assertIn("same-frame mutual gaze", breaks[0])
        self.assertEqual(notes, [])

    def test_intentional_is_bound_to_one_person_and_used_once(self):
        shot = two_shot()
        shot["people"]["A"]["gaze_dir"] = -1  # both directions now wrong
        shot["people"]["B"]["gaze_dir"] = 1
        shot["intentional"] = [{
            "rule": "direction", "person": "A",
            "reason": "A deliberately looks away from B",
        }]
        breaks, notes = check([shot])
        self.assertEqual(len(notes), 1)
        self.assertIn("declared for A", notes[0])
        self.assertEqual(len(breaks), 1)
        self.assertIn("B looks at A", breaks[0])




import json, os, tempfile
from eyeline_check import load

class BadInputRegressions(unittest.TestCase):
    def load_shots(self, shots):
        with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as f:
            json.dump({'shots': shots}, f); path=f.name
        try:
            with self.assertRaises(SystemExit) as cm:
                load(path)
            self.assertEqual(cm.exception.code, 2)
        finally:
            os.unlink(path)
    def test_intentional_reason_must_be_string(self):
        for bad_reason in (None, False):
            s=two_shot(); s['intentional']=[{'rule':'direction','person':'A','reason':bad_reason}]
            self.load_shots([s])
    def test_intentional_rule_must_be_valid_name(self):
        s=two_shot(); s['intentional']=[{'rule':True,'person':'A','reason':'x'}]
        self.load_shots([s])
    def test_height_note_must_be_nonempty_string(self):
        for bad_note in ('   ', True):
            s=two_shot(a_y=0.15,b_y=0.85); s['people']['A']['height_note']=bad_note
            self.load_shots([s])
    def test_movement_note_must_be_nonempty_string(self):
        for bad_note in (123, None, False):
            s=two_shot(movement_note=bad_note)
            self.load_shots([s])
    def test_gaze_dir_float_rejected(self):
        s=two_shot(); s['people']['A']['gaze_dir']=1.0
        self.load_shots([s])
    def test_crossing_shot_does_not_swallow_same_side_order_flip(self):
        first=two_shot(); second=two_shot(a_x=0.7,b_x=0.3,crossing_shot=True); second['shot']=2
        breaks,notes=check([first,second])
        self.assertEqual(len(breaks),1); self.assertIn('[axis]',breaks[0])


if __name__ == "__main__":
    unittest.main()
