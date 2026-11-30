"""끝난 점검 기록(applied)이 새 버전 알림을 가리지 않는지 확인해요."""
import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("office_stale_review", Path(__file__).resolve().parents[1] / "payload/office.py")
o = importlib.util.module_from_spec(spec)
spec.loader.exec_module(o)


class StaleAppliedReview(unittest.TestCase):
    def info(self, review, latest, current="0.11.0"):
        with patch.object(o, "update_review_view", return_value=review), patch.object(o, "office_version", return_value=current), \
                patch.dict(o.UPDATE, {"latest": latest, "state": "idle", "message": None, "error": None}):
            return o.update_info()

    def applied(self, state="applied"):
        return {"id": "r1", "state": state, "version": "0.11.0", "can_restore": state == "applied", "message": "업데이트했어요"}

    def test_old_applied_record_does_not_hide_new_version(self):
        info = self.info(self.applied(), "0.11.2")
        self.assertTrue(info["available"])
        self.assertEqual(info["state"], "idle")
        self.assertNotIn("review", info)

    def test_old_restored_record_does_not_hide_new_version(self):
        self.assertNotIn("review", self.info(self.applied("restored"), "0.11.2"))

    def test_right_after_update_keeps_applied_and_restore(self):
        info = self.info(self.applied(), "0.11.0")
        self.assertFalse(info["available"])
        self.assertEqual(info["state"], "applied")
        self.assertTrue(info["review"]["can_restore"])

    def test_in_progress_review_still_shows_when_newer_exists(self):
        review = {"id": "r2", "state": "conflict", "version": "0.11.2", "message": "충돌"}
        info = self.info(review, "0.11.2")
        self.assertEqual(info["state"], "conflict")
        self.assertEqual(info["review"]["id"], "r2")


if __name__ == "__main__":
    unittest.main()
