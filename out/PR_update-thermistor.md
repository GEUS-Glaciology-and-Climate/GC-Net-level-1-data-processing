# Removal of the logger (signal-to-voltage) error from the thermocouple strings

## Summary

The thermocouple strings (TS1-TS10) of the GC-Net stations have always been noisy: all thermocouples of a station jump up and down together, by a few tenths of a degree, from hour to hour and day to day. That common signal is not in the snow. It is a voltage error of the logger box: the reference junction temperature, the battery and the solar-panel charging change the voltage read from every thermocouple at the same time.

This PR removes that error as described by Sampson (2009, PhD thesis, chapter 4, after Cathles et al. 2007). TS1-TS10 are corrected in place, and the values before the correction are kept in the new variables `TS_raw1`-`TS_raw10`.

## Method

1. **Periods.** The series is cut at the maintenance visits (sensors moved), at data gaps of 45 days or more, and where the references come back after a gap of 12 hours or more with a lasting step above 0.03 mV (string disturbed or reinstalled, e.g. JAR1 2001-08-09).
2. **References.** Up to 6 candidates: the deepest thermocouples (at least 2 m deep, at least half of the hours valid; where a period has no depth at all, the ones with the smallest temperature variation). A candidate is a reference only in the hours where it is at least 2 m deep, since strings in the ablation zone come up by about 1 m a year. A running 9th-order polynomial (365-day window, evaluated in 3-day blocks) is fitted to its voltage. Candidates whose residual has a robust standard deviation above 0.03 mV are rejected, because a thermocouple carrying real weather signal is not a valid reference.
3. **Logger error.** In every hour, dV is the median of (voltage − polynomial) over the 3 deepest references that have a value, and at least 2 are required. Temperatures are converted to voltage and back with the NIST ITS-90 type T polynomials.
4. **Correction.** dV is subtracted from the voltage of every thermocouple, and the result is converted back to temperature.
5. **Hourly guards.** An hour is left uncorrected if:
   - fewer than two references agree with dV within 0.01 mV or 25 % of dV (the logger error is the same in all channels);
   - the 3-day running median of dV is above 0.04 mV (a logger error has no lasting part);
   - |dV| is above 0.2 mV.
6. **Period test.** A period is corrected only if the correction lowers by at least 10 % the variability, around their 7-day running mean, of the thermocouples that are not references (at least 2 m deep). Otherwise the error is not common to the channels. Where there is no such thermocouple, at most 10 % of the hours may be rejected by the hourly guards.
7. **Short gaps.** Gaps of 3 days or less in the correction inside a corrected period are set to NaN, instead of jumping back to the uncorrected value.

The correction runs in `therm_depth`, before the variance, maintenance and surfaced-thermistor filters, so that these filters see the corrected series. `DTS1`-`DTS10` and `TS_10m` are computed as before, from the corrected temperatures.

![Method on the reference thermocouple](https://github.com/GEUS-Glaciology-and-Climate/GC-Net-level-1-data-processing/blob/update-thermistor/figures/stv/1_method_reference_thermocouple.png?raw=true)

![Before and after at three depths](https://github.com/GEUS-Glaciology-and-Climate/GC-Net-level-1-data-processing/blob/update-thermistor/figures/stv/2_before_after_three_depths.png?raw=true)

## Validation against the thesis

Same six stations and period (to 2007) as Table 4.3 of Sampson (2009), recomputed from `TS_raw` of the L1 files:

| Station | mean abs dV (µV) | thesis | mean abs dT (°C) | thesis | hourly noise before (°C) | after |
|---|---|---|---|---|---|---|
| Humboldt | 1.8 | 2.0 | 0.05 | 0.05 | 0.015 | 0.011 |
| Summit | 7.0 | 6.6 | 0.20 | 0.17 | 0.044 | 0.018 |
| Tunu-N | 4.7 | 4.5 | 0.12 | 0.12 | 0.039 | 0.023 |
| South Dome | 3.8 | 4.8 | 0.10 | 0.12 | 0.043 | 0.026 |
| NASA-E | 4.0 | 3.9 | 0.11 | 0.10 | 0.042 | 0.016 |
| NGRIP | 6.5 | 5.5 | 0.18 | 0.14 | 0.048 | 0.012 |

Hourly noise is the standard deviation of the hour-to-hour change, median over TS1-TS10.

The amplitude of dV grows after 2000 at all stations, as the thesis also found (its Figures 4.1-4.6).

![dV at the six stations](https://github.com/GEUS-Glaciology-and-Climate/GC-Net-level-1-data-processing/blob/update-thermistor/figures/stv/3_dV_six_stations.png?raw=true)

![Hourly noise before and after](https://github.com/GEUS-Glaciology-and-Climate/GC-Net-level-1-data-processing/blob/update-thermistor/figures/stv/4_noise_before_after.png?raw=true)

The NIST type T polynomials reproduce the NIST reference voltages (−20 °C = −0.757 mV, 100 °C = 4.279 mV). Table 4.1 of the thesis omits the coefficient c4 = 2.0032973554e-8 of the range −270 to 0 °C; the code uses the NIST values.

## Changes

- `lib/PROMICE_toolbox.py`: new `tc_temperature_to_mv`, `tc_mv_to_temperature`, `stv_smooth`, `stv_correct`; `therm_depth` calls `stv_correct` and writes `TS_raw1`-`TS_raw10`.
- `L1/L1_variable_list.csv`: `TS_raw1`-`TS_raw10` (`snow_temperature_i_before_stv_correction`).
- `tools/stv_illustration.py`: figures and statistics above (`figures/stv/`).
- `tools/stv_compare_sites.py`: one figure per station with a string (`figures/stv/sites/<site>.png`: dV and uncorrected hours, correction of each thermocouple, hourly noise per year, the two weeks with the most variable dV) and `figures/stv/sites/stv_site_summary.csv`.
- `tools/L1-analysis.py`: the TS overview ignores `TS_raw`.
- `release_note_2026.md`: method, validation, safeguards.
- In the same branch: Summit TS flag (four single hours 3-13 °C too cold in February 2006), Humboldt HW2 flag moved to the logger time (HS2 was 1.9 m too high for a week in June 2020), Tunu-N OSWR flag (2011-06-09 to 2011-09-01, albedo down to 0.48) and Humboldt HW1 flag (sonic noise in the polar night 2020-21) that replaces a wrong `hs_steps.py` row (HS1 had dropped 1.8 m for nothing).

## Result per station (L1 run log, share of the hours with a TS value, approximate)

- **91-99 %:** Summit, South Dome, NGRIP, KAR, GITS, CP2, Crawford Point 1, NASA-SE, Tunu-N, Petermann Glacier.
- Swiss Camp 84 %, DYE-2 77 %, Humboldt 69 %, NASA-E 57 %, NASA-U 53 %, Saddle 45 %.
- **Not corrected:** JAR1, JAR2 and Petermann ELA.
- The period test runs on the values before the later filters. This is a likely reason why Saddle 2003-2009 and NASA-E 2011-2022 are not corrected.

![Crawford Point 1](https://github.com/GEUS-Glaciology-and-Climate/GC-Net-level-1-data-processing/blob/update-thermistor/figures/stv/sites/CrawfordPoint1.png?raw=true)

## Not done

- The depth correction of chapter 5 (densification model, constant-depth profile), which addresses the phase of the seasonal cycle as the sensors sink.
- Humboldt 1996-12 to 1999-05 stays uncorrected: only TS1 recorded (TS2-TS10 are empty in the raw L0M as well), and one thermocouple cannot be corrected with itself.

## References

- Sampson, K. (2009). PhD thesis, chapter 4 (STV elimination) and chapter 5 (sensor depth).
- Cathles et al. (2007), as cited in Sampson (2009).
- NIST ITS-90 Thermocouple Database, type T.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
