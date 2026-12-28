
# Heat report

The statistics tab lists the latest 50 completed demand runs with endpoint readings and initial target. Durations are hidden across gaps, restarts, ventilation and target changes. No backfill from hourly summaries. Normal retention and clearing apply.

## Short runs

The share under five minutes excludes incomplete runs. Three consecutive short runs in an hour are flagged for review, without inferring burner faults or changing daily sensors.

## Pause learning

Use the persistent device switch while an extra heat source is present. This discards partial learning windows, preserves learned corrections and excludes affected hours from cooling. Demand accounting continues.

## Afterheat

Median net rise and first peak delay across three or more eligible runs. A fresh closing reading and two distinct reports over at least ten minutes are required. The window closes after 45 minutes or at the next demand. Other heat sources may contribute.

## Overshoot

Mean and maximum positive excess above target include zero for runs below target. Only known upper bands enter the separate limit count. No settings are changed.
