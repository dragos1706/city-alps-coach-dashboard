"""Settings a coach might want to tune. All in one place on purpose."""

# Same list and order as BANDS in the tracker's Code.gs.
BANDS = ["Red", "Black", "Orange", "Green"]
NO_BAND = "No band"

# ASSUMPTION, to confirm with the gym: how much help each band gives, in kg.
# The tracker deliberately has no strength order for bands. To show band
# progression we need one, so these numbers are placeholders.
BAND_ASSIST_KG = {"Red": 10, "Black": 20, "Orange": 30, "Green": 40}

# "Stopped logging": active member, no entry for this many days, after at
# least MIN_ENTRIES_BEFORE_STOP entries in total.
STOPPED_DAYS = 28
MIN_ENTRIES_BEFORE_STOP = 6

# "Plateaued": logged an exercise at least PLATEAU_MIN_LOGS times in the last
# PLATEAU_WEEKS weeks without a PB in that window.
PLATEAU_WEEKS = 10
PLATEAU_MIN_LOGS = 4

# Words that put a note on the "notes to check" list.
FLAG_WORDS = [
    "pain", "sore", "hurt", "injur", "tweak", "pinch", "tight", "physio",
    "knee", "shoulder", "back", "wrist", "elbow", "hip", "ankle", "sternum", "dizzy",
]
# Generic notes that contain a flag word but are not about the body.
FLAG_IGNORE = ["back fine again"]
