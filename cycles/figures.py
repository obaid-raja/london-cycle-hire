"""Static charts for the README, drawn from the SQL results. Colours: teal for classic bikes, violet for e-bikes."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import FuncFormatter

SURFACE, INK, INK2, MUTED, GRID, AXIS = "#fbfcfc", "#0d1b1e", "#4a5a5e", "#8a989b", "#e2e8e9", "#c4cfd1"
TEAL, VIOLET, CORAL, LIGHT = "#0f9d8a", "#7c4dff", "#f26b4f", "#b9e4dd"
thousands = FuncFormatter(lambda v, _: f"{v / 1000:,.0f}k")


def _ax(h=4.8, w=9.5, title=None, sub=None, grid="y"):
    fig, ax = plt.subplots(figsize=(w, h), facecolor=SURFACE)
    ax.set_facecolor(SURFACE)
    for s in ["top", "right", "left"]:
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(colors=INK2, labelsize=10, length=0)
    ax.grid(axis=grid, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    if title:
        ax.set_title(title, loc="left", fontsize=12.5, fontweight="bold", color=INK,
                     pad=24 + (13 * sub.count("\n") if sub else 0))
    if sub:
        ax.text(0, 1.012, sub, transform=ax.transAxes, fontsize=9.5, color=MUTED, va="bottom")
    return fig, ax


def _save(fig, path):
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor=SURFACE)
    plt.close(fig)


def monthly(m: pd.DataFrame, path):
    """Stacked bars of classic and e-bike hires each month."""
    d = m.dropna(subset=["clean_hires"]).copy()
    d["classic"] = d["clean_hires"] - d["ebike_hires"]
    fig, ax = _ax(title="E-bikes are taking a bigger share of a flat total",
                  sub="Santander Cycles hires per month, June 2024 to May 2026")
    x = pd.to_datetime(d["month"])
    ax.bar(x, d["classic"], width=24, color=TEAL, label="Classic bikes")
    ax.bar(x, d["ebike_hires"], width=24, bottom=d["classic"], color=VIOLET, label="E-bikes")
    for xi, tot, sh in zip(x, d["clean_hires"], d["ebike_share_pct"]):
        if xi.month in (6, 12):
            ax.text(xi, tot + 12000, f"{sh:.0f}%\ne-bike", ha="center", fontsize=8.5, color=VIOLET)
    ax.yaxis.set_major_formatter(thousands)
    ax.set_ylim(0, d["clean_hires"].max() * 1.17)
    ax.legend(frameon=False, loc="upper left", fontsize=10, ncol=2)
    _save(fig, path)


def hourly(h: pd.DataFrame, path):
    fig, ax = _ax(title="Weekdays are for commuting, weekends for leisure",
                  sub="Average hires starting in each hour, June 2024 to May 2026")
    for t, colr, lw in [("Weekday", TEAL, 2.6), ("Weekend", CORAL, 2.0)]:
        d = h[h["day_type"] == t]
        ax.plot(d["hour"], d["avg_hires_per_day"], color=colr, linewidth=lw, marker="o", markersize=3.5)
    wd = h[h["day_type"] == "Weekday"].set_index("hour")["avg_hires_per_day"]
    we = h[h["day_type"] == "Weekend"].set_index("hour")["avg_hires_per_day"]
    # label each line where the two are far apart: weekends peak at lunchtime, weekdays dip
    ax.text(13, we[13] + 110, "Weekend", color=CORAL, fontsize=10.5, ha="center", fontweight="bold")
    ax.text(12.5, wd[13] - 230, "Weekday", color=TEAL, fontsize=10.5, ha="center", fontweight="bold")
    for hr in (8, 17):
        ax.annotate(f"{wd[hr]:,.0f} an hour", (hr, wd[hr]), xytext=(0, 10), textcoords="offset points",
                    ha="center", fontsize=9, color=INK2)
    ax.set_xticks(range(0, 24, 3), [f"{x:02d}:00" for x in range(0, 24, 3)])
    ax.set_xlim(-0.5, 23.5)
    ax.set_ylim(0, wd.max() * 1.15)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    _save(fig, path)


def trip_length(t: pd.DataFrame, path):
    fig, ax = _ax(title="E-bike trips are longer: fewer short hops, more 10 to 30 minute rides",
                  sub="Share of each bike type's hires by duration, June 2024 to May 2026 (%)")
    buckets = sorted(t["bucket"].unique())
    labels = [b.split(": ")[1] for b in buckets]
    w = 0.38
    for i, (model, colr) in enumerate([("Classic", TEAL), ("E-bike", VIOLET)]):
        d = t[t["bike_model"] == model].set_index("bucket").reindex(buckets)
        xs = [j + (i - 0.5) * (w + 0.02) for j in range(len(buckets))]
        ax.bar(xs, d["share_of_model_pct"], width=w, color=colr, label=model)
        for xx, v in zip(xs, d["share_of_model_pct"]):
            ax.text(xx, v + 0.6, f"{v:.0f}%", ha="center", fontsize=9, color=INK2)
    ax.set_xticks(range(len(buckets)), labels)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.legend(frameon=False, fontsize=10)
    _save(fig, path)
