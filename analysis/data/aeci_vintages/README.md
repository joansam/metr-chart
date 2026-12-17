# Superseded AECI vintages

Each file is one complete AECI vintage that `../aeci_systemcards.csv` (the
current vintage) used to hold, kept verbatim so earlier numbers stay
reproducible. The filename starts with the date of the data; the newest file
is the vintage that the current one replaced.

When a new vintage arrives, move the old `aeci_systemcards.csv` here as
`<date>_<slug>.csv` before writing the new one. Never edit these files.

They are used for one thing only: a Claude model in `MODELS` that is missing
from the current vintage takes its score from the newest file here that has
it, converted to the current scale by a straight line fitted on every model in
both files (`converted_aeci()` in `analysis/eci_conversions.py`). Converted
scores are labelled in the chart and never enter any fit. See NOTES.md
("Converting from older AECI vintages").

| File | Source |
|---|---|
| 2026-05-28_opus4.8_card_barry.csv | Alexander Barry's extraction from the Opus 4.8 card's chart |
| 2026-07-15_fable5_card.csv | Fable/Mythos 5 system card |
| 2026-07-24_opus5_card.csv | Opus 5 system card |
| 2026-09-01_fable5.1_card.csv | Fable 5.1 system card |
| 2026-10-04_opus5.5_card.csv | Opus 5.5 system card |
| 2026-11-09_fable5.2_card.csv | Fable 5.2 system card |
| 2026-12-04_rsi_paper.csv | RSI working paper (Dec 4 data), plus Opus 4.7/4.8 from Kaplan's post on the same data |
