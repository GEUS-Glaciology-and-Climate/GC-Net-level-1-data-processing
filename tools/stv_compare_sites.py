# -*- coding: utf-8 -*-
"""Ad hoc comparison of the thermocouple temperatures before and after the STV correction (PROMICE_toolbox.stv_correct),
one multipanel figure per station with a string: figures/stv/sites/<site>.png, plus figures/stv/sites/stv_site_summary.csv.

Panels: (a) dV over the record, with the hours left uncorrected and the maintenance visits; (b) correction applied to each
thermocouple (TS - TS_raw); (c) hourly noise per year before and after; (d) the two weeks with the most variable dV, for the
deepest, a middle and the shallowest thermocouple.

RECOMPUTE = True: the correction is recomputed from TS_raw of the L1 files. TS_raw has already passed the filters, so the periods
corrected can differ from those of the L1 files: only to try out a change. RECOMPUTE = False: TS and TS_raw as in L1 (note: L1 is
rounded to 0.01 degC, so corrections below 0.005 degC look like no correction).

Usage (repository root): python tools/stv_compare_sites.py [site ...]   (no site: all stations with TS_raw in L1/hourly)
"""
import os
import sys
import glob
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
import matplotlib.dates as mdates
from lib import PROMICE_toolbox as ptb

RECOMPUTE = False
OUT = "figures/stv/sites"
os.makedirs(OUT, exist_ok=True)
ptb.Msg = lambda s: print("   " + s)

GREY, BLUE, ORANGE = "#9c9c9c", "#257de0", "#f47230"
INK, INK2 = "#191919", "#666666"
plt.rcParams.update({"font.size": 8.5, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#e6e6e6",
                     "grid.linewidth": 0.6, "legend.frameon": False, "lines.linewidth": 1.0})
TC = [f"TS{i}" for i in range(1, 11)]
DC = [f"DTS{i}" for i in range(1, 11)]
MAINT = {"SouthDome": "South Dome", "CrawfordPoint1": "Crawford Point 1", "PetermannGlacier": "Petermann Glacier",
         "PetermannELA": "Petermann ELA", "SwissCamp": "Swiss Camp"}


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
    return df.dropna(subset=["timestamp"]).set_index("timestamp").sort_index().asfreq("h")


def breaks(site):
    f = "metadata/maintenance summary/" + MAINT.get(site, site) + ".csv"
    if not os.path.exists(f):
        f = "metadata/maintenance summary/" + site + ".csv"
    if not os.path.exists(f):
        return []
    m = pd.read_csv(f)
    m["date"] = pd.to_datetime(m["date"], format="mixed", utc=True, errors="coerce")
    nd = [c for c in m.columns if c.startswith("NewDepth")]
    return m.loc[m[nd].notnull().all(axis=1) & m.date.notna(), "date"].tolist()


def naive(ix):
    return ix.tz_convert(None) if ix.tz is not None else ix


def runs(mask, ix):
    """start and end of the runs of True in mask"""
    m = np.asarray(mask, dtype=int)
    d = np.diff(np.r_[0, m, 0])
    return [(ix[a], ix[b - 1]) for a, b in zip(np.where(d == 1)[0], np.where(d == -1)[0])]


def noise(x):
    """standard deviation of the hour-to-hour change, median over the thermocouples"""
    return x.diff().std().median()


def one_site(site):
    df = read_l1(site)
    raw = pd.DataFrame({c: df["TS_raw" + c[2:]] for c in TC if "TS_raw" + c[2:] in df}, index=df.index)
    tcs = list(raw.columns)
    dcs = ["D" + c for c in tcs]
    has = raw.notna().any(axis=1)
    if not has.any():
        return None
    br = breaks(site)
    if RECOMPUTE:
        inp = raw.join(df[dcs])
        new, res = ptb.stv_correct(inp, tcs, dcs, breaks=br, site=site)
        after = new[tcs]
        dv = res.dV_mV
    else:
        after = df[tcs]
        # dV is not stored in L1: median over the thermocouples of the voltage difference, 0 to rounding where uncorrected
        dmv = ptb.tc_temperature_to_mv(raw.values.astype(float)) - ptb.tc_temperature_to_mv(after.values.astype(float))
        dv = pd.DataFrame(dmv, index=df.index).median(axis=1)
        dv = dv.where((after - raw).abs().max(axis=1) > 0)
    corrected = has & dv.notna() if RECOMPUTE else has & ((after - raw).abs().max(axis=1) > 0)
    unc = has & ~corrected
    diff = after - raw

    # crop to the period with a string
    i0, i1 = has[has].index[[0, -1]]
    sl = slice(i0, i1)
    raw, after, diff, dv, unc, has_s = raw.loc[sl], after.loc[sl], diff.loc[sl], dv.loc[sl], unc.loc[sl], has.loc[sl]
    D = df.loc[sl, dcs]
    ix = naive(raw.index)

    fig = plt.figure(figsize=(11, 11.5))
    gs = fig.add_gridspec(4, 3, height_ratios=[1, 1, 0.9, 1.1], hspace=0.55, wspace=0.28, top=0.95)
    axa = fig.add_subplot(gs[0, :])
    axb = fig.add_subplot(gs[1, :], sharex=axa)
    axc = fig.add_subplot(gs[2, :])
    axd = [fig.add_subplot(gs[3, k]) for k in range(3)]

    # (a) dV
    for a, b in runs(unc.values, ix):
        axa.axvspan(a, b + pd.Timedelta("1h"), color=ORANGE, alpha=0.18, lw=0)
    axa.plot(ix, dv * 1000, color=BLUE, lw=0.3)
    axa.axhline(0, color=INK2, lw=0.5)
    for b in br:
        if i0 <= b <= i1:
            axa.axvline(naive(pd.DatetimeIndex([b]))[0], color=INK2, lw=0.8, ls="--")
    if dv.notna().any():
        lo, hi = np.nanpercentile(dv * 1000, [0.2, 99.8])
        lim = max(abs(lo), abs(hi), 10) * 1.3
        axa.set_ylim(-lim, lim)
    axa.set_ylabel("dV (µV)")
    n_has = int(has_s.sum())
    pct = 100 * (1 - unc.sum() / n_has)
    axa.set_title(f"(a) Logger voltage error dV. Corrected: {pct:.1f} % of the {n_has / 24:.0f} days with a TS value. "
                  "Orange: uncorrected, dashed: maintenance (string reset)", loc="left", color=INK)

    # (b) correction applied
    for c in tcs:
        axb.plot(ix, diff[c], color=BLUE, lw=0.25, alpha=0.5)
    axb.axhline(0, color=INK2, lw=0.5)
    if diff.notna().any().any():
        lo, hi = np.nanpercentile(diff.values[np.isfinite(diff.values)], [0.1, 99.9])
        lim = max(abs(lo), abs(hi), 0.2) * 1.3
        axb.set_ylim(-lim, lim)
    mx = diff.abs().max().max()
    axb.set_ylabel("TS − TS_raw (°C)")
    axb.set_title(f"(b) Correction of each thermocouple (one line each). Mean |dT| {diff.abs().stack().mean():.3f} °C, "
                  f"max {mx:.2f} °C", loc="left", color=INK)
    axa.xaxis.set_major_locator(mdates.YearLocator(2 if (i1 - i0).days > 3650 else 1))
    axa.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    plt.setp(axa.get_xticklabels(), visible=False)

    # (c) noise per year
    yrs = sorted(set(raw.index.year))
    nb, na_ = [], []
    for y in yrs:
        m = (raw.index.year == y) & corrected.loc[sl].values
        nb.append(noise(raw.loc[m]) if m.sum() > 24 * 30 else np.nan)
        na_.append(noise(after.loc[m]) if m.sum() > 24 * 30 else np.nan)
    axc.plot(yrs, nb, "o-", color=GREY, ms=4, label="before (TS_raw)")
    axc.plot(yrs, na_, "o-", color=BLUE, ms=4, label="after (TS)")
    axc.set_ylim(bottom=0)
    axc.set_xticks(yrs[:: 2 if len(yrs) > 14 else 1])
    axc.set_ylabel("°C")
    axc.legend(loc="upper left", ncol=2)
    nb_all, na_all = noise(raw.loc[corrected.loc[sl].values]), noise(after.loc[corrected.loc[sl].values])
    axc.set_title(f"(c) Hourly noise (std of the hour-to-hour change, median over the thermocouples, corrected hours, "
                  f"years with >30 days): {nb_all:.3f} → {na_all:.3f} °C", loc="left", color=INK)

    # (d) two weeks with the most variable dV
    s = dv.rolling(24 * 14, center=True, min_periods=24 * 12).std()
    if s.notna().any():
        c0 = s.idxmax()
        w = slice(c0 - pd.Timedelta("7D"), c0 + pd.Timedelta("7D"))
        dep = D.loc[w].median()
        valid = [c for c in tcs if raw.loc[w, c].notna().mean() > 0.8]
        if dep.notna().any():
            order = sorted(valid, key=lambda c: -dep.get("D" + c, np.nan) if np.isfinite(dep.get("D" + c, np.nan)) else 0)
        else:                                              # no depth: smallest variation first
            order = sorted(valid, key=lambda c: raw.loc[w, c].std())
        pick = [order[0], order[len(order) // 2], order[-1]] if len(order) >= 3 else order
        iw = naive(raw.loc[w].index)
        for a, c in zip(axd, pick):
            a.plot(iw, raw.loc[w, c], color=GREY, lw=0.9, label="before")
            a.plot(iw, after.loc[w, c], color=BLUE, lw=1.2, label="after")
            dd = dep.get("D" + c, np.nan)
            a.set_title(f"{c}, " + (f"{dd:.1f} m" if np.isfinite(dd) else "depth unknown"), loc="left", color=INK)
            a.xaxis.set_major_locator(mdates.DayLocator(interval=4))
            a.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
        axd[0].set_ylabel("°C")
        axd[0].legend(loc="best", fontsize=7.5)
        fig.text(0.01, axd[0].get_position().y1 + 0.035,
                 f"(d) The two weeks with the most variable dV ({c0:%B %Y}): deepest, middle and shallowest thermocouple",
                 color=INK, fontsize=9)
    else:
        c0 = None
        for a in axd:
            a.set_visible(False)

    fig.suptitle(f"{site}: thermocouple temperatures before and after the STV correction", x=0.01, ha="left", color=INK,
                 fontsize=11, y=0.985)
    fig.savefig(f"{OUT}/{site}.png", dpi=120, bbox_inches="tight")
    plt.close(fig)

    long_unc = [f"{a:%Y-%m-%d}..{b:%Y-%m-%d}" for a, b in runs(unc.values, raw.index) if (b - a).days >= 30]
    return dict(site=site, start=f"{i0:%Y-%m-%d}", end=f"{i1:%Y-%m-%d}", days_with_TS=round(n_has / 24),
                pct_corrected=round(pct, 1), mean_abs_dV_uV=round(float(np.nanmean(np.abs(dv))) * 1000, 2) ,
                mean_abs_dT_C=round(float(diff.abs().stack().mean()), 3), max_abs_dT_C=round(float(mx), 2),
                noise_before_C=round(nb_all, 4), noise_after_C=round(na_all, 4), uncorrected_30d_or_more=" ".join(long_unc))


if __name__ == "__main__":
    sites = sys.argv[1:]
    if not sites:
        sites = []
        for f in sorted(glob.glob("L1/hourly/*.csv")):
            with open(f, encoding="utf-8") as fh:
                for line in fh:
                    if line.startswith("# fields"):
                        if "TS_raw1" in line:
                            sites.append(os.path.basename(f)[:-4])
                        break
    rows = []
    for site in sites:
        print(site)
        r = one_site(site)
        if r:
            rows.append(r)
    out = pd.DataFrame(rows).set_index("site")
    f = f"{OUT}/stv_site_summary.csv"
    if os.path.exists(f) and len(sites) < 19:                  # a run on a few sites updates their rows only
        old = pd.read_csv(f, index_col="site")
        out = pd.concat([old.drop(index=[s for s in out.index if s in old.index]), out]).sort_index()
    out.to_csv(f)
    pd.set_option("display.width", 250)
    print(out.drop(columns="uncorrected_30d_or_more").to_string())
