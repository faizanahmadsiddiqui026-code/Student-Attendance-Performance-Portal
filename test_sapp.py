import unittest
from datetime import date, timedelta
from sapp import (attendance_percentage, is_defaulter, validate_marks, can_edit_attendance,
                  Database, AttendanceService, MarksService, AccessDenied)

TODAY = date(2026, 11, 20)


# ===================== UNIT TESTS =====================
class TestAttendanceMath(unittest.TestCase):
    def test_CA_01_below_threshold(self):
        pct = attendance_percentage(17, 24)
        self.assertEqual(pct, 70.83)
        self.assertTrue(is_defaulter(pct))

    def test_CA_02_exactly_at_threshold(self):
        pct = attendance_percentage(18, 24)
        self.assertEqual(pct, 75.00)
        self.assertFalse(is_defaulter(pct))

    def test_CA_03_just_below_threshold(self):
        self.assertTrue(is_defaulter(attendance_percentage(74, 100)))

    def test_CA_04_just_above_threshold(self):
        self.assertFalse(is_defaulter(attendance_percentage(76, 100)))

    def test_CA_05_no_classes_held(self):
        self.assertEqual(attendance_percentage(0, 0), 0.0)

    def test_CA_06_full_attendance(self):
        self.assertEqual(attendance_percentage(24, 24), 100.0)

    def test_CA_07_attended_more_than_held(self):
        with self.assertRaises(ValueError):
            attendance_percentage(25, 24)


class TestMarksValidation(unittest.TestCase):
    def test_MK_01_valid_marks(self):
        self.assertEqual(validate_marks(24, 30), 24.0)

    def test_MK_02_maximum_marks(self):
        self.assertEqual(validate_marks(30, 30), 30.0)

    def test_MK_03_zero_marks(self):
        self.assertEqual(validate_marks(0, 30), 0.0)

    def test_MK_04_above_maximum(self):
        with self.assertRaises(ValueError):
            validate_marks(31, 30)

    def test_MK_05_negative_marks(self):
        with self.assertRaises(ValueError):
            validate_marks(-1, 30)

    def test_MK_06_non_numeric_marks(self):
        with self.assertRaises(ValueError):
            validate_marks("abc", 30)


class TestEditWindow(unittest.TestCase):
    def test_AT_04_seven_days_old_allowed(self):
        self.assertTrue(can_edit_attendance(TODAY - timedelta(days=7), TODAY))

    def test_AT_05_eight_days_old_rejected(self):
        self.assertFalse(can_edit_attendance(TODAY - timedelta(days=8), TODAY))

    def test_future_date_rejected(self):
        self.assertFalse(can_edit_attendance(TODAY + timedelta(days=1), TODAY))


# ===================== INTEGRATION TESTS =====================
class BaseCase(unittest.TestCase):
    def setUp(self):
        self.db = Database()
        self.db.course_teacher["C1"] = "T1"
        self.db.enrolled["C1"] = {"S1", "S2", "S3"}
        self.db.assessments["A1"] = ("C1", 30)
        self.att = AttendanceService(self.db, TODAY)
        self.marks = MarksService(self.db)


class TestAttendanceFlow(BaseCase):
    def test_AT_01_mark_attendance_saved(self):
        self.att.mark("T1", "C1", TODAY, {"S1": "P", "S2": "P", "S3": "A"})
        self.assertEqual(len(self.db.attendance), 3)

    def test_AT_02_duplicate_submission_updates(self):
        self.att.mark("T1", "C1", TODAY, {"S1": "P", "S2": "P", "S3": "A"})
        self.att.mark("T1", "C1", TODAY, {"S1": "P", "S2": "P", "S3": "P"})
        self.assertEqual(len(self.db.attendance), 3)
        self.assertEqual(self.db.attendance[("C1", "S3", TODAY)], "P")

    def test_AT_03_teacher_not_assigned(self):
        with self.assertRaises(AccessDenied):
            self.att.mark("T2", "C1", TODAY, {"S1": "P"})
        self.assertEqual(len(self.db.attendance), 0)

    def test_AT_05_edit_after_eight_days_rejected(self):
        with self.assertRaises(ValueError):
            self.att.mark("T1", "C1", TODAY - timedelta(days=8), {"S1": "P"})

    def test_not_enrolled_student_rejected(self):
        with self.assertRaises(ValueError):
            self.att.mark("T1", "C1", TODAY, {"S9": "P"})

    def test_CA_01_percentage_through_service(self):
        start = TODAY - timedelta(days=30)
        for i in range(24):                       # 24 classes, S1 present in 17
            day = start + timedelta(days=i)
            att = AttendanceService(self.db, day)
            att.mark("T1", "C1", day, {"S1": "P" if i < 17 else "A", "S2": "P", "S3": "P"})
        result = self.att.summary("C1", "S1")
        self.assertEqual(result, {"attended": 17, "held": 24, "percentage": 70.83, "defaulter": True})

    def test_VR_05_defaulter_list(self):
        start = TODAY - timedelta(days=3)
        for i in range(4):                        # 4 classes: S3 present only once
            day = start + timedelta(days=i)
            self.att.mark("T1", "C1", day, {"S1": "P", "S2": "P", "S3": "P" if i == 0 else "A"})
        self.assertEqual(self.att.defaulters("C1"), ["S3"])


class TestMarksFlow(BaseCase):
    def test_MK_01_marks_saved(self):
        self.marks.enter("T1", "A1", "S1", 24)
        self.assertEqual(self.db.marks[("A1", "S1")], 24.0)

    def test_MK_04_above_maximum_not_saved(self):
        with self.assertRaises(ValueError):
            self.marks.enter("T1", "A1", "S1", 31)
        self.assertNotIn(("A1", "S1"), self.db.marks)

    def test_MK_07_teacher_not_assigned(self):
        with self.assertRaises(AccessDenied):
            self.marks.enter("T2", "A1", "S1", 20)

    def test_MK_08_update_recalculates_total(self):
        self.marks.enter("T1", "A1", "S1", 24)
        self.assertEqual(self.marks.total_percentage("C1", "S1"), 80.0)
        self.marks.enter("T1", "A1", "S1", 27)
        self.assertEqual(self.marks.total_percentage("C1", "S1"), 90.0)

    def test_not_enrolled_student_rejected(self):
        with self.assertRaises(ValueError):
            self.marks.enter("T1", "A1", "S9", 10)


if __name__ == "__main__":
    unittest.main(verbosity=2)
