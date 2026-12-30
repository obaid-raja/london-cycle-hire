"""London's bike share: replay a day, see which stations are about to run out, plan van trips, and forecast demand."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from cycles import canvas, forecast, live, plan, risk

ROOT = Path(__file__).resolve().parent
APP, TABLES = ROOT / "data" / "app", ROOT / "outputs" / "tables"
BG, PANEL, LINE, INK, MUTED = "#0A1215", "#121E22", "#22343A", "#E8F1F0", "#93A9AC"
TEAL, VIOLET, CORAL, SKY, SAND, GREY = "#2BD4B4", "#A78BFA", "#FF7A5C", "#5BB8FF", "#F3C969", "#4A6269"
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
PAGES = ["Replay a day", "Live network", "Stations", "Plan a ride", "Demand", "How it works"]

st.set_page_config(page_title="London's bike share", page_icon="🚲", layout="wide")
st.markdown(f"""<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=Inter:wght@400;500;600&display=swap');
html, body, .stMarkdown, button, input {{ font-family: Inter, system-ui, sans-serif; }}
.block-container {{ padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1340px; }}
header[data-testid="stHeader"] {{ background: transparent; }}
h1, h2, h3, .kpi b {{ font-family: 'Space Grotesk', Inter, sans-serif !important; letter-spacing: -.02em; }}
.hero {{ display: grid; grid-template-columns: 1fr auto; gap: 30px; align-items: end; padding: 6px 2px 14px; }}
.hero h1 {{ font-size: clamp(30px, 4.4vw, 54px); line-height: 1.02; margin: 0; padding: 0; font-weight: 700; }}
.hero h1 em {{ font-style: normal; color: {TEAL}; }}
.hero p {{ color: #B9CACB; font-size: 16px; max-width: 700px; margin: 12px 0 0; line-height: 1.55; }}
.hero .mix {{ width: 270px; font-size: 13px; color: {MUTED}; }} .mix .track {{ display: flex; height: 12px; border-radius: 6px; overflow: hidden; margin: 6px 0; gap: 2px; }}
.kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin: 6px 0 14px; }}
.kpi {{ background: {PANEL}; border: 1px solid {LINE}; border-radius: 14px; padding: 14px 16px; }}
.kpi span {{ display: block; color: {MUTED}; font-size: 12.5px; }} .kpi b {{ display: block; font-size: 29px; line-height: 1.2; margin: 3px 0; font-weight: 700; }}
.note {{ background: {PANEL}; border: 1px solid {LINE}; border-radius: 14px; padding: 15px 18px; color: #C9D8D8; line-height: 1.6; margin: 8px 0 14px; }}
.note b {{ color: {INK}; }}
.foot {{ border-top: 1px solid {LINE}; margin-top: 34px; padding-top: 16px; color: {MUTED}; font-size: 13px; line-height: 1.7; }} .foot a {{ color: {TEAL}; }}
@media (max-width: 760px) {{ .hero {{ grid-template-columns: 1fr; }} }}
</style>""", unsafe_allow_html=True)


# ---------- data ----------
@st.cache_data(show_spinner=False)
def table(name):
    return pd.read_parquet(APP / f"{name}.parquet")


@st.cache_data(show_spinner=False)
def csv(path, day=None):
    return pd.read_csv(path, parse_dates=[day] if day else None)


@st.cache_data(show_spinner=False)
def models():
    return json.loads((APP / "models.json").read_text(encoding="utf-8"))


@st.cache_resource(show_spinner=False)
def risk_table():
    z = np.load(APP / "risk.npz")
    return z["table"], {s: i for i, s in enumerate(z["ids"])}


@st.cache_data
def holidays():
    return pd.to_datetime(json.loads((APP / "bank_holidays.json").read_text()))


@st.cache_data
def docks():
    return pd.read_csv(APP / "docks.csv", dtype={"station_id": str})


@st.cache_data(ttl=120, show_spinner="Asking TfL what's on the stands…")
def try_live():
    """Live stock and its time, or (None, None) when TfL can't be reached. Failures are cached too, so pages stay quick."""
    try:
        s = live.fetch()
        return (s, london_now()) if len(s) else (None, None)
    except Exception:
        return None, None


@st.cache_data(ttl=1800, show_spinner="Getting the weather forecast…")
def weather_ahead():
    try:
        return forecast.live_weather(7)
    except Exception:
        return None


def london_now():
    return pd.Timestamp.now(tz="Europe/London").tz_localize(None)


@st.cache_data(show_spinner="Working out the best van trips…")
def van_plan(s, trips, capacity):
    return plan.solve(s, trips=trips, capacity=capacity)


# ---------- drawing ----------
def kpis(items):
    st.markdown('<div class="kpis">' + "".join(f"<div class='kpi'><span>{a}</span><b style='color:{c}'>{b}</b><span>{d}</span></div>"
                                               for a, b, d, c in items) + "</div>", unsafe_allow_html=True)


def note(html):
    st.markdown(f'<div class="note">{html}</div>', unsafe_allow_html=True)


def chart(fig, h=340, y=None, x=None, legend=True, hover="x unified"):
    fig.update_layout(height=h, margin=dict(l=8, r=12, t=36 if legend else 12, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color="#B9CACB", size=13, family="Inter, sans-serif"), hovermode=hover, showlegend=legend,
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0), hoverlabel=dict(bgcolor="#1A2A2F", font_color=INK), bargap=.18)
    fig.update_xaxes(title=x, gridcolor="rgba(0,0,0,0)", linecolor=LINE, zeroline=False, automargin=True)
    fig.update_yaxes(title=y, gridcolor="#1B2B30", zeroline=False, automargin=True)
    st.plotly_chart(fig, theme=None, config={"displayModeBar": False})


def rgba(c, a):
    return f"rgba({int(c[1:3], 16)},{int(c[3:5], 16)},{int(c[5:7], 16)},{a})"


def pct(p):
    return "no history" if np.isnan(p) else "under 1%" if p < .01 else f"{100 * p:.0f}%"


def risk_colour(e, f):
    if np.isnan(e):
        return GREY
    if max(e, f) < .2:
        return "#2F7F72"
    return (CORAL if e >= f else SKY) if max(e, f) >= .5 else ("#B8705E" if e >= f else "#4C80A6")


def clock(h):
    return f"{h % 24:02d}:00"


def hero():
    h = csv_json("headline_numbers")
    e = h["ebike_share_y2"]
    st.markdown(f"""<div class="hero"><div><h1>18 million rides.<br><em>Where will the next bike be?</em></h1>
<p>Every Santander Cycles hire in London from June 2024 to May 2026, joined to TfL's live feed. Replay a day, see which stations are
about to run out, plan the vans, or check a ride before you set off.</p></div>
<div class="mix">Hires by bike type, latest year<div class="track"><div style="width:{100 - e}%;background:{TEAL}"></div><div style="width:{e}%;background:{VIOLET}"></div></div>
<span style="color:{TEAL}">Classic {100 - e:.0f}%</span> · <span style="color:{VIOLET}">E-bike {e:.0f}%</span></div></div>""", unsafe_allow_html=True)


@st.cache_data
def csv_json(name):
    return json.loads((TABLES / f"{name}.json").read_text(encoding="utf-8"))


# ---------- pages ----------
@st.cache_data(show_spinner="Loading the day…")
def replay_page(day):
    t = table("replay_trips")
    return canvas.replay(t[t["day"] == day], table("stations"))


@st.cache_data
def replay_facts(day):
    t = table("replay_trips")
    t = t[t["day"] == day]
    s, e = t["start_min"].to_numpy(), (t["start_min"] + t["minutes"]).to_numpy()
    moving = np.array([((s <= m) & (e > m)).sum() for m in range(1440)])
    early = pd.concat([-t[s < 600].groupby("from_id").size(), t[e < 600].groupby("to_id").size()]).groupby(level=0).sum()
    return int(moving.max()), int(moving.argmax()), float(t["ebike"].mean()), float(t["minutes"].median()), early.idxmin(), int(early.min())


def page_replay():
    d = table("replay_days").set_index("label")
    label = st.segmented_control("Day", list(d.index), default="Busiest day", required=True, label_visibility="collapsed", key="replay_day")
    r = d.loc[label]
    peak, at, ebike, mins, sid, lost = replay_facts(r["day"])
    st.iframe(replay_page(r["day"]), height=690)
    st.caption("Each dot is one real hire, moving in a straight line from its start station to its end station: TfL publishes the two ends and the "
               "times, not the route. Hires over three hours, and about 4% whose station is no longer on TfL's list, are not drawn. Click the map, then scroll to zoom.")
    kpis([(f"{pd.Timestamp(r['day']):%A %d %B %Y}", f"{r['hires']:,.0f}", f"hires, against {r['typical']:,.0f} on a typical {'weekend day' if r['dow'] > 5 else 'weekday'}", INK),
          ("Most bikes moving at once", f"{peak:,}", f"at {at // 60:02d}:{at % 60:02d}", TEAL),
          ("On e-bikes", f"{100 * ebike:.0f}%", f"median hire {mins:.0f} minutes", VIOLET),
          ("Weather", f"{r['temp_c']:.0f}°C", f"{r['rain_mm']:.1f} mm of rain", SKY)])
    names = table("stations").set_index("station_id")["station"]
    room = docks().set_index("station_id")["docks"].get(sid, 999)
    vans = f". It has {room} docks, so vans must have brought more in" if -lost > room else ""
    extra = " This was the week of the September 2025 Tube strike, when commuters switched to bikes." if label == "Busiest day" else ""
    note(f"<b>Watch the orange circles grow from 07:00.</b> Riders leave some stations far faster than bikes come back. By 10:00 on this day, "
         f"{names.get(sid, sid)} had seen <b>{-lost} more bikes leave than arrive</b>{vans}.{extra}")


def stock_controls():
    """Where the starting stock comes from: TfL now, or a scenario. Returns stations, day class, hour, description."""
    now_df, now = try_live()
    options = ["Right now", "What if?"] if now_df is not None else ["What if?"]
    if now_df is None:
        st.warning("TfL's live feed can't be reached at the moment, so this page is showing a scenario. Refresh to try again.")
    mode = st.segmented_control("Starting point", options, default=options[0], required=True, key="stock_mode_" + str(len(options)))
    if mode == "Right now":
        return now_df.copy(), risk.day_class(now, holidays()), now.hour, f"TfL stock at {now:%H:%M}, {now:%A %d %B}"
    a, b, c = st.columns(3)
    cls = a.selectbox("Kind of day", range(4), index=risk.day_class(london_now(), holidays()), format_func=lambda i: risk.CLASSES[i])
    hour = b.slider("Starting at", 0, 23, 7, format="%d:00")
    fill = c.slider("Docks holding a bike at the start", 10, 90, 50, 5, format="%d%%")
    s = docks().copy()
    s["bikes"] = (s["docks"] * fill / 100).round().astype(int)
    s["free"], s["ebikes"] = s["docks"] - s["bikes"], 0
    return s, cls, hour, f"every station {fill}% full at {clock(hour)}"


def add_risk(s, cls, hour, horizon):
    tab, pos = risk_table()
    s = s.assign(i=s["station_id"].map(pos))
    known = s["i"].notna().to_numpy()
    i = s["i"].fillna(0).astype(int).to_numpy()
    s["empty"] = np.where(known, risk.lookup(tab[0], i, cls, hour, horizon, s["bikes"]), np.nan)
    s["full"] = np.where(known, risk.lookup(tab[1], i, cls, hour, horizon, s["free"]), np.nan)
    need_b = np.where(known, risk.needed(tab[0], i, cls, hour, horizon), 0)
    need_d = np.where(known, risk.needed(tab[1], i, cls, hour, horizon), 0)
    s["low"], s["high"] = plan.safe_range(s["bikes"] + s["free"], need_b, need_d)      # working docks only
    return s


def page_live():
    s, cls, hour, desc = stock_controls()
    a, b, c = st.columns(3)
    horizon = a.segmented_control("Look ahead", [1, 2, 3], default=2, required=True, format_func=lambda k: f"{k} hour{'s' * (k > 1)}")
    trips = b.slider("Van trips available", 0, 60, 25, 5)
    capacity = c.slider("Bikes per van", 5, 30, 20, 5)
    s = add_risk(s, cls, hour, horizon)
    p = van_plan(s[["lat", "lon", "bikes", "low", "high"]], trips, capacity)
    after = add_risk(s.assign(bikes=plan.apply(s["bikes"], p), free=s["bikes"] + s["free"] - plan.apply(s["bikes"], p)), cls, hour, horizon)
    e0, f0, e1, f1 = (int((x > .5).sum()) for x in (s["empty"], s["full"], after["empty"], after["full"]))
    kpis([("Bikes ready to hire", f"{s['bikes'].sum():,}", f"{100 * s['bikes'].sum() / max(1, (s['bikes'] + s['free']).sum()):.0f}% of working docks are filled", INK),
          (f"Likely to run empty by {clock(hour + horizon)}", f"{e0}", f"stations, including {int((s['bikes'] == 0).sum())} empty already", CORAL),
          (f"Likely to fill up by {clock(hour + horizon)}", f"{f0}", f"stations, including {int((s['free'] == 0).sum())} full already", SKY),
          ("After the van plan", f"{e0 + f0} → {e1 + f1}", f"stations at risk, moving {int(p['bikes'].sum())} bikes in {len(p)} trips", TEAL)])
    names = s["name"].tolist()
    pts = [(r.lat, r.lon, 3 + 5 * max(0, np.nan_to_num(max(r.empty, r.full))), risk_colour(r.empty, r.full),
            f"{r.name}\n{r.bikes} bikes, {r.free} free docks\nRuns empty within {horizon}h: {pct(r.empty)}\nFills up within {horizon}h: {pct(r.full)}")
           for r in s.drop(columns=["i"]).itertuples(index=False)]
    lines = [(int(r["from"]), int(r["to"]), 1 + r["bikes"] / 9, SAND) for _, r in p.iterrows()]
    st.iframe(canvas.stations(pts, lines, [(CORAL, "Likely to run empty"), (SKY, "Likely to fill up"), ("#2F7F72", "Safe (risk under 20%)"), (SAND, "Van trip"), (GREY, "No history")]), height=620)
    st.caption(f"Starting from {desc}. Risk is counted from the start of the hour, for {risk.CLASSES[cls].replace("Weekday", "weekdays").replace("Weekend", "weekends")}; “likely” means over 50%.")
    l, r = st.columns(2)
    with l:
        st.subheader("Van trips, biggest first")
        if len(p):
            st.dataframe(pd.DataFrame({"From": [names[i] for i in p["from"]], "To": [names[i] for i in p["to"]], "Bikes": p["bikes"], "km": p["km"].round(1)}),
                         hide_index=True, height=360, column_config={"From": st.column_config.TextColumn(width=190), "To": st.column_config.TextColumn(width=190),
                                                                  "Bikes": st.column_config.ProgressColumn(format="%d", min_value=0, max_value=capacity, width=90), "km": st.column_config.NumberColumn(format="%.1f", width=45)})
        else:
            st.info("No useful trips: either no vans are available or every station is within its safe range.")
    with r:
        st.subheader("Stations most at risk")
        w = s.assign(worst=s[["empty", "full"]].max(axis=1)).query("bikes > 0 and free > 0").nlargest(40, "worst")
        cfg = {k: st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1, width=100) for k in ("Runs empty", "Fills up")}
        cfg |= {"Station": st.column_config.TextColumn(width=180), "Bikes": st.column_config.NumberColumn(width=50), "Free docks": st.column_config.NumberColumn(width=70)}
        st.dataframe(pd.DataFrame({"Station": w["name"], "Bikes": w["bikes"], "Free docks": w["free"], "Runs empty": w["empty"], "Fills up": w["full"]}),
                     hide_index=True, height=360, column_config=cfg)
    note("<b>How to read this.</b> The risk is the share of comparable past days on which riders alone would have emptied (or filled) the station from "
         "this starting stock. The plan keeps each station between the bikes it needs and the docks it needs, at 80% confidence. It ignores traffic, "
         "van locations and crew shifts, and TfL's own operators may already be on their way. Around Christmas and other unusual days, demand differs from the history used here.")


def station_pick(label, key, default):
    s = table("stations").merge(docks()[["station_id"]], on="station_id").sort_values("station")
    ids = s["station_id"].tolist()
    names = s.set_index("station_id")["station"]
    return st.selectbox(label, ids, index=ids.index(default) if default in ids else 0, format_func=names.get, key=key)


def page_stations():
    a, b = st.columns([3, 2])
    with a:
        sid = station_pick("Station", "station", "001072")
    with b:
        cls = st.selectbox("Kind of day", range(4), index=risk.day_class(london_now(), holidays()), format_func=lambda i: risk.CLASSES[i], key="station_class")
    meta = table("stations").set_index("station_id")
    m = table("station_monthly").query("station_id == @sid").sort_values("month")
    last = m.tail(12)
    h = table("station_hourly").query("station_id == @sid and is_weekend == @w", local_dict={"sid": sid, "w": cls > 1}).set_index("hour").reindex(range(24)).fillna(0)
    now_df, now = try_live()
    cur = now_df[now_df["station_id"] == sid] if now_df is not None else pd.DataFrame()
    total = docks().set_index("station_id")["docks"].get(sid, 0)
    net = h["arrivals"] - h["departures"]
    kpis([("On the stand now", f"{cur['bikes'].iloc[0]} bikes" if len(cur) else "Not available", f"{cur['free'].iloc[0]} free docks, {cur['ebikes'].iloc[0]} e-bikes" if len(cur) else "TfL's live feed has no reading", TEAL),
          ("Hires a year", f"{last['hires'].sum():,}", "starting here, June 2025 to May 2026", INK),
          ("On e-bikes", f"{100 * last['ebike_hires'].sum() / max(1, last['hires'].sum()):.0f}%", f"network average {csv_json('headline_numbers')['ebike_share_y2']:.0f}%", VIOLET),
          ("Busiest hour", clock(int((h["departures"] + h["arrivals"]).idxmax())), f"{h['departures'].sum():.0f} departures on an average {'weekend day' if cls > 1 else 'weekday'}", SAND)])
    l, r = st.columns(2)
    with l:
        st.subheader("When bikes leave and arrive")
        f = go.Figure([go.Bar(x=h.index, y=-h["departures"], name="Leave", marker_color=CORAL, customdata=h["departures"], hovertemplate="%{customdata:.1f}"),
                       go.Bar(x=h.index, y=h["arrivals"], name="Arrive", marker_color=SKY, hovertemplate="%{y:.1f}"),
                       go.Scatter(x=h.index, y=net.cumsum(), name="Running total since midnight", line=dict(color=INK, width=2), hovertemplate="%{y:.1f}")])
        f.update_layout(barmode="relative")
        f.update_xaxes(tickvals=list(range(0, 24, 3)), ticktext=[clock(x) for x in range(0, 24, 3)])
        chart(f, y="Bikes an hour")
    with r:
        st.subheader("How many bikes it needs to hold")
        tab, pos = risk_table()
        i = [pos[sid]]
        lo, hi = zip(*[plan.safe_range([total], risk.needed(tab[0], i, cls, x, 3), risk.needed(tab[1], i, cls, x, 3)) for x in range(24)])
        lo, hi = np.array(lo).ravel(), np.array(hi).ravel()
        f = go.Figure([go.Scatter(x=list(range(24)), y=lo, name="Fewest", line=dict(color=CORAL, shape="hv")),
                       go.Scatter(x=list(range(24)), y=hi, name="Most", line=dict(color=SKY, shape="hv"), fill="tonexty", fillcolor=rgba(TEAL, .13))])
        f.add_hline(y=total, line=dict(color=GREY, dash="dot"), annotation_text=f"{total} docks", annotation_font_color=MUTED)
        if len(cur) and cls == risk.day_class(now, holidays()):
            f.add_trace(go.Scatter(x=[now.hour], y=[cur["bikes"].iloc[0]], mode="markers", name="Now", marker=dict(color=SAND, size=13, line=dict(color=BG, width=2))))
        f.update_xaxes(tickvals=list(range(0, 24, 3)), ticktext=[clock(x) for x in range(0, 24, 3)])
        f.update_yaxes(rangemode="tozero")
        chart(f, y="Bikes")
        squeezed = int((lo == hi).sum())
        st.caption("The range that leaves at most a 20% chance of running empty, and of filling up, over the next three hours." +
                   (f" In {squeezed} hours of the day no starting stock is safe, so the lines meet: this station needs vans during those hours." if squeezed else ""))
    st.subheader("Where riders go from here")
    q = table("routes").query("from_id == @sid and to_id in @meta.index and to_id != @sid").head(15)
    if q.empty:
        st.info("No route from this station has 50 or more hires.")
    else:
        l, r = st.columns([3, 2])
        with l:
            ids = [sid, *q["to_id"]]
            top = q["hires"].max()
            pts = [(meta.lat[x], meta.lon[x], 8 if x == sid else 4 + 5 * n / top, SAND if x == sid else TEAL, f"{meta.station[x]}" + ("" if x == sid else f"\n{n:,} hires in two years"))
                   for x, n in zip(ids, [0, *q["hires"]])]
            st.iframe(canvas.stations(pts, [(0, k + 1, 1 + 4 * n / top, TEAL) for k, n in enumerate(q["hires"])]), height=440)
        with r:
            st.dataframe(pd.DataFrame({"To": q["to_id"].map(meta.station), "Hires": q["hires"], "Classic (min)": q["classic_min"].round(0), "E-bike (min)": q["ebike_min"].round(0)}),
                         hide_index=True, height=440, column_config={"To": st.column_config.TextColumn(width=165), "Hires": st.column_config.ProgressColumn(format="%d", min_value=0, max_value=int(top), width=105),
                                                          "Classic (min)": st.column_config.NumberColumn(format="%d", width=75), "E-bike (min)": st.column_config.NumberColumn(format="%d", width=75)})
    st.subheader("Hires from this station each month")
    chart(go.Figure([go.Bar(x=m["month"], y=m["hires"] - m["ebike_hires"], name="Classic", marker_color=TEAL), go.Bar(x=m["month"], y=m["ebike_hires"], name="E-bike", marker_color=VIOLET)])
          .update_layout(barmode="stack"), 280)


@st.cache_data
def speed():
    """Routes with both medians, their distance, and the minutes an e-bike saves."""
    s = table("stations").set_index("station_id")
    r = table("routes")
    r = r[r["from_id"].isin(s.index) & r["to_id"].isin(s.index) & (r["from_id"] != r["to_id"])].copy()
    a, b = s.loc[r["from_id"]], s.loc[r["to_id"]]
    r["km"] = plan.km(a["lat"].to_numpy(), a["lon"].to_numpy(), b["lat"].to_numpy(), b["lon"].to_numpy())
    r = r.dropna(subset=["classic_min", "ebike_min"])
    band = pd.cut(r["km"], [0, 1, 2, 3, 4, 5, 6, 10], labels=["Under 1", "1 to 2", "2 to 3", "3 to 4", "4 to 5", "5 to 6", "Over 6"])
    g = r.assign(saved=r["classic_min"] - r["ebike_min"]).groupby(band, observed=True)["saved"].median()
    return g, np.polyfit(r["km"], r["classic_min"], 1), np.polyfit(r["km"], r["ebike_min"], 1), len(r)


def page_ride():
    a, b = st.columns(2)
    with a:
        o = station_pick("From", "ride_from", "001072")
    with b:
        d = station_pick("To", "ride_to", "001011")
    if o == d:
        st.info("Choose two different stations.")
        return
    s = table("stations").set_index("station_id")
    dist = float(plan.km(s.lat[o], s.lon[o], s.lat[d], s.lon[d]))
    saved, fc, fe, n = speed()
    q = table("routes").query("from_id == @o and to_id == @d")
    has = len(q) > 0
    def minutes(col, fit):
        v = q[col].iloc[0] if has else np.nan
        return (v, "median of real hires") if not np.isnan(v) else (float(np.polyval(fit, dist)), "estimate from similar distances")
    (cm, cs), (em, es) = minutes("classic_min", fc), minutes("ebike_min", fe)
    kpis([("Classic bike", f"{cm:.0f} min", cs, TEAL), ("E-bike", f"{em:.0f} min", es, VIOLET),
          ("Straight-line distance", f"{dist:.1f} km", f"{q['hires'].iloc[0]:,} hires in two years" if has else "fewer than 50 hires in two years", INK),
          ("Eight in ten take", f"{q['p10'].iloc[0]:.0f} to {q['p90'].iloc[0]:.0f} min" if has else "Not known", "on either bike" if has else "too few hires to say", SAND)])
    now_df, now = try_live()
    l, r = st.columns([3, 2])
    with l:
        st.iframe(canvas.stations([(s.lat[o], s.lon[o], 9, SAND, "Start: " + s.station[o]), (s.lat[d], s.lon[d], 9, TEAL, "End: " + s.station[d])], [(0, 1, 4, TEAL)]), height=430)
    with r:
        st.subheader("If you leave now")
        if now_df is None or not {o, d} <= set(now_df["station_id"]):
            st.info("TfL's live feed has no reading for one of these stations.")
        else:
            z = add_risk(now_df.copy(), risk.day_class(now, holidays()), now.hour, 1).set_index("station_id")
            x, y = z.loc[o], z.loc[d]
            note(f"<b>{x['bikes']} bikes at the start</b>, {x['ebikes']} of them electric. Chance it runs empty within the hour: <b>{pct(x['empty'])}</b>.<br><br>"
                 f"<b>{y['free']} free docks at the end.</b> Chance it fills up within the hour: <b>{pct(y['full'])}</b>.")
            for t, me, col, word in (("start", x, "bikes", "bikes"), ("end", y, "free", "free docks")):
                if me[col] < 3:
                    near = z[(z[col] >= 5)].assign(m=lambda k: 1000 * plan.km(k["lat"], k["lon"], me["lat"], me["lon"])).nsmallest(2, "m")
                    st.write(f"Few {word} at the {t}. Nearby: " + "; ".join(f"{v['name']} ({v['m']:.0f} m, {v[col]} {word})" for _, v in near.iterrows()))
            st.caption(f"TfL reading at {now:%H:%M}.")
    st.subheader("When is an e-bike worth it?")
    f = go.Figure(go.Bar(x=saved.index.astype(str), y=saved, marker_color=VIOLET, text=[f"{v:.1f}" for v in saved], textposition="outside", textfont_color=INK, hovertemplate="%{y:.1f} minutes<extra></extra>"))
    f.update_yaxes(range=[0, saved.max() * 1.2])
    chart(f, 300, "Minutes saved", "Straight-line distance between stations, km", legend=False)
    st.caption(f"Median saving on the same route, across {n:,} routes ridden at least 15 times on each type of bike. Riders choose their bike, so some of the gap may be down to who rides what.")


def page_demand():
    m, hol = models()["forecast"], holidays()
    model = (np.array(m["coef"]), m["level"])
    st.subheader("The next seven days")
    w = weather_ahead()
    if w is None or w.empty:
        st.info("The weather forecast can't be reached at the moment. Try the what-if below.")
    else:
        y = forecast.predict(model, w, hol)
        f = go.Figure(go.Bar(x=[f"{d:%a %d %b}" for d in y.index], y=y, marker_color=[SAND if d.day_of_week > 4 or d in hol else TEAL for d in y.index],
                             error_y=dict(type="data", symmetric=False, array=y * (m["hi80"] - 1), arrayminus=y * (1 - m["lo80"]), color="#DDE8E7", thickness=1.4, width=5),
                             customdata=np.c_[w["temp"], w["rain"], w["wind"]], hovertemplate="%{y:,.0f} hires<br>%{customdata[0]:.0f}°C, %{customdata[1]:.1f} mm rain, wind %{customdata[2]:.0f} km/h<extra></extra>"))
        chart(f, 330, "Hires", legend=False)
        st.caption(f"Teal: weekdays. Sand: weekends and bank holidays. Whiskers: eight in ten test days fell inside this range for next-day forecasts; later days are less certain. "
                   f"The demand level comes from TfL counts to {pd.Timestamp(m['data_to']):%d %B %Y}.")
    l, r = st.columns(2)
    with l:
        st.subheader("What would the weather do?")
        day = st.date_input("Day", london_now().date(), format="DD/MM/YYYY")
        w0 = csv(APP / "weather_observed.csv", "day")
        usual = int(w0.loc[w0["day"].dt.month == day.month, "temp"].mean().round())
        t, rain, wind = st.slider("Temperature, 07:00 to 21:00 (°C)", -2, 32, usual), st.slider("Rain (mm)", 0, 30, 0), st.slider("Wind (km/h)", 0, 45, 12)
        x = pd.DataFrame({"temp": [t, t], "rain": [rain, 0], "wind": [wind, wind]}, index=pd.DatetimeIndex([pd.Timestamp(day)] * 2))
        wet, dry = forecast.predict(model, x, hol).to_numpy()
        kpis([("Expected hires", f"{wet:,.0f}", f"range {wet * m['lo80']:,.0f} to {wet * m['hi80']:,.0f}", TEAL), ("Effect of the rain", f"{100 * (wet / dry - 1):.0f}%" if rain else "None", "against the same day dry", SKY)])
    with r:
        st.subheader("How good is the forecast?")
        e = m["mape"]
        f = go.Figure(go.Bar(y=["Average of the last four weeks", "Same day last year", "This model"], x=[e["last_four_weeks"], e["year_ago"], e["model"]], orientation="h",
                             marker_color=[GREY, GREY, TEAL], text=[f"{v:.1f}%" for v in (e["last_four_weeks"], e["year_ago"], e["model"])], textposition="outside", textfont_color=INK, hoverinfo="skip"))
        f.update_xaxes(range=[0, e["last_four_weeks"] * 1.2], showticklabels=False)
        chart(f, 210, legend=False)
        st.caption(f"Average error over {m['test_days']} days the model had not seen, June 2025 to November 2026. Each forecast used the weather forecast issued the day before, and TfL counts at least a month old because TfL publishes with a delay.")
    b = csv(APP / "backtest.csv", "day").set_index("day").asfreq("D").reset_index()      # leaves gaps on outage days
    st.subheader("Forecast against what happened")
    chart(go.Figure([go.Scatter(x=b["day"], y=b["actual"], name="Actual", line=dict(color="#7D9599", width=1.4)), go.Scatter(x=b["day"], y=b["model"], name="Forecast", line=dict(color=TEAL, width=1.6))]), 330, "Hires a day")
    st.subheader("The rhythm of the week")
    p = table("pulse")
    kind = st.segmented_control("Bikes", ["All", "Classic", "E-bike"], default="All", required=True, label_visibility="collapsed")
    p = p if kind == "All" else p[p["bike_model"] == kind]
    dd = p.drop_duplicates(["month", "dow", "hour"]).groupby(["dow", "hour"])["days"].sum()
    g = (p.groupby(["dow", "hour"])["hires"].sum() / dd).unstack()
    f = go.Figure(go.Heatmap(z=g.to_numpy(), x=[clock(x) for x in g.columns], y=DAYS, colorscale=[[0, "#0F1B1F"], [.35, "#12594F"], [.7, TEAL], [1, "#E9FFF8"]], xgap=2, ygap=2,
                             hovertemplate="%{y} %{x}: %{z:,.0f} hires<extra></extra>", colorbar=dict(title="Hires", thickness=10)))
    f.update_yaxes(autorange="reversed")
    chart(f, 320, legend=False, hover="closest")
    t = csv(TABLES / "monthly.csv", "month").dropna(subset=["clean_hires"])
    st.subheader("E-bikes are growing inside a flat total")
    chart(go.Figure([go.Bar(x=t["month"], y=t["clean_hires"] - t["ebike_hires"], name="Classic", marker_color=TEAL), go.Bar(x=t["month"], y=t["ebike_hires"], name="E-bike", marker_color=VIOLET)]).update_layout(barmode="stack"), 320, "Hires a month")


def page_method():
    m, h = models(), csv_json("headline_numbers")
    kpis([("Hires loaded", f"{h['journeys_raw'] / 1e6:.1f}m", f"{h['removed_pct']}% removed, every rule logged", INK),
          ("Largest gap from TfL's count", f"{h['max_month_diff_pct']}%", f"in any of {h['months']} months", TEAL),
          ("Risk model error", f"{m['risk']['model']:.3f}", f"Brier score, against {m['risk']['network_average']:.3f} for a network average", CORAL),
          ("Forecast error", f"{m['forecast']['mape']['model']:.1f}%", f"against {m['forecast']['mape']['year_ago']:.1f}% for the same day last year", SAND)])
    l, r = st.columns(2)
    with l:
        st.subheader("When it says 70%, is it 70%?")
        c = csv(APP / "risk_calibration.csv")
        f = go.Figure([go.Scatter(x=[0, 1], y=[0, 1], mode="lines", line=dict(color=GREY, dash="dot"), hoverinfo="skip"),
                       go.Scatter(x=c["predicted"], y=c["observed"], mode="lines+markers", line=dict(color=TEAL), marker=dict(size=9), hovertemplate="Said %{x:.0%}, happened %{y:.0%}<extra></extra>")])
        f.update_xaxes(tickformat=".0%")
        f.update_yaxes(tickformat=".0%")
        chart(f, 360, "Happened, year two", "Predicted from year one", legend=False, hover="closest")
    with r:
        st.subheader("The three models")
        st.markdown(f"""
**Running empty or full.** For each station, start hour and kind of day, I add up arrivals minus departures on every past day and count how often the total falls by at least the number of bikes on the stand. I learned these rates from the first year and scored them on the second. Splitting by season barely helped ({m['risk']['model']:.4f} against {m['risk']['without_season']:.4f} without it).

**Van plan.** A mixed-integer programme picks up to the number of trips you allow. Each carries one van load between two stations within 3 km. It maximises the shortage and overcrowding removed. The solver stops within 2% of the best possible answer or after four seconds.

**Daily demand.** A regression on log hires: day of week, bank holidays, season, temperature, rain and wind. Design settled on June 2024 to May 2025, then tested once on the 18 months after. Days under 1,000 hires ({len(m['forecast']['outages'])} since 2023) are treated as outages and left out.
""")
    st.subheader("What this can't tell you")
    st.markdown("""
- **Hidden demand.** Nobody can hire from an empty station, so the history understates how many people wanted a bike. True risk of running empty is probably higher.
- **Stock history.** TfL publishes hires, not past stock levels, so the risk is tested against rider movements, not against stations recorded as empty.
- **Routes.** Only the start, end and times are published. Distances are straight lines.
- **Broken bikes.** Live figures count bikes TfL lists as available.
""")
    st.subheader("The SQL behind it")
    files = sorted((ROOT / "sql").glob("*.sql")) + sorted((ROOT / "sql/app").glob("*.sql"))
    f = st.selectbox("Query", files, index=len(files) - 1, format_func=lambda p: p.relative_to(ROOT / "sql").as_posix())
    st.code(f.read_text(encoding="utf-8"), language="sql")


hero()
page = st.segmented_control("Page", PAGES, default=PAGES[0], required=True, label_visibility="collapsed", key="page", bind="query-params")
{"Replay a day": page_replay, "Live network": page_live, "Stations": page_stations, "Plan a ride": page_ride, "Demand": page_demand, "How it works": page_method}[page]()
st.markdown("""<div class="foot">Powered by TfL Open Data. Daily counts: TfL via the London Datastore (Open Government Licence). Weather: Open-Meteo (CC BY 4.0).
Map © OpenStreetMap contributors (ODbL). Not affiliated with TfL or Santander.<br>
Built by Obaid Ullah Masood Raja · <a href="https://github.com/obaid-raja/london-cycle-hire">Code and method</a> · <a href="https://www.linkedin.com/in/raja-obaid">LinkedIn</a></div>""", unsafe_allow_html=True)
