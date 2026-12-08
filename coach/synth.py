"""Synthetic data that mirrors the PB tracker's Google Sheet.

Nothing here is real member data. Names are invented first names plus an
initial, and every result and note is generated from a fixed random seed.

The three tables use the sheet's exact column headers:
  Members   MemberID | Name | Active
  Exercises Exercise | Type | Active
  Log       Timestamp | MemberID | Name | Exercise | Weight_kg | Reps | Detail | Notes

Run `python -m coach.synth` to write them to data/*.csv for a look.
"""
from __future__ import annotations

import itertools
from datetime import date, datetime, time, timedelta

import numpy as np
import pandas as pd

from .config import BAND_ASSIST_KG, BANDS, NO_BAND

SEED = 1706
HISTORY_DAYS = 548  # about 18 months

EXERCISES = [
    # name, type, typical e1RM for an average member (kg), rounding step
    ("Back Squat", "WeightReps", 70, 2.5),
    ("Deadlift", "WeightReps", 90, 2.5),
    ("Bench Press", "WeightReps", 45, 2.5),
    ("Hip Thrust", "WeightReps", 95, 5.0),
    ("Back Lunge", "WeightReps", 35, 2.0),
    ("Assisted pull-up", "RepsBands", None, None),
    ("Dips", "RepsBands", None, None),
    ("Farmer's carry", "RepsText", None, None),
]

FIRST_NAMES = [
    "Sanne", "Daan", "Lotte", "Milan", "Femke", "Bram", "Noor", "Jesse", "Eva", "Thijs",
    "Iris", "Ruben", "Lieke", "Sem", "Fleur", "Lars", "Anouk", "Joris", "Maud", "Timo",
    "Esra", "Youssef", "Priya", "Mateo", "Ines", "Kofi", "Hanna", "Luca", "Amira", "Olaf",
    "Roos", "Stijn", "Yara", "Niels", "Sophie", "Koen", "Zeynep", "Wout", "Elif", "Pieter",
    "Merel", "Hugo", "Nadia", "Gijs", "Julia", "Floris", "Lina", "Max", "Tess", "Arjun",
    "Bo", "Rik", "Isa", "Jonas", "Vera", "Siem", "Mila", "Tom", "Fenna", "Omar",
    "Kim", "Dirk", "Lara", "Wessel",
]

GENERIC_NOTES = [
    "Felt strong today", "Slept badly", "Last set was a grind", "Paused reps",
    "Tempo 3-1-1", "New shoes", "Grip gave out", "Easy, go heavier next time",
    "Tired after work", "Form felt better", "Coach checked depth", "Rushed session",
    "Belt on for top set", "Went up 2.5, felt fine",
]
HEALTH_NOTES = {
    "Back Squat": ["Left knee a bit sore", "Knee pain at the bottom", "Lower back tight, stopped early"],
    "Deadlift": ["Lower back tight", "Tweaked my back on the last rep", "Back fine again after physio"],
    "Bench Press": ["Shoulder pinched on last rep", "Wrist sore", "Elbow pain on the way down"],
    "Hip Thrust": ["Hip a bit sore", "Lower back tight"],
    "Back Lunge": ["Knee pain on the left side", "Ankle still stiff"],
    "Assisted pull-up": ["Elbow sore", "Shoulder felt off"],
    "Dips": ["Shoulder pain at the bottom", "Sternum sore after dips", "Wrist pain, stopped early",
             "Front of shoulder hurts, physio says go lighter"],
    "Farmer's carry": ["Grip gone, forearms sore", "Lower back tight"],
}

ARCHETYPES = ["progressing", "plateau", "stopped", "newcomer", "injured", "inactive"]
ARCHETYPE_P = [0.38, 0.20, 0.14, 0.10, 0.10, 0.08]

# Every band combination, sorted from most to least assistance.
BAND_COMBOS = sorted(
    [(c, sum(BAND_ASSIST_KG[b] for b in c))
     for r in range(0, len(BANDS) + 1) for c in itertools.combinations(BANDS, r)],
    key=lambda x: -x[1],
)


def _band_text(combo: tuple[str, ...]) -> str:
    return " + ".join(combo) if combo else NO_BAND


def _closest_combo(assist_needed: float, rng: np.random.Generator) -> tuple[str, ...]:
    """The band combination a member would pick for the help they need."""
    if assist_needed <= 2:
        return ()
    # Members rarely use three or four bands at once.
    options = [(c, a) for c, a in BAND_COMBOS if len(c) <= 2]
    best = min(options, key=lambda x: abs(x[1] - assist_needed) + rng.uniform(0, 3))
    return best[0]


def build(today: date | None = None) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return (members, exercises, log) DataFrames, with history ending on `today`."""
    today = today or date.today()
    rng = np.random.default_rng(SEED)
    start = today - timedelta(days=HISTORY_DAYS)

    exercises = pd.DataFrame(
        [(name, typ, True) for name, typ, _, _ in EXERCISES], columns=["Exercise", "Type", "Active"]
    )

    members, rows = [], []
    names = rng.permutation(FIRST_NAMES)
    initials = rng.choice(list("ABDEGHJKLMNPRSTVWZ"), size=len(names))
    for i, first in enumerate(names):
        mid = f"M{i + 1:03d}"
        name = f"{first} {initials[i]}."
        arche = rng.choice(ARCHETYPES, p=ARCHETYPE_P)
        members.append((mid, name, arche != "inactive"))

        # When this member logged: a start, an end and a weekly rhythm.
        first_day = 0 if rng.random() < 0.6 else int(rng.integers(0, 300))
        last_day = HISTORY_DAYS
        if arche == "newcomer":
            first_day = HISTORY_DAYS - int(rng.integers(35, 100))
        elif arche == "stopped":
            last_day = HISTORY_DAYS - int(rng.integers(30, 90))
        elif arche == "inactive":
            last_day = int(rng.integers(120, 360))
        per_week = rng.uniform(0.8, 2.4)
        layoff = None
        if arche == "injured":
            s = int(rng.integers(HISTORY_DAYS - 220, HISTORY_DAYS - 90))
            layoff = (s, s + int(rng.integers(21, 49)))

        strength = float(np.clip(rng.lognormal(0, 0.22), 0.6, 1.45)) * (1.0 if rng.random() < 0.5 else 0.72)
        gain = {"progressing": rng.uniform(0.25, 0.55), "plateau": rng.uniform(0.15, 0.3),
                "newcomer": rng.uniform(0.3, 0.6)}.get(arche, rng.uniform(0.15, 0.4))
        tau = rng.uniform(40, 90) if arche == "plateau" else rng.uniform(180, 420)
        lifts = list(rng.choice([e[0] for e in EXERCISES[:5]], size=int(rng.integers(2, 5)), replace=False))
        if rng.random() < 0.65:
            lifts.append("Assisted pull-up")
        if rng.random() < 0.45:
            lifts.append("Dips")
        if rng.random() < 0.25:
            lifts.append("Farmer's carry")
        # Pull-up and dip "ability": kg of body weight the member can move unaided.
        pull_gap0 = rng.uniform(15, 55) * (1.25 if strength < 0.85 else 0.85)
        dip_gap0 = pull_gap0 * rng.uniform(0.5, 0.8)
        shoulder_prone = rng.random() < 0.25
        hour = int(rng.choice([7, 8, 12, 17, 18, 19, 20]))

        for d in range(first_day, last_day):
            if layoff and layoff[0] <= d < layoff[1]:
                continue
            if rng.random() > per_week / 7:
                continue
            day = start + timedelta(days=d)
            t = d - first_day  # days of training so far
            if arche == "plateau":
                progress = gain * min(1.0, t / (tau * 2.5))
            else:
                progress = gain * (1 - np.exp(-t / tau))
            dip = 1.0
            if layoff and d >= layoff[1]:
                dip = min(1.0, 0.75 + 0.25 * (d - layoff[1]) / 60)
            session = rng.choice(lifts, size=min(len(lifts), int(rng.integers(1, 4))), replace=False)
            minute = 0
            for ex in session:
                minute += int(rng.integers(8, 20))
                ts = datetime.combine(day, time(hour, 0)) + timedelta(minutes=minute)
                kg, reps, detail = None, None, ""
                exdef = next(e for e in EXERCISES if e[0] == ex)
                if exdef[1] == "WeightReps":
                    e1rm = exdef[2] * strength * (1 + progress) * dip * rng.normal(1, 0.02)
                    reps = int(rng.choice([3, 5, 5, 5, 6, 8, 8, 10]))
                    step = exdef[3]
                    kg = max(step * 4, round(e1rm / (1 + reps / 30) / step) * step)
                elif exdef[1] == "RepsBands":
                    gap0 = pull_gap0 if ex == "Assisted pull-up" else dip_gap0
                    gap = gap0 * (1 - 2.4 * progress) / dip
                    combo = _closest_combo(gap + rng.normal(0, 3), rng)
                    reps = int(np.clip(rng.normal(7, 2), 2, 12))
                    detail = _band_text(combo)
                else:
                    kgs = int(round(16 * strength * (1 + progress) / 2) * 2)
                    reps = int(rng.choice([2, 3, 4]))
                    detail = f"2 x {kgs} kg, {int(rng.choice([20, 30, 40]))} m"

                note = ""
                health_p = 0.02
                if ex == "Dips" and shoulder_prone:
                    health_p = 0.22
                if layoff and abs(d - layoff[0]) < 21:
                    health_p = 0.45
                if layoff and 0 <= d - layoff[1] < 30:
                    health_p = 0.25
                r = rng.random()
                if r < health_p:
                    note = str(rng.choice(HEALTH_NOTES[ex]))
                elif r < health_p + 0.09:
                    note = str(rng.choice(GENERIC_NOTES))
                rows.append((ts, mid, name, ex, kg, reps, detail, note))

    members_df = pd.DataFrame(members, columns=["MemberID", "Name", "Active"])
    log = pd.DataFrame(
        rows, columns=["Timestamp", "MemberID", "Name", "Exercise", "Weight_kg", "Reps", "Detail", "Notes"]
    ).sort_values("Timestamp", ignore_index=True)
    log["Weight_kg"] = log["Weight_kg"].astype(float)
    return members_df, exercises, log


if __name__ == "__main__":
    from pathlib import Path

    out = Path(__file__).resolve().parent.parent / "data"
    out.mkdir(exist_ok=True)
    m, e, lg = build()
    m.to_csv(out / "members.csv", index=False)
    e.to_csv(out / "exercises.csv", index=False)
    lg.to_csv(out / "log.csv", index=False)
    print(f"{len(m)} members, {len(e)} exercises, {len(lg)} log rows -> {out}")
