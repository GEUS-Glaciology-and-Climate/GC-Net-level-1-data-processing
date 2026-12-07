# -*- coding: utf-8 -*-
"""Figures that illustrate the removal of the signal-to-voltage (STV) error of the thermocouple strings
(PROMICE_toolbox.stv_correct, after Sampson 2009 chapter 4 and Cathles et al. 2007).

The correction is applied here to the TS1-TS10 of the L1 hourly files as they are on disk. If the files already contain TS_raw1..
(L1 built with the correction), TS_raw is used as the input, so the figures always show uncorrected -> corrected.

Usage (repository root): python tools/stv_illustration.py   -> figures/stv/*.png
"""
import os
import sys
import warnings

warnings.simplefilter("ignore")
if os.path.basename(os.getcwd()) == "tools":
    os.chdir("..")
sys.path.insert(0, os.getcwd())
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from lib import PROMICE_toolbox as ptb

ptb.Msg = print
OUT = "figures/stv"
os.makedirs(OUT, exist_ok=True)

# colours: neutral grey for the values before the correction, then the first slots of a validated categorical palette
GREY, BLUE, ORANGE = "#9c9c9c", "#257de0", "#f47230"
INK, INK2 = "#191919", "#666666"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#e6e6e6",
                     "grid.linewidth": 0.6, "legend.frameon": False, "lines.linewidth": 1.0})

# stations of the thesis (Table 4.3) with its statistics: mean |dV| (mV), mean |dT| (degC)
THESIS = {"Humboldt": (0.0020, 0.051), "Summit": (0.0066, 0.172), "Tunu-N": (0.0045, 0.117),
          "SouthDome": (0.0048, 0.124), "NASA-E": (0.0039, 0.102), "NGRIP": (0.0055, 0.143)}
MAINT = {"SouthDome": "South Dome"}
TC = [f"TS{i}" for i in range(1, 11)]
DC = [f"DTS{i}" for i in range(1, 11)]


def read_l1(site):
    f = "L1/hourly/" + site + ".csv"
    with open(f, encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("# fields"):
                cols = line.split("=", 1)[1].strip().split(",")
                break
    use = ["timestamp"] + [c for c in cols if c in TC + DC or c.startswith("TS_raw")]
    df = pd.read_csv(f, comment="#", header=None, names=cols, usecols=use, na_values=["", "-999"])
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    df = df.dropna(subset=["timestamp"]).set_index("timestamp").asfreq("h")
    for k in range(1, 11):                       # input = values before the correction
        if f"TS_raw{k}" in df.columns:
            df[f"TS{k}"] = df[f"TS_raw{k}"]
    return df[[c for c in TC + DC if c in df.columns]]


def breaks(site):
    m = pd.read_csv("metadata/maintenance summary/" + MAINT.get(site, site) + ".csv")
    m["date"] = pd.to_datetime(m["date"], format="mixed", utc=True, errors="coerce")
    nd = [c for c in m.columns if c.startswith("NewDepth")]
    return m.loc[m[nd].notnull().all(axis=1) & m.date.notna(), "date"].tolist()


def naive(ix):
    return ix.tz_convert(None) if ix.tz is not None else ix


results = {}
for site in THESIS:
    df = read_l1(site).loc[:"2007-12-31"]
    new, res = ptb.stv_correct(df, TC, DC, breaks=breaks(site), site=site)
    results[site] = (df, new, res)

# ------------------------------------------------------------------------------------------------------------------------------
# Figure 1: the method on the reference thermocouple of Summit
site = "Summit"
df, new, res = results[site]
year = slice("2003-01-01", "2003-12-31")
zoom = slice("2003-03-10", "2003-03-24")
d = df.loc[year]
ref = d[DC].median().idxmax().replace("D", "")          # deepest thermocouple of the year
v = ptb.tc_temperature_to_mv(d[ref].values)
t = (d.index - d.index[0]).total_seconds().values / 86400
sm = ptb.stv_smooth(v, t)                              # same window, degree and blocks as stv_correct
sm_T = ptb.tc_mv_to_temperature(sm)
ix = naive(d.index)
fig, ax = plt.subplots(3, 1, figsize=(9, 8.2), gridspec_kw={"height_ratios": [1.2, 1.2, 1]})
ax[0].plot(ix, d[ref], color=GREY, lw=0.6, label=f"{ref} measured (deepest, {d['D' + ref].median():.1f} m)")
ax[0].plot(ix, sm_T, color=ORANGE, lw=1.6, label="running 9th-order polynomial (365-day window)")
ax[0].axvspan(pd.Timestamp(zoom.start), pd.Timestamp(zoom.stop), color="#f2f2f2", zorder=0)
ax[0].set_ylabel("temperature (°C)")
ax[0].set_title("1. Fit a smooth running polynomial to the deepest thermocouple (Summit, 2003)", loc="left", color=INK)
ax[0].legend(loc="upper left")
z = d.loc[zoom]
iz = naive(z.index)
smz = pd.Series(sm_T, index=d.index).loc[zoom]
ax[1].plot(iz, z[ref], color=GREY, lw=0.9, label=f"{ref} measured")
ax[1].plot(iz, smz, color=ORANGE, lw=1.6, label="polynomial")
ax[1].set_ylabel("temperature (°C)")
ax[1].set_title("Two weeks (grey band above): the deep thermocouple should be smooth, the wiggles are the logger error",
                loc="left", color=INK)
ax[1].legend(loc="upper left")
dv = pd.Series(v - sm, index=d.index).loc[zoom] * 1000
ax[2].plot(iz, dv, color=BLUE, lw=0.9)
ax[2].axhline(0, color=INK2, lw=0.6)
ax[2].set_ylabel("dV (µV)")
ax[2].set_title("2. dV = measured voltage − polynomial voltage (type T, NIST ITS-90)",
                loc="left", color=INK)
for a in ax[1:]:
    a.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d %b"))
fig.tight_layout()
fig.savefig(OUT + "/1_method_reference_thermocouple.png", dpi=130)
plt.close(fig)

# ------------------------------------------------------------------------------------------------------------------------------
# Figure 2: before / after for thermocouples at three depths (Summit, same two weeks)
dep = df.loc[zoom, DC].median()
order = dep.sort_values().index
pick = [order[1], order[len(order) // 2], order[-1]]
fig, ax = plt.subplots(len(pick), 1, figsize=(9, 7), sharex=True)
for a, dcol in zip(ax, pick):
    c = dcol[1:]
    a.plot(iz, df.loc[zoom, c], color=GREY, lw=0.9, label="before (TS_raw)")
    a.plot(iz, new.loc[zoom, c], color=BLUE, lw=1.3, label="after (TS)")
    a.set_ylabel("°C")
    a.set_title(f"{c}, {dep[dcol]:.1f} m deep", loc="left", color=INK)
ax[0].legend(loc="upper left", ncol=2)
ax[-1].xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d %b %Y"))
fig.suptitle("3. dV is removed from the voltage of every thermocouple (Summit, March 2003)", x=0.01, ha="left", color=INK)
fig.tight_layout()
fig.savefig(OUT + "/2_before_after_three_depths.png", dpi=130)
plt.close(fig)

# ------------------------------------------------------------------------------------------------------------------------------
# Figure 3: dV over the record of the six stations of the thesis
fig, ax = plt.subplots(len(THESIS), 1, figsize=(9, 10), sharex=True, sharey=True)
rows = []
for a, s in zip(ax, THESIS):
    df_s, new_s, res_s = results[s]
    a.plot(naive(res_s.index), res_s.dV_mV * 1000, color=BLUE, lw=0.3)
    a.axhline(0, color=INK2, lw=0.5)
    m_dv = res_s.dV_mV.abs().mean()
    d_t = (new_s[TC] - df_s[TC]).abs().stack().mean()
    rows.append((s, m_dv, THESIS[s][0], d_t, THESIS[s][1]))
    a.set_title(f"{s}: mean |dV| {m_dv * 1000:.1f} µV (thesis {THESIS[s][0] * 1000:.1f}),"
                f" mean |dT| {d_t:.2f} °C (thesis {THESIS[s][1]:.2f})", loc="left", color=INK, fontsize=8.5)
    a.set_ylabel("dV (µV)")
ax[0].set_ylim(-60, 60)
fig.suptitle("dV over the records to 2007 (axis cut at ±60 µV); compare Sampson (2009) Figures 4.1-4.6 and Table 4.3",
             x=0.01, ha="left", color=INK)
fig.tight_layout()
fig.savefig(OUT + "/3_dV_six_stations.png", dpi=130)
plt.close(fig)

# ------------------------------------------------------------------------------------------------------------------------------
# Figure 4: noise of the thermocouples before and after (std of the hour-to-hour change, median over the thermocouples)
noise = []
for s in THESIS:
    df_s, new_s, res_s = results[s]
    ok = res_s.dV_mV.notna()
    b = df_s.loc[ok, TC].diff().std().median()
    a_ = new_s.loc[ok, TC].diff().std().median()
    noise.append((s, b, a_))
noise = pd.DataFrame(noise, columns=["site", "before", "after"]).set_index("site")
fig, ax = plt.subplots(figsize=(8, 3.6))
y = np.arange(len(noise))
ax.barh(y + 0.2, noise.before, height=0.38, color=GREY, label="before (TS_raw)")
ax.barh(y - 0.2, noise.after, height=0.38, color=BLUE, label="after (TS)")
for k, (b, a_) in enumerate(zip(noise.before, noise.after)):
    ax.text(b + 0.001, k + 0.2, f"{b:.3f}", va="center", fontsize=8, color=INK2)
    ax.text(a_ + 0.001, k - 0.2, f"{a_:.3f}", va="center", fontsize=8, color=INK)
ax.set_yticks(y, noise.index)
ax.invert_yaxis()
ax.grid(axis="y", visible=False)
ax.set_xlabel("standard deviation of the hour-to-hour change (°C), median over TS1-TS10")
ax.set_title("Hourly noise of the thermocouples (hours with a correction, records to 2007)", loc="left", color=INK)
ax.legend(loc="lower right")
fig.tight_layout()
fig.savefig(OUT + "/4_noise_before_after.png", dpi=130)
plt.close(fig)

stats = pd.DataFrame(rows, columns=["site", "mean_abs_dV_mV", "thesis_dV_mV", "mean_abs_dT_C", "thesis_dT_C"]).set_index("site")
stats = stats.join(noise)
stats.round(4).to_csv(OUT + "/stv_statistics.csv")
print(stats.round(4).to_string())
