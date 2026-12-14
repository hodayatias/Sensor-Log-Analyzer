import argparse
from collections import Counter, defaultdict
from datetime import datetime
import math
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
        timestamp = datetime.strptime(timestamp, "%Y-%m-%dT%H:%M:%SZ")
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

def group_and_sort(reading, key_func):
    groups = defaultdict(list)
    for r in reading:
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

parser = argparse.ArgumentParser()
parser.add_argument("path", help="Path to the input file")
args = parser.parse_args()

skipped = Counter()
out_of_range = []
valid_readings = []
stats = defaultdict(lambda: {"count": 0, "sum": 0.0, "min": float("inf"), "max": float("-inf")})
with open(args.path) as f:
    next(f)  # Skip header line
    for line_number, line in enumerate(f, start=1):
        result, reason = parse_line(line)
        if reason is not None:
            skipped[reason] += 1
        elif not is_in_range(result):
            out_of_range.append(result)
        else:
            valid_readings.append(result)
            update_stats(stats, result)

print(f"Valid readings: {len(valid_readings)}")
for (device_id, sensor_type), entry in stats.items():
    avg = entry["sum"] / entry["count"]
    print(f"{device_id} {sensor_type}: count={entry['count']}, avg={avg:.2f}, min={entry['min']:.2f}, max={entry['max']:.2f}")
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