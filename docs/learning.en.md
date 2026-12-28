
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

## Timing accuracy

Forecasts are frozen at warm-up start, targeting 0.2 °C below setpoint. Compare mean absolute error against 60 minutes on the same completed runs and track the share within ten minutes. At most 100 records over 90 days. This is not a gas savings estimate.

## Solar comparison

Match unheated clear and overcast hours on time, temperature gradient and target after one hour without demand. Three independent pairs are needed for a median °C/h difference. Requires sun.sun, weather cloud coverage and outdoor history. Association only, capped at 90 days and normal retention.

## Wind

A robust slope across at least six nights relates temperature-normalized demand to wind. Only steady unsaturated hours are used. The high and low thirds must differ by 15 km/h. The percentage is relative to the fitted calm intercept, not measured gas use.

## Slow warming

A problem sensor and report message indicate a persistent 1 °C shortfall with less than 0.2 °C progress over two hours of continuous demand or longer for slow homes. Fresh readings required. Connect it to your own notification automation.
