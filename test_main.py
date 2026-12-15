import unittest
from datetime import datetime, timedelta

import argparse
from collections import defaultdict

from main import (
    filters_to_dict, find_gaps, find_jumps, format_time, group_and_sort, is_in_range,
    matches_filters, parse_line, parse_time_arg, Reading, stats_to_list, update_stats,
)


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

def reading_at(seconds, sensor_type="temperature", value=20.0):
    start = datetime(2026, 11, 30, 8, 0, 0)
    return Reading(start + timedelta(seconds=seconds), "dev-01", sensor_type, value)

class TestFindGaps(unittest.TestCase):

    def test_no_gaps_in_empty_list(self):
        readings = []
        gaps = find_gaps(readings)
        self.assertEqual(gaps, [])

    def test_no_gaps_in_single_reading(self):
        readings = [make_reading("temperature", 20.0)]
        gaps = find_gaps(readings)
        self.assertEqual(gaps, [])

    def test_no_gaps_in_two_readings_with_small_time_difference(self):
        readings = [
            reading_at(0, "temperature", 20.0),
            reading_at(30, "temperature", 25.0),
        ]
        gaps = find_gaps(readings)
        self.assertEqual(gaps, [])

    def test_gap_detected_when_time_difference_exceeds_threshold(self):
        readings = [
            reading_at(0, "temperature", 20.0),
            reading_at(120, "temperature", 25.0),  # gap of 120 seconds
        ]
        gaps = find_gaps(readings)
        self.assertEqual(len(gaps), 1)
        self.assertEqual(gaps[0].previous.timestamp, datetime(2026, 11, 30, 8, 0, 0))
        self.assertEqual(gaps[0].current.timestamp, datetime(2026, 11, 30, 8, 2, 0))

    def test_gap_equal_to_threshold_is_not_detected(self):
        readings = [
            reading_at(0, "temperature", 20.0),
            reading_at(60, "temperature", 25.0),  # gap of 60 seconds, equal to threshold
        ]
        gaps = find_gaps(readings)
        self.assertEqual(gaps, [])

    def test_just_over_threshold_is_detected_as_gap(self):
        readings = [
            reading_at(0, "temperature", 20.0),
            reading_at(61, "temperature", 25.0),  # gap of 61 seconds, just over threshold
        ]
        gaps = find_gaps(readings)
        self.assertEqual(len(gaps), 1)
        self.assertEqual(gaps[0].previous.timestamp, datetime(2026, 11, 30, 8, 0, 0))
        self.assertEqual(gaps[0].current.timestamp, datetime(2026, 11, 30, 8, 1, 1))

    def test_multiple_gaps_are_detected(self):
        readings = [
            reading_at(0, "temperature", 20.0),
            reading_at(120, "temperature", 25.0),  # gap of 120 seconds
            reading_at(200, "temperature", 30.0),  # gap of 80 seconds
            reading_at(300, "temperature", 35.0),  # gap of 100 seconds
        ]
        gaps = find_gaps(readings)
        self.assertEqual(len(gaps), 3)
        self.assertEqual(gaps[0].previous.timestamp, datetime(2026, 11, 30, 8, 0, 0))
        self.assertEqual(gaps[0].current.timestamp, datetime(2026, 11, 30, 8, 2, 0))
        self.assertEqual(gaps[1].previous.timestamp, datetime(2026, 11, 30, 8, 2, 0))
        self.assertEqual(gaps[1].current.timestamp, datetime(2026, 11, 30, 8, 3, 20))
        self.assertEqual(gaps[2].previous.timestamp, datetime(2026, 11, 30, 8, 3, 20))
        self.assertEqual(gaps[2].current.timestamp, datetime(2026, 11, 30, 8, 5, 0))

    def test_gap_in_the_middle_of_readings_is_detected(self):
        readings = [
            reading_at(0, "temperature", 20.0),
            reading_at(30, "temperature", 25.0),
            reading_at(120, "temperature", 30.0),  # gap of 90 seconds
            reading_at(150, "temperature", 35.0),
        ]
        gaps = find_gaps(readings)
        self.assertEqual(len(gaps), 1)
        self.assertEqual(gaps[0].previous.timestamp, datetime(2026, 11, 30, 8, 0, 30))
        self.assertEqual(gaps[0].current.timestamp, datetime(2026, 11, 30, 8, 2, 0))


def reading_for(device_id, sensor_type, seconds, value):
    start = datetime(2026, 11, 30, 8, 0, 0)
    return Reading(start + timedelta(seconds=seconds), device_id, sensor_type, value)


def new_stats():
    return defaultdict(lambda: {"count": 0, "sum": 0.0, "min": float("inf"), "max": float("-inf")})


class TestGroupAndSort(unittest.TestCase):

    def test_empty_input_gives_no_groups(self):
        groups = group_and_sort([], lambda r: r.device_id)
        self.assertEqual(len(groups), 0)

    def test_out_of_order_readings_are_sorted_by_time(self):
        readings = [
            reading_for("dev-01", "temperature", 30, 22.0),
            reading_for("dev-01", "temperature", 0, 20.0),
            reading_for("dev-01", "temperature", 10, 21.0),
        ]
        groups = group_and_sort(readings, lambda r: r.device_id)
        values = [r.value for r in groups["dev-01"]]
        self.assertEqual(values, [20.0, 21.0, 22.0])

    def test_different_devices_go_into_separate_groups(self):
        readings = [
            reading_for("dev-01", "temperature", 0, 20.0),
            reading_for("dev-02", "temperature", 5, 50.0),
            reading_for("dev-01", "temperature", 10, 21.0),
        ]
        groups = group_and_sort(readings, lambda r: r.device_id)
        self.assertEqual(sorted(groups), ["dev-01", "dev-02"])
        self.assertEqual([r.value for r in groups["dev-01"]], [20.0, 21.0])
        self.assertEqual([r.value for r in groups["dev-02"]], [50.0])

    def test_grouping_by_series_separates_the_sensors_of_one_device(self):
        readings = [
            reading_for("dev-01", "temperature", 0, 20.0),
            reading_for("dev-01", "humidity", 0, 50.0),
        ]
        groups = group_and_sort(readings, lambda r: (r.device_id, r.sensor_type))
        self.assertEqual(len(groups), 2)
        self.assertIn(("dev-01", "temperature"), groups)
        self.assertIn(("dev-01", "humidity"), groups)

    def test_grouping_by_device_merges_the_sensors_of_one_device(self):
        readings = [
            reading_for("dev-01", "temperature", 10, 20.0),
            reading_for("dev-01", "humidity", 0, 50.0),
        ]
        groups = group_and_sort(readings, lambda r: r.device_id)
        self.assertEqual(len(groups), 1)
        self.assertEqual([r.sensor_type for r in groups["dev-01"]], ["humidity", "temperature"])


class TestUpdateStats(unittest.TestCase):

    def test_first_reading_sets_count_sum_min_and_max(self):
        stats = new_stats()
        update_stats(stats, reading_for("dev-01", "temperature", 0, 20.0))
        entry = stats[("dev-01", "temperature")]
        self.assertEqual(entry["count"], 1)
        self.assertEqual(entry["sum"], 20.0)
        self.assertEqual(entry["min"], 20.0)
        self.assertEqual(entry["max"], 20.0)

    def test_several_readings_are_combined(self):
        stats = new_stats()
        for value in (22.0, 20.0, 24.0):
            update_stats(stats, reading_for("dev-01", "temperature", 0, value))
        entry = stats[("dev-01", "temperature")]
        self.assertEqual(entry["count"], 3)
        self.assertEqual(entry["sum"], 66.0)
        self.assertEqual(entry["min"], 20.0)
        self.assertEqual(entry["max"], 24.0)

    def test_negative_values_are_handled(self):
        stats = new_stats()
        for value in (-5.0, -10.0):
            update_stats(stats, reading_for("dev-01", "temperature", 0, value))
        entry = stats[("dev-01", "temperature")]
        self.assertEqual(entry["min"], -10.0)
        self.assertEqual(entry["max"], -5.0)

    def test_sensors_and_devices_are_tracked_separately(self):
        stats = new_stats()
        update_stats(stats, reading_for("dev-01", "temperature", 0, 20.0))
        update_stats(stats, reading_for("dev-01", "humidity", 0, 50.0))
        update_stats(stats, reading_for("dev-02", "temperature", 0, 30.0))
        self.assertEqual(len(stats), 3)
        self.assertEqual(stats[("dev-01", "humidity")]["max"], 50.0)
        self.assertEqual(stats[("dev-02", "temperature")]["max"], 30.0)


class TestStatsToList(unittest.TestCase):

    def test_average_is_sum_divided_by_count(self):
        stats = new_stats()
        for value in (20.0, 21.0, 25.0):
            update_stats(stats, reading_for("dev-01", "temperature", 0, value))
        result = stats_to_list(stats)
        self.assertEqual(result[0]["count"], 3)
        self.assertEqual(result[0]["average"], 22.0)

    def test_average_is_rounded_to_four_decimals(self):
        stats = new_stats()
        for value in (1.0, 1.0, 2.0):
            update_stats(stats, reading_for("dev-01", "temperature", 0, value))
        self.assertEqual(stats_to_list(stats)[0]["average"], 1.3333)

    def test_entries_are_sorted_by_device_then_sensor(self):
        stats = new_stats()
        update_stats(stats, reading_for("dev-02", "humidity", 0, 50.0))
        update_stats(stats, reading_for("dev-01", "temperature", 0, 20.0))
        update_stats(stats, reading_for("dev-01", "humidity", 0, 50.0))
        keys = [(e["device_id"], e["sensor_type"]) for e in stats_to_list(stats)]
        self.assertEqual(keys, [("dev-01", "humidity"), ("dev-01", "temperature"), ("dev-02", "humidity")])


class TestFormatTime(unittest.TestCase):

    def test_time_is_written_in_the_input_format(self):
        self.assertEqual(format_time(datetime(2026, 11, 30, 8, 5, 9)), "2026-11-30T08:05:09Z")

class TestMatchesFilters(unittest.TestCase):

    def setUp(self):
        self.reading = reading_for("dev-01", "temperature", 0, 20.0)  # 08:00:00

    def test_no_filters_accepts_everything(self):
        self.assertTrue(matches_filters(self.reading, None, None, None, None))

    def test_device_in_list_is_accepted(self):
        self.assertTrue(matches_filters(self.reading, ["dev-01", "dev-02"], None, None, None))

    def test_device_not_in_list_is_rejected(self):
        self.assertFalse(matches_filters(self.reading, ["dev-02"], None, None, None))

    def test_sensor_filter(self):
        self.assertTrue(matches_filters(self.reading, None, "temperature", None, None))
        self.assertFalse(matches_filters(self.reading, None, "humidity", None, None))

    def test_start_is_inclusive(self):
        self.assertTrue(matches_filters(self.reading, None, None, datetime(2026, 11, 30, 8, 0, 0), None))
        self.assertFalse(matches_filters(self.reading, None, None, datetime(2026, 11, 30, 8, 0, 1), None))

    def test_end_is_inclusive(self):
        self.assertTrue(matches_filters(self.reading, None, None, None, datetime(2026, 11, 30, 8, 0, 0)))
        self.assertFalse(matches_filters(self.reading, None, None, None, datetime(2026, 11, 30, 7, 59, 59)))

    def test_all_filters_must_match(self):
        self.assertFalse(matches_filters(self.reading, ["dev-01"], "humidity", None, None))


class TestParseTimeArg(unittest.TestCase):

    def test_valid_time_is_parsed(self):
        self.assertEqual(parse_time_arg("2026-11-30T08:00:00Z"), datetime(2026, 11, 30, 8, 0, 0))

    def test_date_only_is_rejected(self):
        with self.assertRaises(argparse.ArgumentTypeError):
            parse_time_arg("2026-11-30")

    def test_text_is_rejected(self):
        with self.assertRaises(argparse.ArgumentTypeError):
            parse_time_arg("yesterday")


class TestFiltersToDict(unittest.TestCase):

    def test_no_filters(self):
        self.assertEqual(
            filters_to_dict(None, None, None, None),
            {"devices": None, "sensor": None, "from": None, "to": None},
        )

    def test_all_filters_are_written_as_text(self):
        result = filters_to_dict(["dev-01"], "humidity", datetime(2026, 11, 30, 8, 0, 0), datetime(2026, 11, 30, 9, 0, 0))
        self.assertEqual(result, {
            "devices": ["dev-01"], "sensor": "humidity",
            "from": "2026-11-30T08:00:00Z", "to": "2026-11-30T09:00:00Z",
        })


if __name__ == "__main__":
    unittest.main()
