# Sensor Log Analyzer

A command-line tool that reads a CSV log of sensor readings (temperature and humidity from several devices), summarizes it and reports problems in the data: broken lines, impossible values, sudden jumps and devices that went silent.

Written in Python using only the standard library.

## How to run

Requirements: Python 3 (developed and run on Python 3.14). No packages to install.

```
python3 main.py sensor_readings.csv
python3 main.py sensor_readings.csv --output results.json
```

- The first argument is the path to the CSV file.
- `--output` is the path of the JSON file to write. The default is `results.json` in the current folder.
- Optional filters, which can be combined (see "Filtering" below):

| Option | Meaning |
|---|---|
| `--device dev-01` | only this device. Can be given more than once, for example `--device dev-01 --device dev-02` |
| `--sensor temperature` | only this sensor type (`temperature` or `humidity`) |
| `--from 2026-11-30T08:00:00Z` | only readings at or after this time |
| `--to 2026-11-30T12:00:00Z` | only readings at or before this time |

Example: `python3 main.py sensor_readings.csv --device dev-03 --sensor temperature --output dev03.json`
- The tool prints a readable summary to the screen and writes the full results to the JSON file.

Input format: a header line, then one reading per line.

```
timestamp,device_id,sensor_type,value
2026-11-30T08:00:00Z,dev-01,temperature,21.25
```

Running it on `sensor_readings.csv` gives, for example, 21,487 valid readings, 3 out-of-range readings, 6 skipped lines, 3 jumps and 2 silent gaps. The full result is in `results.json`.

## Architecture

```mermaid
flowchart TD
    A[CSV file path from CLI] --> B[Reader: one line at a time]
    B --> C[Parser: line to Reading, or a skip reason]
    C -->|bad line| D[Skipped-lines counter, by reason]
    C -->|good line| E[Range check: temperature -40..85, humidity 0..100]
    E -->|impossible value| F[Out-of-range list]
    E -->|valid| G[Valid readings]
    G --> H[Statistics, updated while reading]
    G --> I[Group and sort by time]
    I --> J[Jump check: per device and sensor]
    I --> K[Gap check: per device]
    D --> L[Report builder]
    F --> L
    H --> L
    J --> L
    K --> L
    L --> M[Console summary]
    L --> N[JSON file]
```

| Stage | Function | What it does |
|---|---|---|
| Read | the loop in `main.py` | reads the file one line at a time and skips the header |
| Parse | `parse_line` | turns a line into a `Reading`, or returns the reason it was rejected |
| Range check | `is_in_range` | checks the value against the limits in `LIMITS` |
| Statistics | `update_stats` | updates count, sum, min and max per device and sensor as each reading arrives |
| Group and sort | `group_and_sort` | groups readings by a key and sorts each group by time |
| Jump check | `find_jumps` | compares each reading with the previous one in the same series |
| Gap check | `find_gaps` | compares the times of consecutive readings of one device |
| Report | `build_report`, `write_report` | builds the result and writes it as JSON |

### Why sorting sits between the stages

Parsing, range checking and statistics can happen in one pass, because each reading is judged on its own and count, min, max and sum do not depend on order. The jump and gap checks compare a reading with the one before it, so they depend on order. A few lines in the file are out of order (16 lines in the sample file have a time earlier than the line before them), so those two checks run after each group is sorted by time.

## Filtering

The filters are applied right after a line is parsed, before the range check. A reading that does not match is counted as "filtered out" and nothing else is done with it, so everything in the results (statistics, out-of-range list, jumps, gaps) is about the selected readings only. Without any option, nothing is filtered and the results are the same as before. The active filters are written in the `filters` section of the JSON file.

- `--from` and `--to` are inclusive, and must use the same format as the file (`YYYY-MM-DDTHH:MM:SSZ`). A date without a time is rejected, and so is a `--from` later than `--to`.
- Filtered-out readings are not skipped lines. A skipped line is a broken one, and a filtered-out reading is a good one that was not asked for. They have separate counts.
- Because a filter removes readings before the checks, it changes what the checks see. With `--from`, the first reading inside the range has no previous reading, so a jump across the start of the range is not reported. With `--sensor`, a device counts as silent when it sends no readings of that sensor. With `--device`, gaps are only reported for the selected devices.
- Out-of-range readings outside the filters are not reported, because they are filtered out before the range check.

## Configuration

All limits are constants at the top of `main.py`:

| Constant | Value | Meaning |
|---|---|---|
| `LIMITS` | temperature -40 to 85, humidity 0 to 100 | values outside are impossible |
| `JUMP_THRESHOLDS` | temperature 10, humidity 20 | a change larger than this is a jump |
| `MAX_SILENCE_SECONDS` | 60 | silence longer than this is a gap |
| `TIME_FORMAT` | `%Y-%m-%dT%H:%M:%SZ` | the time format of the input file, the JSON and the `--from` and `--to` options |

## JSON output format

Times are strings in the same format as the input, `YYYY-MM-DDTHH:MM:SSZ` (UTC), for example `2026-11-30T10:15:00Z`.

```json
{
  "input_file": "sensor_readings.csv",
  "filters": { "devices": null, "sensor": null, "from": null, "to": null },
  "summary": {
    "valid_readings": 21487,
    "out_of_range_readings": 3,
    "skipped_lines": 6,
    "skipped_by_reason": { "invalid value": 1, "...": 0 },
    "filtered_out_readings": 0,
    "jumps": 3,
    "gaps": 2
  },
  "statistics": [
    { "device_id": "dev-01", "sensor_type": "humidity",
      "count": 2160, "min": 40.24, "max": 68.83, "average": 53.1298 }
  ],
  "out_of_range": [
    { "timestamp": "2026-11-30T09:12:30Z", "device_id": "dev-02",
      "sensor_type": "temperature", "value": 120.5 }
  ],
  "jumps": [
    { "device_id": "dev-01", "sensor_type": "humidity",
      "previous_timestamp": "2026-11-30T11:29:50Z", "previous_value": 42.49,
      "timestamp": "2026-11-30T11:30:00Z", "value": 66.3, "change": 23.81 }
  ],
  "gaps": [
    { "device_id": "dev-03", "start": "2026-11-30T10:15:00Z",
      "end": "2026-11-30T10:22:00Z", "duration_seconds": 420.0 }
  ]
}
```

| Key | Content |
|---|---|
| `filters` | the filters that were active. A filter that was not used is `null` |
| `summary` | counts of everything, including skipped lines by reason and the readings removed by the filters |
| `statistics` | one entry per device and sensor, sorted by device then sensor. The average is rounded to 4 decimals |
| `out_of_range` | every reading with an impossible value |
| `jumps` | every reading that differs from the previous valid reading of the same device and sensor by more than the threshold. `change` is the new value minus the previous one |
| `gaps` | every silence of a device longer than the limit. `start` is the time of the last reading before the silence, `end` is the time of the first reading after it |

`statistics` is a list and not a dictionary because the natural key, the pair of device and sensor, cannot be a JSON key.

## Tests

The tests use `unittest` from the standard library, so nothing needs to be installed. From the project folder:

```
python3 -m unittest -v
```

All tests are in `test_main.py`, one class per function:

| Class | What it covers |
|---|---|
| `TestParseLine` | a valid line, wrong number of fields, bad timestamp (including date-only), empty or whitespace-only device ID, unknown sensor type, text and `nan` as a value, and the accepted variants (capital letters in the sensor type, spaces around the device ID or the value) |
| `TestIsInRange` | both sensors, exactly at each limit (accepted) and just outside it (rejected) |
| `TestFindJumps` | empty and single-reading input, a change exactly at the threshold (not a jump) and just over it (a jump), drops as well as rises, the different thresholds of the two sensors, a spike that returns (two jumps), several jumps |
| `TestFindGaps` | empty and single-reading input, exactly 60 seconds (not a gap) and just over it (a gap), several gaps, a gap in the middle of the readings |
| `TestGroupAndSort` | out-of-order readings come out sorted, devices and sensors are separated, grouping by device merges the sensors of a device |
| `TestUpdateStats`, `TestStatsToList` | count, sum, min and max, negative values, separate tracking per device and sensor, the average and its rounding, sorted output |
| `TestFormatTime` | the time format used in the JSON |
| `TestMatchesFilters` | no filters, device list, sensor, inclusive start and end, all filters together |
| `TestParseTimeArg`, `TestFiltersToDict` | the `--from` and `--to` text is parsed, bad text is rejected, the active filters are written for the JSON |

I also checked that the tests can fail: breaking the code on purpose (no sorting, `>=` instead of `>` for gaps, no absolute value for jumps, wrong min, no rounding) made tests fail each time.

Not covered by unit tests: reading the file and the loop in `main()`, including the rule that out-of-range readings stay out of the statistics and the jump check. That was checked by running the tool on `sensor_readings.csv` and comparing the result with a separate script.

## Assumptions

Reading and parsing
- The first line of the file is always the header and is skipped without being checked.
- A line with several problems is counted once, under the first check it fails. The order is: number of fields, timestamp, device ID, sensor type, value.
- The timestamp must match `YYYY-MM-DDTHH:MM:SSZ` exactly (UTC). Other valid ISO 8601 forms, such as a date without a time or a `+02:00` offset, are treated as invalid.
- A device ID is valid if it is not empty after removing surrounding spaces. No other format is required, so IDs without a number are accepted. The stored ID has the spaces removed.
- The sensor type is compared case-insensitively and stored in lowercase, so `Temperature` and `temperature` are the same sensor.
- A value with spaces around the number is accepted. `nan` and `inf` are rejected as invalid values.

Out-of-range values
- The limits are inclusive: -40 and 85 for temperature, 0 and 100 for humidity.
- An out-of-range reading is a valid line with an impossible value, so it is reported in its own list and not counted as a skipped line. It is left out of the statistics and the jump check.

Jumps
- A jump is a change of strictly more than the threshold, so a change of exactly 10 for temperature is not reported.
- The previous reading is the previous valid reading of the same device and sensor, in time order.
- When a value spikes and then returns to normal, both changes are reported, so one spike gives two jumps. This follows the assignment's wording, which reports every reading that differs from the previous one. In the sample file, `dev-03` temperature does this at 11:10:00 and 11:10:10.

Silent devices
- A gap is measured per device, with both sensors merged. If only one sensor stops and the other keeps reporting, the device has not gone silent. In the sample file, both sensors of a device stop together, so measuring per sensor would only report every gap twice.
- A gap is strictly more than 60 seconds, so exactly 60 seconds is not reported.
- Only valid readings count as the device being active. A device that sent only out-of-range readings would be reported as silent, although it did send data. This does not matter for the sample file, but it is a known limit.

## Known limits

- Duplicate readings (same device, sensor and time) are not detected. The planned rule is: an identical repeat is ignored and counted, and if the value differs the first reading is kept and the conflict is counted.
- All valid readings are kept in memory for sorting, so memory use grows with the file size. A file of several gigabytes would need a different approach, for example sorting in chunks on disk.
- `main()` reads, checks and prints in one function, so the loop that reads the file is not covered by unit tests.

## Design decisions

- **One function per job.** Parsing, range checking, statistics, grouping, jumps and gaps are separate small functions, so each can be tested alone.
- **Parse returns a result and a reason.** `parse_line` returns `(reading, None)` or `(None, reason)`, so a bad line never raises an error and the reasons are counted.
- **Parsed values are kept.** `parse_line` returns a `Reading` with a real datetime and float, so later stages never parse again.
- **Statistics are updated while reading.** Running count, sum, min and max need no extra pass and no extra copy of the values.
- **One grouping function for two groupings.** `group_and_sort` takes the key as an argument, so the jump check (device and sensor) and the gap check (device) share the code.
- **Limits are constants in one place**, so changing one does not touch the logic.

## Use of AI tools

I used Claude (an AI assistant) while working on this. It explained the architecture and Python syntax, gave hints one step at a time, and reviewed my code and found bugs. I wrote the reading, parsing, range check and statistics code myself. Claude wrote `find_jumps`, the JSON output code and this README, and I reviewed them. I can explain every line.

## What I would improve with more time

- Split `main()` into smaller functions (reading the file, printing the summary) and add tests for the reading loop.
- Handle duplicate readings.
- Process very large files without loading all readings into memory.
- Report gaps per sensor in addition to per device.
