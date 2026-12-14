import unittest
from datetime import datetime

from main import parse_line, Reading


class TestParseLine(unittest.TestCase):

    def test_valid_line_gives_a_reading(self):
        reading, reason = parse_line("2026-11-30T08:00:00Z,dev-01,temperature,21.25")
        self.assertIsNone(reason)
        self.assertEqual(reading, Reading(datetime(2026, 11, 30, 8, 0, 0), "dev-01", "temperature", 21.25))

    def test_too_many_fields_is_rejected(self):
        reading, reason = parse_line("2026-11-30T08:00:00Z,dev-01,temperature,21.25,extra")
        self.assertIsNone(reading)
        self.assertEqual(reason, "wrong number of fields")

    def test_invalid_timestamp_is_rejected(self):
        reading, reason = parse_line("2026-13-45T08:00:00Z,dev-01,temperature,21.25")
        self.assertIsNone(reading)
        self.assertEqual(reason, "invalid timestamp")

    def test_no_device_id_is_rejected(self):
        reading, reason = parse_line("2026-11-30T08:00:00Z,,temperature,21.25")
        self.assertIsNone(reading)
        self.assertEqual(reason, "empty device_id")

    def test_invalid_sensor_type_is_rejected(self):
        reading, reason = parse_line("2026-11-30T08:00:00Z,dev-01,pressure,21.25")
        self.assertIsNone(reading)
        self.assertEqual(reason, "invalid sensor_type")

    def test_invalid_value_is_rejected(self):
        reading, reason = parse_line("2026-11-30T08:00:00Z,dev-01,temperature,abcd")
        self.assertIsNone(reading)
        self.assertEqual(reason, "invalid value")

    def test_non_finite_value_is_rejected(self):
        reading, reason = parse_line("2026-11-30T08:00:00Z,dev-01,temperature,nan")
        self.assertIsNone(reading)
        self.assertEqual(reason, "invalid value")

    def test_not_enough_fields_is_rejected(self):
        reading, reason = parse_line("2026-11-30T08:00:00Z,dev-01,temperature")
        self.assertIsNone(reading)
        self.assertEqual(reason, "wrong number of fields")

    def test_sensor_type_is_case_insensitive(self):
        reading, reason = parse_line("2026-11-30T08:00:00Z,dev-01,TEMPERATURE,21.25")
        self.assertIsNone(reason)
        self.assertEqual(reading.sensor_type, "temperature")

    def test_device_id_is_stripped_of_whitespace(self):
        reading, reason = parse_line("2026-11-30T08:00:00Z,  dev-01  ,temperature,21.25")
        self.assertIsNone(reason)
        self.assertEqual(reading.device_id, "dev-01")

    def test_device_id_with_only_whitespace_is_rejected(self):
        reading, reason = parse_line("2026-11-30T08:00:00Z,   ,temperature,21.25")
        self.assertIsNone(reading)
        self.assertEqual(reason, "empty device_id")

    def test_date_only_is_rejected(self):
        reading, reason = parse_line("2026-11-30,dev-01,temperature,21.25")
        self.assertIsNone(reading)
        self.assertEqual(reason, "invalid timestamp")

    def test_value_with_leading_and_trailing_whitespace_is_accepted(self):
        reading, reason = parse_line("2026-11-30T08:00:00Z,dev-01,temperature,  21.25  ")
        self.assertIsNone(reason)
        self.assertEqual(reading.value, 21.25)

    
    
if __name__ == "__main__":
    unittest.main()