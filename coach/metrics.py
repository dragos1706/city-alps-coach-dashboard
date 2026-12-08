"""Coach metrics on top of the Log. Pure pandas, no Streamlit, so it is easy to test."""
from __future__ import annotations

import re
from datetime import date, timedelta

import numpy as np
import pandas as pd

from .config import (BAND_ASSIST_KG, FLAG_IGNORE, FLAG_WORDS, MIN_ENTRIES_BEFORE_STOP, NO_BAND,
                     PLATEAU_MIN_LOGS, PLATEAU_WEEKS, STOPPED_DAYS)

_FLAG_RE = re.compile(r"\b(" + "|".join(FLAG_WORDS) + r")\w*", re.IGNORECASE)


def band_assist(detail: str) -> float:
    """Total assistance of a band text such as 'Red + Green' (assumed kg)."""
    if not isinstance(detail, str) or not detail or detail == NO_BAND:
        return 0.0
    return float(sum(BAND_ASSIST_KG.get(b.strip(), 0) for b in detail.split("+")))


def epley(kg: float, reps: float) -> float:
    """Estimated 1-rep max. Lets 80 kg x 5 and 85 kg x 3 be compared."""
    return kg * (1 + reps / 30) if reps > 1 else kg


def flag_words(note: str) -> list[str]:
    if not isinstance(note, str) or not note:
        return []
    if any(x in note.lower() for x in FLAG_IGNORE):
        return []
    return sorted({m.group(1).lower() for m in _FLAG_RE.finditer(note)})


def prepare(members: pd.DataFrame, exercises: pd.DataFrame, log: pd.DataFrame) -> pd.DataFrame:
    """Log joined to exercise type, with a readable result, a score and PB flags.

    PB rules (first entry for an exercise is a baseline, never a PB):
      WeightReps  higher estimated 1-rep max than any earlier entry.
      RepsBands   less assistance than ever, or the same lowest assistance for more reps.
      RepsText    no PBs (free text cannot be ranked, same as in the tracker).
    """
    df = log.copy()
    df["Timestamp"] = pd.to_datetime(df["Timestamp"])
    df["Notes"] = df["Notes"].fillna("").astype(str)
    df["Detail"] = df["Detail"].fillna("").astype(str)
    types = exercises.set_index("Exercise")["Type"]
    df["Type"] = df["Exercise"].map(types).fillna("WeightReps")
    active = members.set_index("MemberID")["Active"].astype(str).str.upper() == "TRUE"
    df["MemberActive"] = df["MemberID"].map(active).fillna(False)
    df = df.sort_values("Timestamp", ignore_index=True)

    w = df["Type"] == "WeightReps"
    b = df["Type"] == "RepsBands"
    df["e1RM"] = np.where(w, df["Weight_kg"] * (1 + df["Reps"] / 30), np.nan)
    df["Assist"] = np.where(b, df["Detail"].map(band_assist), np.nan)

    def fmt_kg(x: float) -> str:
        return f"{x:g}"

    df["Result"] = np.select(
        [w, b],
        [df["Weight_kg"].map(fmt_kg) + " kg x " + df["Reps"].astype(int).astype(str),
         df["Reps"].astype(int).astype(str) + " reps, " + df["Detail"]],
        default=df["Reps"].astype(int).astype(str) + " reps, " + df["Detail"],
    )

    df["IsPB"] = False
    df["PrevBest"] = ""
    df["Gain"] = ""
    for (_, ex_type), g in df.groupby(["MemberID", "Type"]):
        if ex_type == "RepsText":
            continue
        for _, gg in g.groupby("Exercise"):
            _mark_pbs(df, gg, ex_type)

    df["Flags"] = df["Notes"].map(flag_words)
    df["Flagged"] = df["Flags"].map(bool)
    return df


def _mark_pbs(df: pd.DataFrame, g: pd.DataFrame, ex_type: str) -> None:
    best_score, best_label = None, ""
    best_assist, best_reps = None, None
    for idx, row in g.iterrows():
        if ex_type == "WeightReps":
            score = row["e1RM"]
            if best_score is not None and score > best_score * 1.001:
                df.at[idx, "IsPB"] = True
                df.at[idx, "PrevBest"] = best_label
                df.at[idx, "Gain"] = f"+{score - best_score:.1f} kg est. max"
            if best_score is None or score > best_score:
                best_score, best_label = score, row["Result"]
        else:
            a, r = row["Assist"], row["Reps"]
            better = best_assist is not None and (a < best_assist or (a == best_assist and r > best_reps))
            if better:
                df.at[idx, "IsPB"] = True
                df.at[idx, "PrevBest"] = best_label
                df.at[idx, "Gain"] = "less band help" if a < best_assist else f"+{int(r - best_reps)} reps"
            if best_assist is None or better:
                best_assist, best_reps, best_label = a, r, row["Result"]


def recent_pbs(df: pd.DataFrame, today: date, days: int = 30) -> pd.DataFrame:
    since = pd.Timestamp(today - timedelta(days=days))
    until = pd.Timestamp(today + timedelta(days=1))
    out = df[df["IsPB"] & df["MemberActive"] & (df["Timestamp"] >= since) & (df["Timestamp"] < until)]
    return out.sort_values("Timestamp", ascending=False)


def stopped_logging(df: pd.DataFrame, members: pd.DataFrame, today: date) -> pd.DataFrame:
    """Active members who used to log and have gone quiet."""
    act = df[df["MemberActive"]]
    g = act.groupby(["MemberID", "Name"]).agg(
        LastLogged=("Timestamp", "max"), Entries=("Timestamp", "size"),
        FirstLogged=("Timestamp", "min"))
    g = g.reset_index()
    g["DaysSince"] = (pd.Timestamp(today) - g["LastLogged"]).dt.days
    weeks = ((g["LastLogged"] - g["FirstLogged"]).dt.days / 7).clip(lower=1)
    g["PerWeekBefore"] = (g["Entries"] / weeks).round(1)
    last_ex = act.sort_values("Timestamp").groupby("MemberID")["Exercise"].last()
    g["LastExercise"] = g["MemberID"].map(last_ex)
    out = g[(g["DaysSince"] >= STOPPED_DAYS) & (g["Entries"] >= MIN_ENTRIES_BEFORE_STOP)]
    return out.sort_values("DaysSince")


def plateaus(df: pd.DataFrame, today: date) -> pd.DataFrame:
    """Member and exercise pairs that keep being logged without a PB."""
    since = pd.Timestamp(today - timedelta(weeks=PLATEAU_WEEKS))
    d = df[df["MemberActive"] & df["Type"].isin(["WeightReps", "RepsBands"])]
    rows = []
    for (mid, name, ex), g in d.groupby(["MemberID", "Name", "Exercise"]):
        recent = g[g["Timestamp"] >= since]
        older = g[g["Timestamp"] < since]
        if len(recent) < PLATEAU_MIN_LOGS or len(older) < 3 or recent["IsPB"].any():
            continue
        pbs = g[g["IsPB"]]
        last_pb = pbs["Timestamp"].max() if len(pbs) else g["Timestamp"].min()
        best = g.loc[g["e1RM"].idxmax(), "Result"] if g["Type"].iat[0] == "WeightReps" else \
            g.sort_values(["Assist", "Reps"], ascending=[True, False])["Result"].iat[0]
        rows.append({
            "MemberID": mid, "Name": name, "Exercise": ex,
            "LogsInWindow": len(recent),
            "WeeksSincePB": int((pd.Timestamp(today) - last_pb).days // 7),
            "Best": best, "Latest": g["Result"].iat[-1],
        })
    out = pd.DataFrame(rows, columns=["MemberID", "Name", "Exercise", "LogsInWindow",
                                      "WeeksSincePB", "Best", "Latest"])
    return out.sort_values("WeeksSincePB", ascending=False)


def flagged_notes(df: pd.DataFrame, today: date, days: int) -> pd.DataFrame:
    since = pd.Timestamp(today - timedelta(days=days))
    out = df[df["Flagged"] & df["MemberActive"] & (df["Timestamp"] >= since)]
    return out.sort_values("Timestamp", ascending=False)


def member_status(df: pd.DataFrame, members: pd.DataFrame, today: date) -> pd.DataFrame:
    """One status per active member, for the overview."""
    stopped = set(stopped_logging(df, members, today)["MemberID"])
    plateaued = set(plateaus(df, today)["MemberID"])
    t = pd.Timestamp(today)
    act = df[df["MemberActive"]]
    first = act.groupby("MemberID")["Timestamp"].min()
    pb90 = set(act[act["IsPB"] & (act["Timestamp"] >= t - pd.Timedelta(weeks=PLATEAU_WEEKS))]["MemberID"])
    out = []
    for _, m in members[members["Active"].astype(str).str.upper() == "TRUE"].iterrows():
        mid = m["MemberID"]
        if mid not in first.index:
            s = "Not logging yet"
        elif mid in stopped:
            s = "Stopped logging"
        elif (t - first[mid]).days <= 90:
            s = "New (< 3 months)"
        elif mid in pb90:
            s = "Progressing"
        elif mid in plateaued:
            s = "Plateaued"
        else:
            s = "Steady"
        out.append((mid, m["Name"], s))
    return pd.DataFrame(out, columns=["MemberID", "Name", "Status"])
