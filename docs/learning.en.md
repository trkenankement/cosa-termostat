# Heat report

## When the home will be warm

The **Program** tab tells when the room will reach its target after the next rise of the weekly program, and when to start to have it warm by then. It only informs and never changes the program. It needs local statistics and at least three valid warm-ups in 90 days. An outdoor source makes it better; no gas meter is required. Nothing is shown while a draft is not saved.

The forecast estimates reaching the full target. The learned times use the first new reading within 0.2 °C of the target from below. This reporting threshold does not change thermostat controls. A recovery starts at least 1 °C below target and needs observed demand. Endpoint readings must be at most five minutes old. Changes of mode, profile or target, ventilation, gaps over 15 minutes, readings over 30 minutes old and recoveries longer than 12 hours disqualify a sample. A shorter gap, such as a restart, does not, unless the room became warm inside it.

At least three valid recoveries in 90 days are needed. The median time per degree is used unless at least eight outdoor observations with sufficient variation show faster warming in milder weather. The forecast accounts for cooling before the next rise when enough data exists.

Both the previous and new targets must match a weekly schedule change within five minutes. The estimate uses only prior observations. Demand must appear within five minutes. Both the estimate and 60 minutes are compared with the same elapsed time since the rise. Up to 100 outcomes in 90 days are retained. Interruptions and timeouts are not counted. The statistics tab shows the mean error of the last 90 days after ten completed predictions, whatever period is chosen.

## Demand history

The statistics tab lists the latest five heating demands of the chosen period out of the 50 that are kept, with their endpoint readings. An incomplete one tells why. A gap of up to 15 minutes, such as a restart, does not make it incomplete when it heats before and after. Temperature readings older than five minutes are hidden. Repeated polls of the same report count once. No backfill from hourly summaries. Normal retention and clearing apply.

## Short runs

The share under five minutes excludes incomplete runs. Three consecutive short runs in an hour are flagged for review, without inferring burner faults or changing daily sensors.

## Pause learning

Use the persistent device switch while an extra heat source is present. This discards partial learning windows, preserves learned corrections and excludes affected hours from cooling. Demand accounting continues.
