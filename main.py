import argparse
import json
from collections import Counter, defaultdict
from datetime import datetime
import math
import os
from typing import NamedTuple

LIMITS = {
    "temperature": (-40, 85),
    "humidity": (0, 100),
}

JUMP_THRESHOLDS = {
    "temperature": 10,
    "humidity": 20,
}

MAX_SILENCE_SECONDS = 60

TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"

class Reading(NamedTuple):
    timestamp: datetime
    device_id: str
    sensor_type: str
    value: float

class Jump(NamedTuple):
    previous: Reading
    current: Reading

class Gap(NamedTuple):
    previous: Reading
    current: Reading

def parse_line(line):
    parts = line.strip().split(",")
    if len(parts) != 4:
        return None, "wrong number of fields"
    timestamp, device_id, sensor_type, value_text = parts
    # 1st check: timestamp is a valid ISO 8601 timestamp
    try:
        timestamp = datetime.strptime(timestamp, TIME_FORMAT)
    except ValueError:
        return None, "invalid timestamp"

    # 2nd check: device_id is a non-empty string
    if not device_id.strip():
        return None, "empty device_id"
    device_id = device_id.strip()

    # 3rd check: sensor_type is one of the expected types
    if sensor_type.lower() not in {"temperature", "humidity"}:
        return None, "invalid sensor_type"
    sensor_type = sensor_type.lower()
    # 4th check: value is a valid float
    try:
        value = float(value_text) 
    except ValueError:
        return None, "invalid value"
    if not math.isfinite(value):
        return None, "invalid value"
    return Reading(timestamp, device_id, sensor_type, value), None

def matches_filters(reading, devices, sensor, start, end):
    if devices and reading.device_id not in devices:
        return False
    if sensor and reading.sensor_type != sensor:
        return False
    if start and reading.timestamp < start:
        return False
    if end and reading.timestamp > end:
        return False
    return True

def is_in_range(reading):
    low, high = LIMITS[reading.sensor_type]
    return low <= reading.value <= high

def update_stats(stats, reading):
    key = (reading.device_id, reading.sensor_type)
    entry = stats[key]
    entry["count"] += 1
    entry["sum"] += reading.value
    entry["min"] = min(entry["min"], reading.value)
    entry["max"] = max(entry["max"], reading.value)

def group_and_sort(readings, key_func):
    groups = defaultdict(list)
    for r in readings:
        groups[key_func(r)].append(r)
    for group in groups.values():
        group.sort(key=lambda r: r.timestamp)
    return groups

def find_jumps(group):
    jumps = []
    for previous, current in zip(group, group[1:]):
        threshold = JUMP_THRESHOLDS[current.sensor_type]
        if abs(current.value - previous.value) > threshold:
            jumps.append(Jump(previous, current))
    return jumps

def find_gaps(group):
    gaps = []
    for previous, current in zip(group, group[1:]):
        delta = current.timestamp - previous.timestamp
        if delta.total_seconds() > MAX_SILENCE_SECONDS:
            gaps.append(Gap(previous, current))
    return gaps

def format_time(moment):
    return moment.strftime(TIME_FORMAT)

def parse_time_arg(text):
    try:
        return datetime.strptime(text, TIME_FORMAT)
    except ValueError:
        raise argparse.ArgumentTypeError(f"invalid time '{text}', expected YYYY-MM-DDTHH:MM:SSZ")

def filters_to_dict(devices, sensor, start, end):
    return {
        "devices": devices,
        "sensor": sensor,
        "from": format_time(start) if start else None,
        "to": format_time(end) if end else None,
    }

def reading_to_dict(reading):
    return {
        "timestamp": format_time(reading.timestamp),
        "device_id": reading.device_id,
        "sensor_type": reading.sensor_type,
        "value": reading.value,
    }

def jump_to_dict(jump):
    return {
        "device_id": jump.current.device_id,
        "sensor_type": jump.current.sensor_type,
        "previous_timestamp": format_time(jump.previous.timestamp),
        "previous_value": jump.previous.value,
        "timestamp": format_time(jump.current.timestamp),
        "value": jump.current.value,
        "change": round(jump.current.value - jump.previous.value, 4),
    }

def gap_to_dict(gap):
    seconds = (gap.current.timestamp - gap.previous.timestamp).total_seconds()
    return {
        "device_id": gap.current.device_id,
        "start": format_time(gap.previous.timestamp),
        "end": format_time(gap.current.timestamp),
        "duration_seconds": seconds,
    }

def stats_to_list(stats):
    result = []
    for (device_id, sensor_type), entry in sorted(stats.items()):
        result.append({
            "device_id": device_id,
            "sensor_type": sensor_type,
            "count": entry["count"],
            "min": entry["min"],
            "max": entry["max"],
            "average": round(entry["sum"] / entry["count"], 4),
        })
    return result

def build_report(path, valid_readings, out_of_range, skipped, stats, jumps, gaps, filtered_out=0, filters=None):
    return {
        "input_file": path,
        "filters": filters or {},
        "summary": {
            "valid_readings": len(valid_readings),
            "out_of_range_readings": len(out_of_range),
            "skipped_lines": sum(skipped.values()),
            "skipped_by_reason": dict(skipped),
            "filtered_out_readings": filtered_out,
            "jumps": len(jumps),
            "gaps": len(gaps),
        },
        "statistics": stats_to_list(stats),
        "out_of_range": [reading_to_dict(r) for r in out_of_range],
        "jumps": [jump_to_dict(j) for j in jumps],
        "gaps": [gap_to_dict(g) for g in gaps],
    }

def write_report(report, output_path):
    with open(output_path, "w") as f:
        json.dump(report, f, indent=2)
        
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="results.json", help="Path of the JSON file to write")
    parser.add_argument("path", help="Path to the input file")
    parser.add_argument("--device", action="append", help="Only analyze this device (can be given more than once)")
    parser.add_argument("--sensor", choices=["temperature", "humidity"], help="Only analyze this sensor type")
    parser.add_argument("--from", dest="start", type=parse_time_arg, help="Only analyze readings at or after this time, e.g. 2026-11-30T08:00:00Z")
    parser.add_argument("--to", dest="end", type=parse_time_arg, help="Only analyze readings at or before this time")
    args = parser.parse_args()
    if args.start and args.end and args.start > args.end:
        parser.error("--from must not be later than --to")

    skipped = Counter()
    filtered_out = 0
    out_of_range = []
    valid_readings = []
    stats = defaultdict(lambda: {"count": 0, "sum": 0.0, "min": float("inf"), "max": float("-inf")})
    if not os.path.isfile(args.path):
        parser.error(f"'{args.path}' is not an existing file")

    # errors="replace": a byte that is not valid text becomes a replacement
    # character, so that line fails parsing and is counted instead of crashing
    with open(args.path, encoding="utf-8", errors="replace") as f:
        next(f, None)  # Skip header line (an empty file has none)
        for line in f:
            result, reason = parse_line(line)
            if reason is not None:
                skipped[reason] += 1
            elif not matches_filters(result, args.device, args.sensor, args.start, args.end):
                filtered_out += 1
            elif not is_in_range(result):
                out_of_range.append(result)
            else:
                valid_readings.append(result)
                update_stats(stats, result)

    print(f"Valid readings: {len(valid_readings)}")
    for (device_id, sensor_type), entry in stats.items():
        avg = entry["sum"] / entry["count"]
        print(f"{device_id} {sensor_type}: count={entry['count']}, avg={avg:.2f}, min={entry['min']:.2f}, max={entry['max']:.2f}")
    print(f"Filtered out: {filtered_out}")
    print(f"Out of range: {len(out_of_range)}")
    for reason, count in skipped.items():
        print(f"Skipped ({reason}): {count}")

    by_series = group_and_sort(valid_readings, lambda r: (r.device_id, r.sensor_type))
    by_device = group_and_sort(valid_readings, lambda r: r.device_id)

    all_jumps = []
    for group in by_series.values():
        all_jumps.extend(find_jumps(group))

    print(f"Jumps: {len(all_jumps)}")
    for jump in all_jumps:
        print(jump.current.device_id, jump.current.sensor_type, jump.previous.value,
            "->", jump.current.value, "at", jump.current.timestamp)

    all_gaps = []
    for group in by_device.values():
        all_gaps.extend(find_gaps(group))

    print(f"Gaps: {len(all_gaps)}")
    for gap in all_gaps:
        print(gap.current.device_id, "from", gap.previous.timestamp, "to", gap.current.timestamp)

    filters = filters_to_dict(args.device, args.sensor, args.start, args.end)
    report = build_report(args.path, valid_readings, out_of_range, skipped, stats, all_jumps, all_gaps, filtered_out, filters)
    write_report(report, args.output)
    print(f"Full results written to {args.output}")

if __name__ == "__main__":
    main()