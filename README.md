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

TODO (examples to decide and write down: is a gap measured per device or per device and sensor; what happens with duplicate timestamps; is a difference of exactly 10 or exactly 60 seconds reported)

## Use of AI tools

TODO (the assignment asks for a short note here)

## What I would improve with more time

TODO
