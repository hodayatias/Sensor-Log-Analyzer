# Sensor Log Analyzer

Command-line tool that reads a CSV log of sensor readings, summarizes it and reports problems in the data.

> **Status:** draft. Only the architecture section is written so far. Sections marked TODO get filled in as the code is built.

## Architecture

```mermaid
flowchart TD
    A[CSV file path from CLI] --> B[Reader: yields one line at a time]
    B --> C[Parser: line to Reading, or a skip reason]
    C -->|bad line| D[Skipped-lines counter, by reason]
    C -->|good line| E[Range check: temperature -40..85, humidity 0..100]
    E -->|impossible value| F[Out-of-range list]
    E -->|valid| G[Valid readings, grouped by device and sensor]
    G --> H[Statistics: count, min, max, avg]
    G --> I[Sort each group by timestamp]
    I --> J[Jump check: compare with previous valid reading]
    I --> K[Gap check: more than 60 s without readings]
    D --> L[Report builder]
    F --> L
    H --> L
    J --> L
    K --> L
    L --> M[Console summary]
    L --> N[JSON file]
```

### Stages

| Stage | Input | Output | Notes |
|---|---|---|---|
| Read | file path | lines | one line at a time, never the whole file in a single string |
| Parse | one line | `Reading` or a skip reason | no crash on bad input; reasons are counted |
| Range check | `Reading` | valid, or out-of-range | out-of-range readings are excluded from statistics and the jump check |
| Group and sort | valid readings | one time-ordered list per (device, sensor) | needed because a few lines are out of order |
| Statistics | grouped readings | count, min, max, avg per group | does not depend on order |
| Jump check | sorted group | list of jumps | threshold: 10 for temperature, 20 for humidity |
| Gap check | sorted readings per device | list of gaps with start and end | threshold: 60 seconds |
| Report | all results | console text and JSON | |

### Key design decision: why sorting sits between the stages

Parsing, range checking and statistics can all happen in a single pass over the file, because each reading is judged on its own and count, min, max and sum do not depend on order.

The jump and gap checks compare a reading with the one before it, so they do depend on order. The assignment says a few lines are out of order, so those two checks run after each group is sorted by timestamp.

Trade-off: keeping readings for sorting uses memory proportional to the file size. TODO: describe the approach for very large files if I take that extension.

## Configuration

All limits live in one place (TODO: constants or command-line options):

| Setting | Default |
|---|---|
| temperature range | -40 to 85 |
| humidity range | 0 to 100 |
| temperature jump | more than 10 |
| humidity jump | more than 20 |
| silence gap | more than 60 seconds |

## Build and run

TODO

## Tests

TODO

## JSON output format

TODO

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
- A jump is a change of strictly more than the threshold (10 for temperature, 20 for humidity), so a change of exactly 10 is not reported.
- The previous reading is the previous valid reading of the same device and sensor, in time order. Because a few lines are out of order, readings are sorted by timestamp first.
- When a value spikes and then returns to normal, both changes are reported, so one spike gives two jumps. This follows the assignment's wording, which reports every reading that differs from the previous one.

Silent devices (not implemented yet)
- A gap is measured per device, with both sensors merged. If only one sensor stops and the other keeps reporting, the device has not gone silent.
- A gap is strictly more than 60 seconds, so exactly 60 seconds is not reported.
- Still to decide: whether an out-of-range reading counts as the device being active. The device did send it, but the assignment only says to leave it out of the statistics and the jump check.

Duplicates (not implemented yet)
- Planned: a second reading with the same device, sensor and timestamp and the same value is ignored and counted. If the value differs, the first reading is kept and the conflict is counted.

## Use of AI tools

TODO (the assignment asks for a short note here)

## What I would improve with more time

TODO
