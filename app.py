"""City Alps coach dashboard (demo). Run with: streamlit run app.py"""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from coach import config as C
from coach import metrics as M
from coach import synth

st.set_page_config(page_title="City Alps · Coach dashboard", page_icon="🏋️", layout="wide")

BLUE, ORANGE, RED, GREY = "#257de0", "#f47230", "#d03b3c", "#8a8a8a"
TEXT2 = "#5f6368"
STATUS_ORDER = ["Progressing", "New (< 3 months)", "Steady", "Plateaued", "Stopped logging", "Not logging yet"]
TIER_ORDER = ["No band", "Light help", "Medium help", "Heavy help"]
TIER_COLORS = ["#0b4a8f", "#3a86e0", "#8dbbef", "#c4dbf6"]  # one hue, darker = less help

st.markdown(
    """
    <style>
      .block-container {padding-top: 2.2rem; max-width: 1250px;}
      [data-testid="stMetricValue"] {font-size: 2rem;}
      .demo-badge {display:inline-block; background:#fff4e5; color:#8a4b00; border:1px solid #f5c98b;
                   border-radius: 999px; padding: 2px 10px; font-size: 0.8rem; margin-left: 8px;
                   vertical-align: middle;}
      .muted {color: #5f6368; font-size: 0.9rem;}
      .pill {display:inline-block; border-radius:999px; padding:2px 10px; font-size:0.85rem;
             background:#eef3fb; color:#1d4f91; margin-right:6px;}
      .pill.warn {background:#fdecec; color:#9b1c1c;}
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------- data ----------
@st.cache_data(show_spinner="Building demo data…")
def load(today: date):
    members, exercises, log = synth.build(today)
    df = M.prepare(members, exercises, log)
    return members, exercises, df


TODAY = date.today()
members, exercises, df = load(TODAY)
active_df = df[df["MemberActive"]]
status = M.member_status(df, members, TODAY)


def base_layout(fig: go.Figure, height: int = 320, **kw) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=10, r=10, t=30, b=10), plot_bgcolor="white", paper_bgcolor="white",
        font=dict(family="Inter, system-ui, sans-serif", size=13, color="#202124"),
        hoverlabel=dict(bgcolor="white", font_size=13), **{"showlegend": False, **kw},
    )
    fig.update_xaxes(showgrid=False, linecolor="#dadce0", tickfont=dict(color=TEXT2))
    fig.update_yaxes(gridcolor="#eeeeee", zeroline=False, tickfont=dict(color=TEXT2))
    return fig


def fmt_date(s: pd.Series) -> pd.Series:
    return s.dt.strftime("%d %b %Y")


# ---------- header ----------
st.markdown(
    "## City Alps · Coach dashboard <span class='demo-badge'>Demo · invented members and results</span>",
    unsafe_allow_html=True,
)
st.markdown(
    f"<span class='muted'>Built on the PB tracker's Log. Data as of {TODAY:%A %d %B %Y}.</span>",
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown("### About this demo")
    st.write(
        "A look at what coaches could see on top of the PB tracker members already use. "
        "All names, results and notes are **invented**: nothing here comes from real members."
    )
    st.markdown("### How things are worked out")
    st.markdown(
        f"""
- **PB** (weights): best estimated 1-rep max so far, so 80 kg x 5 and 85 kg x 3 can be compared.
- **PB** (bands): less band help than ever, or the same lowest help for more reps.
- **Stopped logging**: no entry for {C.STOPPED_DAYS}+ days, after at least {C.MIN_ENTRIES_BEFORE_STOP} entries.
- **Plateaued**: logged {C.PLATEAU_MIN_LOGS}+ times in the last {C.PLATEAU_WEEKS} weeks without a PB.
- **Notes to check**: notes mentioning pain, soreness, an injury or a body part.
- **Band order** is an assumption for the demo: {", ".join(f"{b} {k} kg" for b, k in C.BAND_ASSIST_KG.items())} of help.
"""
    )

tab_over, tab_attn, tab_member, tab_bands = st.tabs(
    ["Overview", "Needs attention", "Member", "Pull-up & dip bands"]
)

# ---------- Overview ----------
with tab_over:
    t = pd.Timestamp(TODAY)
    n_active = int((members["Active"].astype(str).str.upper() == "TRUE").sum())
    last30 = active_df[active_df["Timestamp"] >= t - pd.Timedelta(days=30)]
    prev30 = active_df[(active_df["Timestamp"] < t - pd.Timedelta(days=30))
                       & (active_df["Timestamp"] >= t - pd.Timedelta(days=60))]
    pbs30 = M.recent_pbs(df, TODAY, 30)
    pbs_prev = M.recent_pbs(df, TODAY - timedelta(days=30), 30)
    notes14 = M.flagged_notes(df, TODAY, 14)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Active members", n_active)
    c2.metric("Logged in the last 30 days", f"{last30['MemberID'].nunique()}",
              f"{last30['MemberID'].nunique() - prev30['MemberID'].nunique():+d} vs previous 30",
              help="Active members with at least one entry")
    c3.metric("PBs in the last 30 days", len(pbs30), f"{len(pbs30) - len(pbs_prev):+d} vs previous 30")
    c4.metric("Notes to check (14 days)", len(notes14), help="See Needs attention")

    left, right = st.columns([3, 2], gap="large")
    with left:
        st.markdown("#### Entries per week")
        st.caption("All results logged by active members, last 6 months.")
        wk = (active_df[active_df["Timestamp"] >= t - pd.Timedelta(weeks=26)]
              .set_index("Timestamp").resample("W-MON", label="left", closed="left")
              .agg(entries=("MemberID", "size"), members=("MemberID", "nunique")).reset_index())
        wk = wk[wk["Timestamp"] + pd.Timedelta(days=7) <= t]  # complete weeks only
        fig = go.Figure(go.Bar(
            x=wk["Timestamp"], y=wk["entries"], marker_color=BLUE, marker_line_width=0,
            customdata=wk["members"],
            hovertemplate="Week of %{x|%d %b}<br>%{y} entries by %{customdata} members<extra></extra>"))
        base_layout(fig, 300, bargap=0.25)
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    with right:
        st.markdown("#### Members right now")
        st.caption("One status per active member. Definitions in the sidebar.")
        sc = status["Status"].value_counts().reindex(STATUS_ORDER).dropna()
        colors = [RED if s in ("Stopped logging", "Plateaued") else BLUE for s in sc.index]
        fig = go.Figure(go.Bar(
            y=sc.index, x=sc.values, orientation="h", marker_color=colors, text=sc.values.astype(int),
            textposition="outside", hovertemplate="%{y}: %{x}<extra></extra>"))
        base_layout(fig, 300)
        fig.update_yaxes(autorange="reversed", gridcolor="white")
        fig.update_xaxes(visible=False, range=[0, sc.max() * 1.18])
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    st.markdown("#### Recent PBs")
    st.caption("Last 30 days, newest first.")
    show = pbs30.assign(Date=fmt_date(pbs30["Timestamp"]))[
        ["Date", "Name", "Exercise", "Result", "PrevBest", "Gain", "Notes"]]
    st.dataframe(show.rename(columns={"Name": "Member", "Result": "New PB", "PrevBest": "Previous best",
                                      "Gain": "Improvement"}),
                 hide_index=True, use_container_width=True, height=360)

# ---------- Needs attention ----------
with tab_attn:
    st.markdown("#### Notes to check")
    a1, a2 = st.columns([1, 3])
    with a1:
        days = st.segmented_control("Period", [14, 30, 90], default=30, format_func=lambda d: f"{d} days",
                                    key="notes_days") or 30
    fn = M.flagged_notes(df, TODAY, days)
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.caption("Notes that mention pain, soreness, an injury or a body part. Worth a word at the next session.")
        tbl = fn.assign(Date=fmt_date(fn["Timestamp"]))[["Date", "Name", "Exercise", "Result", "Notes"]]
        st.dataframe(tbl.rename(columns={"Name": "Member", "Notes": "Note"}), hide_index=True,
                     use_container_width=True, height=330)
    with right:
        by_ex = fn["Exercise"].value_counts().sort_values()
        fig = go.Figure(go.Bar(y=by_ex.index, x=by_ex.values, orientation="h", marker_color=RED,
                               text=by_ex.values, textposition="outside",
                               hovertemplate="%{y}: %{x} notes<extra></extra>"))
        base_layout(fig, 330, title=dict(text="Which exercises they come from", font=dict(size=14)))
        fig.update_xaxes(visible=False, range=[0, max(by_ex.max(), 1) * 1.2])
        fig.update_yaxes(gridcolor="white")
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    st.divider()
    s_col, p_col = st.columns(2, gap="large")
    with s_col:
        st.markdown("#### Stopped logging")
        sl = M.stopped_logging(df, members, TODAY)
        st.caption(f"Active members with no entry for {C.STOPPED_DAYS}+ days. A message might bring them back.")
        st.dataframe(
            sl.assign(**{"Last logged": fmt_date(sl["LastLogged"])})[
                ["Name", "Last logged", "DaysSince", "PerWeekBefore", "LastExercise"]].rename(
                columns={"Name": "Member", "DaysSince": "Days ago", "PerWeekBefore": "Entries/week before",
                         "LastExercise": "Last exercise"}),
            hide_index=True, use_container_width=True, height=360)
    with p_col:
        st.markdown("#### Plateaued")
        pl = M.plateaus(df, TODAY)
        st.caption(f"Logged {C.PLATEAU_MIN_LOGS}+ times in {C.PLATEAU_WEEKS} weeks without a PB. "
                   "Maybe time for a new programme.")
        ex_pick = st.selectbox("Exercise", ["All exercises"] + sorted(pl["Exercise"].unique()),
                               label_visibility="collapsed")
        if ex_pick != "All exercises":
            pl = pl[pl["Exercise"] == ex_pick]
        st.dataframe(
            pl[["Name", "Exercise", "WeeksSincePB", "Best", "Latest"]].rename(
                columns={"Name": "Member", "WeeksSincePB": "Weeks since PB"}),
            hide_index=True, use_container_width=True, height=318)

# ---------- Member ----------
with tab_member:
    names = status.sort_values("Name")
    label = {r.MemberID: r.Name for r in names.itertuples()}
    # Open on someone with a recent note to check, so the demo shows the interesting bits.
    first_seen = df.groupby("MemberID")["Timestamp"].min()
    long_timers = set(first_seen[first_seen < pd.Timestamp(TODAY) - pd.Timedelta(days=270)].index)
    recent_flag = M.flagged_notes(df, TODAY, 30)
    recent_flag = recent_flag[recent_flag["MemberID"].isin(long_timers)]
    default_id = recent_flag["MemberID"].iat[0] if len(recent_flag) else names["MemberID"].iat[0]
    ids = list(names["MemberID"])
    mid = st.selectbox("Member", ids, index=ids.index(default_id), format_func=lambda x: label[x])
    md = df[df["MemberID"] == mid]
    mstat = status.set_index("MemberID").loc[mid, "Status"]
    flagged_recent = M.flagged_notes(md, TODAY, 60)
    pills = f"<span class='pill{' warn' if mstat in ('Stopped logging', 'Plateaued') else ''}'>{mstat}</span>"
    if len(flagged_recent):
        n = len(flagged_recent)
        pills += f"<span class='pill warn'>⚠ {n} note{'s' if n > 1 else ''} to check (60 days)</span>"
    st.markdown(pills, unsafe_allow_html=True)

    if md.empty:
        st.info("No entries yet.")
    else:
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Entries", len(md))
        k2.metric("Member since", md["Timestamp"].min().strftime("%b %Y"))
        ago = (pd.Timestamp(TODAY).normalize() - md["Timestamp"].max().normalize()).days
        k3.metric("Last logged", "Today" if ago == 0 else "Yesterday" if ago == 1 else f"{ago} days ago",
                  help=md["Timestamp"].max().strftime("%d %b %Y"))
        k4.metric("PBs in the last 90 days",
                  int(md[md["IsPB"] & (md["Timestamp"] >= pd.Timestamp(TODAY) - pd.Timedelta(days=90))].shape[0]))

        exs = [e for e in exercises["Exercise"] if e in set(md["Exercise"])]
        cols = st.columns(2, gap="large")
        for i, ex in enumerate(exs):
            g = md[md["Exercise"] == ex]
            typ = g["Type"].iat[0]
            with cols[i % 2]:
                st.markdown(f"##### {ex}")
                hover_note = g["Notes"].where(g["Notes"] == "", "<br><i>" + g["Notes"] + "</i>")
                if typ == "WeightReps":
                    best = g["e1RM"].cummax()
                    fig = go.Figure()
                    fig.add_trace(go.Scatter(
                        x=g["Timestamp"], y=g["e1RM"], mode="markers",
                        marker=dict(size=7, color="#9fc3ef"),
                        customdata=list(zip(g["Result"], hover_note)),
                        hovertemplate="%{x|%d %b %Y}<br>%{customdata[0]} (est. max %{y:.0f} kg)"
                                      "%{customdata[1]}<extra></extra>"))
                    fig.add_trace(go.Scatter(
                        x=g["Timestamp"], y=best, mode="lines", line_shape="hv",
                        line=dict(color=BLUE, width=2), hoverinfo="skip"))
                    pb = g[g["IsPB"]]
                    fig.add_trace(go.Scatter(
                        x=pb["Timestamp"], y=pb["e1RM"], mode="markers",
                        marker=dict(size=10, color=ORANGE, line=dict(color="white", width=2)),
                        customdata=list(zip(pb["Result"], pb["Gain"])),
                        hovertemplate="%{x|%d %b %Y}<br><b>PB</b> %{customdata[0]}<br>%{customdata[1]}"
                                      "<extra></extra>"))
                    fl = g[g["Flagged"]]
                    fig.add_trace(go.Scatter(
                        x=fl["Timestamp"], y=fl["e1RM"], mode="markers",
                        marker=dict(size=12, color=RED, symbol="triangle-up", line=dict(color="white", width=1)),
                        customdata=list(zip(fl["Result"], fl["Notes"])),
                        hovertemplate="%{x|%d %b %Y}<br>%{customdata[0]}<br>⚠ %{customdata[1]}<extra></extra>"))
                    base_layout(fig, 260)
                    fig.update_yaxes(title_text="Est. 1-rep max (kg)", title_font=dict(size=12, color=TEXT2))
                    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False},
                                    key=f"m-{mid}-{ex}")
                    st.caption(f"Latest **{g['Result'].iat[-1]}** · best est. 1-rep max "
                               f"**{g['e1RM'].max():.0f} kg** · {int(g['IsPB'].sum())} PBs. "
                               "Dots = each entry, line = best so far, orange = PB, red triangle = note to check.")
                elif typ == "RepsBands":
                    fig = go.Figure(go.Scatter(
                        x=g["Timestamp"], y=g["Assist"], mode="markers", marker=dict(size=7, color="#9fc3ef"),
                        customdata=list(zip(g["Result"], hover_note)),
                        hovertemplate="%{x|%d %b %Y}<br>%{customdata[0]}%{customdata[1]}<extra></extra>"))
                    fig.add_trace(go.Scatter(
                        x=g["Timestamp"], y=g["Assist"].cummin(), mode="lines", line_shape="hv",
                        line=dict(color=BLUE, width=2), hoverinfo="skip"))
                    fl = g[g["Flagged"]]
                    fig.add_trace(go.Scatter(
                        x=fl["Timestamp"], y=fl["Assist"], mode="markers",
                        marker=dict(size=12, color=RED, symbol="triangle-up", line=dict(color="white", width=1)),
                        customdata=list(zip(fl["Result"], fl["Notes"])),
                        hovertemplate="%{x|%d %b %Y}<br>%{customdata[0]}<br>⚠ %{customdata[1]}<extra></extra>"))
                    ticks = g.drop_duplicates("Assist").sort_values("Assist")
                    base_layout(fig, 260)
                    fig.update_yaxes(tickvals=ticks["Assist"], ticktext=ticks["Detail"],
                                     title_text="Band help ↓ better", title_font=dict(size=12, color=TEXT2))
                    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False},
                                    key=f"m-{mid}-{ex}")
                    st.caption(f"Latest **{g['Result'].iat[-1]}** · {int(g['IsPB'].sum())} PBs · "
                               "Dots = each entry, line = least help so far, red triangle = note to check.")
                else:
                    st.dataframe(
                        g.sort_values("Timestamp", ascending=False).assign(Date=fmt_date(g["Timestamp"]))[
                            ["Date", "Reps", "Detail", "Notes"]].head(8),
                        hide_index=True, use_container_width=True)

        st.markdown("#### Notes")
        nt = md[md["Notes"] != ""].sort_values("Timestamp", ascending=False)
        nt = nt.assign(Date=fmt_date(nt["Timestamp"]), Check=nt["Flagged"].map({True: "⚠", False: ""}))
        st.dataframe(nt[["Check", "Date", "Exercise", "Result", "Notes"]].rename(columns={"Check": ""}),
                     hide_index=True, use_container_width=True, height=min(400, 38 + 35 * max(len(nt), 1)))

# ---------- Bands ----------
with tab_bands:
    band_ex = list(exercises.loc[exercises["Type"] == "RepsBands", "Exercise"])
    bx = st.segmented_control("Exercise", band_ex, default=band_ex[0], key="band_ex") or band_ex[0]
    bd = active_df[active_df["Exercise"] == bx].copy()

    def tier(a: float) -> str:
        return "No band" if a == 0 else "Light help" if a <= 10 else "Medium help" if a <= 30 else "Heavy help"

    bd["Tier"] = bd["Assist"].map(tier)
    st.caption("Assumed band help for the demo: " + ", ".join(f"{b} {k} kg" for b, k in C.BAND_ASSIST_KG.items())
               + ". Light = Red only, Medium = up to 30 kg, Heavy = more. The gym would confirm the real order.")

    left, right = st.columns([3, 2], gap="large")
    with left:
        st.markdown("#### How much help members use, by month")
        mon = (bd.assign(Month=bd["Timestamp"].dt.to_period("M").dt.to_timestamp())
               .groupby(["Month", "Tier"]).size().unstack(fill_value=0).reindex(columns=TIER_ORDER, fill_value=0))
        share = mon.div(mon.sum(axis=1), axis=0) * 100
        fig = go.Figure()
        for tname, col in zip(TIER_ORDER, TIER_COLORS):
            fig.add_trace(go.Bar(x=share.index, y=share[tname], name=tname, marker_color=col,
                                 marker_line=dict(color="white", width=1),
                                 hovertemplate=f"{tname}<br>%{{x|%b %Y}}: %{{y:.0f}}% of entries<extra></extra>"))
        base_layout(fig, 340, barmode="stack", bargap=0.2, showlegend=True,
                    legend=dict(orientation="h", y=1.1, x=0, traceorder="normal"))
        fig.update_yaxes(ticksuffix="%", range=[0, 100])
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    with right:
        st.markdown("#### Change in the last 3 months")
        t = pd.Timestamp(TODAY)
        before = bd[bd["Timestamp"] < t - pd.Timedelta(days=90)].groupby("MemberID").last()
        now = bd[bd["Timestamp"] >= t - pd.Timedelta(days=90)].groupby("MemberID").last()
        both = before[["Name", "Assist", "Detail"]].join(now[["Assist", "Detail", "Reps"]], rsuffix="_now",
                                                         how="inner")
        both["Change"] = pd.cut(both["Assist_now"] - both["Assist"], [-999, -0.1, 0.1, 999],
                                labels=["Less help", "Same", "More help"])
        cnt = both["Change"].value_counts().reindex(["Less help", "Same", "More help"])
        m1, m2, m3 = st.columns(3)
        m1.metric("Less help", int(cnt["Less help"]))
        m2.metric("Same", int(cnt["Same"]))
        m3.metric("More help", int(cnt["More help"]))
        st.dataframe(
            both.sort_values(["Change", "Assist_now"])[["Name", "Detail", "Detail_now", "Change"]].rename(
                columns={"Name": "Member", "Detail": "3 months ago", "Detail_now": "Now"}),
            hide_index=True, use_container_width=True, height=250)

    st.markdown("#### Who's unassisted now")
    latest = bd.groupby("MemberID").last()
    free = latest[latest["Assist"] == 0].sort_values("Reps", ascending=False)
    if free.empty:
        st.write("Nobody yet.")
    else:
        st.write(", ".join(f"{r.Name} ({int(r.Reps)} reps)" for r in free.itertuples()))

st.markdown("<br><span class='muted'>Demo only. Synthetic data, regenerated daily from a fixed seed.</span>",
            unsafe_allow_html=True)
