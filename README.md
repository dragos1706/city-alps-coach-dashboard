# City Alps · Coach dashboard (demo)

A Streamlit demo of what a coach could see on top of the
[City Alps PB tracker](https://github.com/dragos1706/city-alps-pb-tracker), for showing the gym owners.

**All data is synthetic.** Names, results and notes are generated from a fixed seed every day
(`coach/synth.py`). No real member data is used or read, because the demo is public and real
notes can contain health details.

## What's in it

| Tab | For the coach |
| --- | --- |
| Overview | Active members, who logged recently, PBs this month, entries per week, status of every member, recent PBs |
| Needs attention | Notes mentioning pain or a body part (with which exercises they come from: dips stand out), members who stopped logging, member/exercise pairs that have plateaued |
| Member | One member: estimated 1-rep max over time with PBs marked, band progression for pull-ups and dips, their notes |
| Pull-up & dip bands | How much band help members use month by month, who needs less help than 3 months ago, who is unassisted |

Rules (PB, plateau, stopped logging, flag words) are in `coach/config.py` and `coach/metrics.py`,
and summarised in the app's sidebar.

## Data model

Mirrors the tracker's Google Sheet exactly (see its `sheet/data-model.md`):

- `Members`: `MemberID | Name | Active`
- `Exercises`: `Exercise | Type | Active`, Type is `WeightReps`, `RepsBands` or `RepsText`
- `Log`: `Timestamp | MemberID | Name | Exercise | Weight_kg | Reps | Detail | Notes`

Bands are `Red, Black, Orange, Green` (as `BANDS` in `Code.gs`), `No band` when unassisted.

**Assumption to confirm with the gym:** the tracker has no strength order for bands. To show band
progression the demo assumes Red 10 kg, Black 20, Orange 30, Green 40 kg of help
(`BAND_ASSIST_KG` in `coach/config.py`).

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
python -m coach.synth   # optional: writes the synthetic tabs to data/*.csv to inspect
```

## Pointing it at real data later

`load()` in `app.py` is the only place data comes in. Swapping `synth.build()` for a read of the
three sheet tabs (e.g. with `gspread` and a service account) is all it takes, but then the app must
**not** be public: it would show names, results and health notes. Decide that with the owners first.
