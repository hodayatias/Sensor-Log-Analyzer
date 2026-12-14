import argparse
from collections import Counter
from datetime import datetime
import math
from typing import NamedTuple

class Reading(NamedTuple):
    timestamp: datetime
    device_id: str
    sensor_type: str
    value: float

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

parser = argparse.ArgumentParser()
parser.add_argument("path", help="Path to the input file")
args = parser.parse_args()

skipped = Counter()
good_lines = 0 
with open(args.path) as f:
    next(f)  # Skip header line
    for line_number, line in enumerate(f, start=1):
        result, reason = parse_line(line)
        if reason is not None:
            skipped[reason] += 1
        else:
            good_lines += 1
    
print(f"Good lines: {good_lines}")
for reason, count in skipped.items():
    print(f"Skipped ({reason}): {count}")