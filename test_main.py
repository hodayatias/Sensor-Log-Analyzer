import unittest
from datetime import datetime

from main import find_jumps, is_in_range, parse_line, Reading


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

def make_reading(sensor_type, value):
    return Reading(datetime(2026, 11, 30, 8, 0, 0), "dev-01", sensor_type, value)

class TestIsInRange(unittest.TestCase):

    def test_temperature_in_range(self):
        reading = make_reading("temperature", 20.0)
        self.assertTrue(is_in_range(reading))

    def test_temperature_below_range(self):
        reading = make_reading("temperature", -50.0)
        self.assertFalse(is_in_range(reading))

    def test_temperature_above_range(self):
        reading = make_reading("temperature", 90.0)
        self.assertFalse(is_in_range(reading))

    def test_temperature_at_lower_limit(self):
        reading = make_reading("temperature", -40.0)
        self.assertTrue(is_in_range(reading))

    def test_temperature_at_upper_limit(self):
        reading = make_reading("temperature", 85.0)
        self.assertTrue(is_in_range(reading))

    def test_humidity_in_range(self):
        reading = make_reading("humidity", 50.0)
        self.assertTrue(is_in_range(reading))

    def test_humidity_below_range(self):
        reading = make_reading("humidity", -10.0)
        self.assertFalse(is_in_range(reading))

    def test_humidity_above_range(self):
        reading = make_reading("humidity", 110.0)
        self.assertFalse(is_in_range(reading))    

    def test_humidity_at_lower_limit(self):
        reading = make_reading("humidity", 0.0)
        self.assertTrue(is_in_range(reading))

    def test_humidity_at_upper_limit(self):
        reading = make_reading("humidity", 100.0)
        self.assertTrue(is_in_range(reading))

class TestFindJumps(unittest.TestCase):

    def test_no_jumps_in_empty_list(self):
        readings = []
        jumps = find_jumps(readings)
        self.assertEqual(jumps, [])

    def test_no_jumps_in_single_reading(self):
        readings = [make_reading("temperature", 20.0)]
        jumps = find_jumps(readings)
        self.assertEqual(jumps, [])

    def test_no_jumps_in_two_readings_with_small_difference(self):
        readings = [
            make_reading("temperature", 20.0),
            make_reading("temperature", 25.0),
        ]
        jumps = find_jumps(readings)
        self.assertEqual(jumps, [])

    def test_jump_detected_when_difference_exceeds_threshold(self):
        readings = [
            make_reading("temperature", 20.0),
            make_reading("temperature", 35.0),  # jump of 15
        ]
        jumps = find_jumps(readings)
        self.assertEqual(len(jumps), 1)
        self.assertEqual(jumps[0].previous.value, 20.0)
        self.assertEqual(jumps[0].current.value, 35.0)

    def test_jump_equal_to_threshold_is_not_detected(self):
        readings = [
            make_reading("temperature", 20.0),
            make_reading("temperature", 30.0),  # jump of 10, equal to threshold
        ]
        jumps = find_jumps(readings)
        self.assertEqual(jumps, [])

    def test_just_over_threshold_is_detected_as_jump(self):
        readings = [
            make_reading("temperature", 20.0),
            make_reading("temperature", 30.1),  # jump of 10.1, just over threshold
        ]
        jumps = find_jumps(readings)
        self.assertEqual(len(jumps), 1)
        self.assertEqual(jumps[0].previous.value, 20.0)
        self.assertEqual(jumps[0].current.value, 30.1)

    def test_absolute_difference_is_used_for_jump_detection(self):
        readings = [
            make_reading("temperature", 30.0),
            make_reading("temperature", 19.0),  # jump of 11, exceeds threshold
        ]
        jumps = find_jumps(readings)
        self.assertEqual(len(jumps), 1)
        self.assertEqual(jumps[0].previous.value, 30.0)
        self.assertEqual(jumps[0].current.value, 19.0)

    def test_jumps_are_not_detected_for_humidity_readings(self):
        readings = [
            make_reading("humidity", 40.0),
            make_reading("humidity", 55.0),  # jump of 15
        ]
        jumps = find_jumps(readings)
        self.assertEqual(len(jumps), 0)

    def test_jumps_are_detected_for_humidity_readings_exceeding_threshold(self):
        readings = [
            make_reading("humidity", 40.0),
            make_reading("humidity", 65.0),  # jump of 25, exceeds threshold of 20
        ]
        jumps = find_jumps(readings)
        self.assertEqual(len(jumps), 1)
        self.assertEqual(jumps[0].previous.value, 40.0)
        self.assertEqual(jumps[0].current.value, 65.0)

    def test_spike_and_return_is_detected_as_jump(self):
        readings = [
            make_reading("temperature", 20.0),
            make_reading("temperature", 35.0),  # jump of 15
            make_reading("temperature", 20.0),  # return to near original value
        ]
        jumps = find_jumps(readings)
        self.assertEqual(len(jumps), 2)
        self.assertEqual(jumps[0].previous.value, 20.0)
        self.assertEqual(jumps[0].current.value, 35.0)
        self.assertEqual(jumps[1].previous.value, 35.0)
        self.assertEqual(jumps[1].current.value, 20.0)

    def test_multiple_jumps_are_detected(self):
        readings = [
            make_reading("temperature", 20.0),
            make_reading("temperature", 35.0),  # jump of 15
            make_reading("temperature", 25.0),  # jump of 10, equal to threshold
            make_reading("temperature", 40.0),  # jump of 15
        ]
        jumps = find_jumps(readings)
        self.assertEqual(len(jumps), 2)
        self.assertEqual(jumps[0].previous.value, 20.0)
        self.assertEqual(jumps[0].current.value, 35.0)
        self.assertEqual(jumps[1].previous.value, 25.0)
        self.assertEqual(jumps[1].current.value, 40.0)

if __name__ == "__main__":
    unittest.main()