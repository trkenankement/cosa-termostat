# Heat report

## Compare warm-up times

Enable local statistics and the weekly schedule. Choose your own outdoor source if available. No gas meter is required. Open **Statistics → Compare warm-up times** and select when the room should be ready. The default is one hour after the next scheduled rise. If the schedule already specifies the desired ready time, select the first option. This selection only changes the displayed calculation.

For an 08:00 deadline, the fixed start is 07:00. A learned duration of 40 minutes suggests 07:20, while 85 minutes suggests 06:35. A warning appears if the current start is expected to be more than ten minutes late. Changing the start can change the initial conditions. The panel never reschedules heating or calculates fuel savings.

The main forecast estimates reaching the full target. The comparison uses the first new reading within 0.2 °C of the target from below. This reporting threshold does not change thermostat controls. A recovery starts at least 1 °C below target and needs observed demand. Endpoint readings must be at most five minutes old. Changes of mode, profile or target, ventilation, gaps over 90 seconds, readings over 30 minutes old and recoveries longer than 12 hours disqualify a sample.

At least three valid recoveries in 90 days are needed. The median time per degree is used unless at least eight outdoor observations with sufficient variation show faster warming in milder weather. The forecast accounts for cooling before the next rise when enough data exists.

Both the previous and new targets must match a weekly schedule change within five minutes. The estimate uses only prior observations. Demand must appear within five minutes. Both the estimate and 60 minutes are compared with the same elapsed time since the rise. Up to 100 outcomes in 90 days are retained. Interruptions and timeouts are shown separately. After ten completed comparisons, learned timing is favoured only if its mean absolute error is lower and it produces no more delays over ten minutes.

## Demand history

The statistics tab always lists the latest five completed heating demands and expands to the latest 50 complete or partial demand runs, with endpoint readings and initial target. Durations are hidden across gaps, restarts, ventilation and target changes. Temperature readings older than five minutes are hidden. Repeated polls of the same report count once. No backfill from hourly summaries. Normal retention and clearing apply.

## Short runs

The share under five minutes excludes incomplete runs. Three consecutive short runs in an hour are flagged for review, without inferring burner faults or changing daily sensors.

## Pause learning

Use the persistent device switch while an extra heat source is present. This discards partial learning windows, preserves learned corrections and excludes affected hours from cooling. Demand accounting continues.
