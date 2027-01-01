# Project notes (context that isn't in the code)

## What this is

Recreation and extension of Alexander Barry's AECI -> METR time-horizon
conversions (abstatisticalconsulting.substack.com), plus a public-ECI leg,
wired into the interactive chart in `index.html`. Both of his posts
("Predicting Opus 4.8's Time Horizon from its AECI", May 29 2026, and
"Predicting Mythos/Fable 5's Time Horizon from its AECI", Jun 20 2026) are
reproduced exactly by `eci_conversions.py` / `aeci_metr_conversion.py`.

## Data provenance

- `../benchmark_results_1_1 (5).yaml` — METR-Horizon-v1.1 ground truth.
- `data/eci_scores.csv` — Epoch AI Benchmarking Hub download (Nov 13 2026,
  CC-BY 4.0, cite epoch.ai/benchmarks), copied verbatim from the
  `epoch_capabilities_index/eci_scores.csv` member of
  `https://epoch.ai/data/benchmark_data.zip` (the "LLM Benchmark Data" link on
  epoch.ai/benchmarks/use-this-data). **METR Time Horizons IS one of the
  ECI's inputs** (`in_eci=True` in the zip's `benchmark_metadata.csv`; the
  earlier claim here that it wasn't was wrong, or became wrong) — see
  "METR inside the ECI" below for what that does to the fits.
  **Format change (by Oct 2026):** the zip used to carry a flat
  `epoch_capabilities_index.csv` with one row per model *version*
  (`claude-opus-4-6`, `gpt-5.4-2026-03-05`, effort variants like `_high`);
  it now has one row per *model*, keyed by display name (`Claude Opus 4.6`,
  `GPT-4o (May 2024)`), with the effort variants folded in and — new —
  90% CIs (`eci_ci_low`/`eci_ci_high`). `MODELS` in `eci_conversions.py`
  keys on that name now. The old flat URL 404s.
  Epoch refit the index globally on each refresh, so every score drifts a
  little — Jul 15 -> Jul 24 moved tracked models by at most 0.3 pts, and
  Jul 24 -> Aug 2 by up to 1.8 (Kimi K3), and Aug 2 -> Oct 4 by up to 1.9
  (Opus 5 161.05 -> 162.94; GPT-5.3 Codex +1.2, Fable 5 +0.7, most others
  within ±0.5), and Oct 4 -> Nov 9 lifted the top of the scale 1–2.6 (GPT-6
  Astra 166.51 -> 169.07, Fable 5.1 +2.1, Fable 5 +2.0, Opus 5 +1.5, Opus 5.5
  +1.0; older models mostly within ±0.5), so never treat a refresh as a
  no-op: regenerate the arrays and re-check the stats quoted in BASIS_DOC.
  Nov 9 -> Nov 13 was a light refit (max 0.65, frontier models ≤0.5;
  GPT-6.1 Sol 168.94 -> 168.48) that added Fable 5.2.
  Epoch also *drops* rows on a refresh: the Nov 9 file has no GPT-5.3 Codex
  (and ~30 smaller models), the same way Codex Max vanished by Oct 4.
- `data/ai_companies_revenue_reports.csv` / `data/ai_companies_funding_rounds.csv`
  — Epoch AI "AI Companies" hub download (Aug 17 2026 snapshot; CC-BY 4.0,
  cite epoch.ai/data/ai-companies).
  Feeds the finance chart via `finance_data.py`. Refresh straight from
  `https://epoch.ai/data/ai_companies_revenue_reports.csv` and
  `https://epoch.ai/data/ai_companies_funding_rounds.csv` (updated ~weekly),
  then regenerate with `--emit-js`. A refresh that adds a company not yet in
  `finance_data.COMPANY_KEY` fails loudly — add it there and to COL/FIN_NAME
  in index.html (new colors go through the CVD/contrast validation noted below).
- `data/aeci_systemcards.csv` — AECI point estimates with CIs, one row per
  model, `source` naming the system card the vintage came from. **One vintage
  at a time.** Anthropic "rerun the ECI fit globally" at each release, so
  each card's chart is a different scale; vintages are only mixable when they
  agree on the models they share, and the Sep 1 2026 card broke that (Mythos 5
  161.29 -> 159.46, Opus 5 162.1 -> 160.73, both well inside their CIs but a
  full ~1.5 points), so the whole file was replaced rather than appended to.
  - **Superseded vintages are archived** in `data/aeci_vintages/` (one
    verbatim CSV per vintage, date-prefixed; see its README). On every swap,
    move the old file there first. The seven vintages since May 2026 were
    recovered from git history on Dec 17 2026.
  - **Converting from older AECI vintages (Dec 17 2026, owner's call).** A
    Claude model in `MODELS` that is missing from the current vintage takes
    its score from the newest archived vintage that has it, converted by
    `current = a + b*old`, an OLS line over every model in both vintages
    (`converted_aeci()`). One rule, no per-model choices. Why: it predicts a
    held-out model's new score far better than the ECI-implied route. Hiding
    each of the 7 Claude models with a measured ECI and both vintages (RSI
    paper -> risk update) and predicting it from the rest gave RMSE **0.30
    pts** for the conversion vs **3.6 pts** for ECI->AECI. Rules around it:
    converted scores **enter no fit** (not ECI<->AECI, not the AECI frontier;
    they are drawn as dashed diamonds like imputed ones), they carry no CI,
    and they are tagged "converted from older AECI" in the tooltip. They keep
    the internal date from their source vintage. Uncertainty ~±0.4 pts
    (residual sd of the line), about ±6% on horizon. Fable models are not
    affected (no archived vintage has a "Fable" row), so they stay on the
    implied-AECI route.
  - `rsi_paper` (superseded Dec 17 2026 by `aird_dec2026`) — Figure 1 ("The AECI Frontier") of *Recursive
    Self-Improvement and the Pace of AI Progress*, Anthropic Institute
    Working Paper 2026-04 (Dec 10 2026), "AECI scores as of 4 December 2026,
    the data behind Kaplan (2026)". Not a system card, but it is Anthropic's
    newest published AECI vintage, so the one-vintage rule takes it whole.
    **The figure is vector, so nothing is digitized from pixels**: every
    marker's centre was read from the PDF's drawing coordinates (pymupdf
    `get_drawings()`), calibrated on the ten y gridlines (2.78758 units per
    AECI point, max residual 0.0002 points) and the seven date ticks
    (0.30072 units per day, linear in days, residual 0.001 d). Every value
    lands on a 2-decimal number (124.160, 130.000, 186.320...), i.e. these
    are the plotted data, not approximations. Markers were matched to labels
    by colour and date. The figure has **no CIs**, so the CI columns are
    blank and the AECI view draws no whiskers on this vintage.
    Versus the Fable 5.2 card, recent models rose 1.2–2.6 (Mythos 5.2 177.12
    -> 179.44, Opus 5.5 174.78 -> 177.37, Mythos Preview 165.71 -> 167.95)
    and the METR-calibration models moved −1.2..+0.5 (Opus 4 −1.2, Opus 4.6 +0.5). New in this vintage: an
    AECI for **Mythos Preview (Early)** (163.97, internal date Feb 24 — the
    same snapshot METR measured), and internal Models 2 early (172.05),
    2 (175.75), 4 (181.81), 5 (179.99), 6 (183.59) and 7 (186.32). The
    figure plots internal release dates; internal->public delays for the 11
    Claude releases of 2025–26 average 13.45 d (median 8), lengthening lately
    (Mythos 5.1 26 d, Opus 5.5 14 d, Mythos 5.2 49 d).
  - Superseded: `fable52_card` — the Claude Fable 5.2 & Claude Mythos 5.2
    system card (Nov 9 2026; uploaded by the owner as a 4-page print of
    pp. 36–39, because assets.claude.com — where Anthropic now hosts the
    cards — is blocked in these sessions), §2.3.5. Anthropic refit on a
    Nov 6 basket (371 benchmarks, 10,803 observations, 1,026 models) with
    fixes for misconfigured long-context benchmarks, and again says values
    are not comparable with earlier cards. Frontier models rose 3.8–5.4
    (Opus 5.5 169.36 -> 174.78, Mythos 5.1 168.12 -> 172.62, Mythos Preview
    161.88 -> 165.71); the METR-calibration models rose 0–2.8 (Opus 4.6
    154.3 -> 157.1, Opus 4.5 +2.4) and 3 Opus fell 0.4. File replaced whole.
    Six rows are verbatim from Table 2.3.5.3.A (Mythos Preview, Mythos 5,
    Opus 5, Mythos 5.1, Opus 5.5, Mythos 5.2 — 177.12 [172.42, 182.94]); the
    other eight are digitized from Figure 2.3.5.3.B (2000x1300 raster, same
    style; 11.48 px per AECI point from the seven gridlines, max residual
    0.43 px). Dot centres were read as the midpoint of the dot's vertical
    chords just left and right of the whisker (the violet bar, black whisker
    and pink trend line all cross the dots, so plain blob centroids fail).
    Against the five tabulated points it reads centres within 0.05 (Mythos 5
    +0.14, Opus 5.5 +0.19 where dots overlap) and whisker ends within 0.1,
    reading caps ~0.06 low on average; recorded to one decimal, good to
    ~±0.2. Sonnet 3.5 anchors at 130 with no CI.
    Not used: the card's unreleased "Internal Model" (178.78 [173.75,
    185.18], scored on only 15 benchmarks). The chart plots released models
    on their release dates and that one has neither; this is the chart's
    scope, not a fit exception. Note the card's own trend fits DO include it.
    Like its predecessors, this chart omits Opus 4.1/4.7/4.8; it also plots
    on *internal* release dates (Mythos 5.2 ~Oct 1), whereas this chart uses
    public/system-card dates.
  - Superseded: `opus55_card` — the Claude Opus 5.5 system card (Sep 22 2026,
    www-cdn.anthropic.com/fc1b44717c85dc068bc6ba5024219938094694bd/), §2.3.5.
    Anthropic changed the AECI benchmark basket (338 -> 374 benchmarks,
    525 -> 732 models) and refit; the card says outright that values are not
    comparable with earlier cards. Recent frontier models rose 4.1–6.1 points
    (Mythos 5.1 161.98 -> 168.12, Opus 5 160.73 -> 165.18), older ones moved
    ~±1.5, so the file was replaced whole again. Five rows are verbatim from
    Table 2.3.5.3.A (Mythos Preview, Mythos 5, Opus 5, Mythos 5.1, Opus 5.5 —
    169.36 [165.23, 177.05]); the other eight are digitized from Figure
    2.3.5.3.B, a 2000x1300 raster in the same style as the Fable 5.1 card's
    (14.84 px per AECI point from the six gridlines, fit residual 0.03 px).
    Against the five tabulated points the digitizer read dot centres within
    0.06 (Mythos 5: 0.21, its dot overlaps a trend line) and every whisker
    end within 0.06, so the digitized rows are good to ~±0.1 and recorded to
    one decimal. Sonnet 3.5 again anchors at 130 with no CI.
    The card now reports two CIs: *global* (bootstrap refits, the same
    quantity as earlier cards' whiskers) and a new, narrower *local* one
    (gap to the three preceding Claude releases). The CSV keeps the global
    CI, for continuity. Like the Fable 5.1 chart, this one has no Opus 4.1,
    4.7 or 4.8; it does include Sonnet 4.5 and Mythos Preview.
  - Superseded: `fable51_card` — the "Anthropic ECI over time" chart in the
    Claude Fable 5.1 & Claude Mythos 5.1 system card (Sep 1 2026), Figure
    2.3.5.A, §2.3.5. The figure is a 2000x1300 raster, not a Datawrapper
    embed, so nine of the twelve points were digitized from it: dot centroids
    and whisker-cap rows calibrated against the y-axis tick marks (17.24 px
    per AECI point, so ~0.06 pt/px; whiskers read to ±1 px). The three points
    the card also quotes in prose — Mythos 5.1 161.98 [158.20, 169.00],
    Mythos 5 159.46 [156.30, 165.46], Opus 5 160.73 [157.35, 167.11] — are
    entered verbatim and double as the accuracy check: the digitizer read
    them as 161.96, 160.69 and 159.64 (CI ends all within 0.1), so the
    digitized rows are good to about ±0.2 and are recorded to one decimal.
    Sonnet 3.5 (Jun 2024) anchors the scale at 130 with no CI.
    This chart does NOT include Opus 4.7 or Opus 4.8 (the Fable 5 card's
    did), so they now have no AECI here — see the methodology note below.
    It is what the Sep 1 ledger rows were computed on.
  - Also superseded: `fable5_card` (Barry's Datawrapper extraction of the Fable 5
    card chart, datawrapper.dwcdn.net/qBQks/1/dataset.csv) and `opus5_card`
    (the Opus 5 point quoted in that card's §2.3.3). Both live in git history
    and are what Barry's two posts and the Jun/Jul ledger rows were computed
    on.
  Before appending the next card's rows, check the shared models agree; if
  not, replace the whole file again with the new vintage.

## Methodology decisions worth remembering

- **Mythos 5 vs Fable 5**: the system card's AECI point is Mythos 5; Epoch's
  public ECI measures the GA Fable 5. Same underlying model, different
  deployment variants — kept as separate rows, and the cross-variant pair is
  excluded from the ECI<->AECI fit basis (n=10 within-variant Claude pairs on
  the Opus 5.5 and Fable 5.2 vintages; n=9 on Fable 5.1; n=11 before Opus
  4.7/4.8 lost their AECI). Mythos 5.1 / Fable 5.1 and Mythos 5.2 / Fable
  5.2 are split the same way.
- **Provenance tiers**: measured > imputed (one index derived from the other
  via the ECI<->AECI line) > estimated (both indices derived from a measured
  METR horizon). **Only measured values set a score frontier.** Imputed and
  estimated points are still plotted, but a derived score carries no
  information the fit that produced it didn't already have, so letting one set
  the trend is the model steering its own input.
  This was not always so — imputed points used to join, and it went wrong in a
  visible way: Mythos 5's ECI is imputed from its AECI (162.43) while Fable 5's
  is measured by Epoch (161.55). They are the same underlying model on the same
  day, so the estimate outranked the real measurement, took the frontier, and
  knocked Fable 5, GPT-5.5 and GPT-5.6 Sol — all measured — off it.
  Effects of the fix: the ECI trend goes 14.79 -> 14.27 pts/yr with n=11 -> 12,
  every member now measured. The AECI trend goes 14.40 -> 15.84 with n=12 -> 10
  and becomes Anthropic-only, because AECI is published only for Anthropic
  models and every other lab's AECI here is just its ECI mapped through the
  fitted line. That is the honest reading of what the AECI view measures.
  Two consequences to know: the AECI view no longer draws a pre-mid-2024
  "previous trend" at all (one measured point, no line to fit — `lin` returns
  null and the legend entry drops rather than showing NaN); and "show tested
  models only" no longer changes a score trend, since the frontier is already
  measured-only. It now only controls which dots are drawn.
- **Estimation/prediction routes are lab-consistent**: Anthropic models go
  through the Claude-only AECI fit; other labs through the lab-adjusted
  (per-lab-intercept) ECI fit. The pooled fit misprices Claude models, which
  earn more horizon per capability point (see the ANCOVA intercepts: ~1.5x
  OpenAI through Oct 2026, ~1.3x on the Nov 9 data).
- **Why the fits carry no per-model exceptions.** The bar for special-casing is
  high here for a scientific reason, not a stylistic one: every hand-added
  exception is a researcher degree of freedom, and enough of them would let
  these fits be tuned to any conclusion. That improves in-sample appearance and
  not out-of-sample accuracy — which is the only accuracy that matters, since
  the whole point is predicting horizons for models METR has not tested. So an
  exception that makes a trend look better is evidence against itself, and a
  uniform rule producing an uglier number is usually the data talking. Earn
  accuracy through the validation ledger below (score predictions against METR
  results as they publish), not by adjusting what the fits are allowed to see.
- **Opus 5 gets no special treatment.** Every mechanism applies to it by the
  same rule as everything else, and the outcomes fall out of the data:
  no METR run, so it is absent from the TH frontier and the TH regressions,
  exactly like the other prediction-only rows; both indices measured, so it
  joins the ECI<->AECI fit; Anthropic, so its horizon is predicted through the
  AECI fit. On the score frontiers the running max puts it on AECI (162.1 >
  Mythos 5's 161.29) and off ECI (161.05 < Fable 5's 161.55). Since the AECI
  frontier is Anthropic-only, that split is now the normal case for Claude
  models rather than anything peculiar to Opus 5. (On the Fable 5.1 vintage
  the AECI frontier order is Mythos 5 159.46 < Opus 5 160.73 < Mythos 5.1
  161.98, so the same running max still puts Opus 5 on it.)
  A `TREND_EXCLUDE` hold-out was briefly added to keep it off the AECI
  frontier, on the theory that a distillation of the Mythos/Fable line is not
  an independent frontier push. It was removed: it changed the AECI trend by
  0.3% (14.44 -> 14.40 pts/yr) and the ECI trend by nothing, and it would have
  been the only per-model judgement anywhere in the chart's fits. Not worth
  the inconsistency. If a future model genuinely needs holding out, add the
  mechanism back deliberately and document why here — do not reach for it to
  shave fractions of a point.
- **AECI vintage swap, Sep 1 2026 (Fable 5.1 / Mythos 5.1 card).** The
  uniform rule is "the AECI file is the latest card's chart, whole"; two
  consequences fell out of it and were kept rather than patched:
  - *Opus 4.7 and 4.8 lost their AECI.* The new chart omits them, so they are
    now ECI-only rows and take the same route as Fable 5: Epoch ECI -> implied
    AECI through the fitted line -> horizon. Their predicted p50s move from
    18.7 h / 24.3 h to 17.3 h / 24.0 h, i.e. the implied-AECI route lands
    within ~8% of what their old measured AECIs gave. Carrying their old
    values forward on a rescaled axis was rejected: it would need a
    vintage-to-vintage correction fit, which is one more derived quantity
    dressed up as a measurement. If a later card re-plots them, they come back
    automatically.
  - *Every Claude prediction moved.* The rescale pulled the recent points
    down ~1.5 pts, and the AECI->TH fit barely changed (n=7 measured pairs;
    slope 0.1890 -> 0.1887, R² 0.997 -> 0.998, still ~3.7 pts per doubling),
    so predictions fell with the inputs: Mythos 5 61.3 h -> 43.4 h, Opus 5
    71.4 h -> 55.2 h, Mythos Preview 39.1 h -> 31.1 h. Mythos 5.1 at 161.98
    predicts 69.8 h p50 / 9.3 h p80. The ECI<->AECI line went from
    0.30 + 0.991*ECI (n=11) to 2.71 + 0.973*ECI (n=9). The ECI-side fits are
    untouched (no ECI changed). The AECI view's frontier trend (measured,
    Anthropic-only running max) goes 15.8 -> 15.1 pts/yr, n=10 -> 11, with
    Mythos 5.1 joining the frontier; the ECI trend is unchanged at 14.3.
  - The earlier ledger rows (61.3 h / 71.4 h) stand as written; the
    re-predictions are appended as 2026-09-01 rows so both vintages get
    scored when METR publishes.
  - Mythos 5.1 is dated 2026-09-01 (system card / GA date, the same
    convention as Opus 5). The card's chart plots its dot at ~Aug 7 2026,
    presumably the evaluated snapshot; Mythos Preview likewise plots ~Mar 23
    there against the Apr 7 launch date used here.
  - Fable 5.1's Epoch ECI (164.82) landed by Oct 4 and was added exactly as
    planned: an ECI-only row next to Mythos 5.1, routed through the implied
    AECI like Fable 5.
- **AECI vintage swap, Oct 4 2026 (Opus 5.5 card), and two new models.**
  Same uniform rule as the Sep 1 swap: the AECI file is the latest card,
  whole. This one is a much bigger rescale, and it moves the chart a lot:
  - *What changed in the fits.* The AECI->TH fit is calibrated on the seven
    Claude models with a METR run (3 Opus .. Opus 4.6), which moved only
    ~±1.5 points, but unevenly (Opus 4.6 152.7 -> 154.3, 3 Opus 125.9 ->
    125.1), so the line flattened: slope 0.1887 -> 0.1726, i.e. ~3.7 -> 4.0
    AECI points per horizon doubling (R² 0.998 either way). The ECI<->AECI
    line went from 2.71 + 0.973*ECI (n=9) to -9.29 + 1.0645*ECI (n=10; Opus
    5.5 joins): the new scale is stretched at the top, ~1.06 AECI per ECI.
  - *What changed in the predictions.* The frontier rose ~4–6 AECI points
    against a fit that barely moved, i.e. roughly 1–1.5 extra doublings:
    Mythos 5.1 69.8 h -> 123.6 h, Opus 5 55.2 h -> 74.4 h, Mythos 5
    43.4 h -> 66.1 h, Mythos Preview 31.1 h -> 42.1 h (p50). That is
    Anthropic's rescale, not new horizon evidence. It was kept, not patched:
    the card's stated reason for the refit is better coverage at the top of
    the scale, and anything else would mean a hand-built cross-vintage
    correction. The re-predictions are in the ledger as Oct 4 rows beside
    the Sep 1 ones, so METR results (if any arrive) will score both vintages.
  - *Claude Opus 5.5* (Sep 22 2026; system-card date, the same as Epoch's):
    AECI 169.36 measured, ECI 167.35 measured, so it is routed like Opus 5 —
    joins the ECI<->AECI basis, horizon via the AECI fit: **153 h p50 /
    20 h p80**. For scale, the ECI routes give 69 h (Anthropic lab-adjusted)
    and 48 h (pooled). That ~2.2x gap between AECI and lab-adjusted-ECI
    routes is not new — it was ~2.1x for Opus 5 on the Sep 1 vintage.
  - *GPT-6 Astra* (OpenAI's GPT-6 flagship; announced and Epoch-dated
    Sep 3 2026, API Sep 4): ECI 166.51 only. OpenAI has METR-tested models,
    so it takes the openai lab-adjusted ECI fit like GPT-5.5 / 5.6 Sol:
    **38.8 h p50 / 6.5 h p80**. Its AECI (167.96) is imputed through the
    Claude-only ECI<->AECI line and so, like every non-Anthropic AECI, never
    sets the AECI frontier. The only published horizon-like number for it is
    UK AISI's *no-chain-of-thought* math horizon (~31 min, in OpenAI's system
    card) and a LessWrong estimate of the same no-CoT quantity (~15–40 min);
    neither measures METR's agentic horizon, so neither is used.
  - Neither model has a METR horizon: METR's Opus 5.5 pre-deployment summary
    (quoted in the card, §2.3.6) is qualitative AI-R&D evidence only, and
    METR's public results YAML has not been updated since Mythos Preview.
  - *Frontier trends.* AECI 15.1 -> 18.0 pts/yr (n=11 -> 12, Opus 5.5
    joins); ECI 14.3 -> 15.1 pts/yr (n=12 -> 15: Epoch's refit lifted Fable 5
    to 162.22, above GPT-5.6 Sol's 161.80, so Sol drops off; Opus 5 at
    162.94 now beats Fable 5 and joins; Fable 5.1, GPT-6 Astra and Opus 5.5
    all join — Astra is a measured ECI record on its Sep 3 date). The card's own historical fit is 14.7/yr plus a one-time
    +5.9 jump at Mythos Preview — the chart's uniform running-max OLS reads
    that jump as slope.
- **AECI vintage swap + Epoch refresh, Nov 9 2026 (Fable 5.2 / Mythos 5.2
  card).** Same uniform rules as Sep 1 and Oct 4: the AECI file is the
  latest card, whole; the ECI file is Epoch's latest, whole.
  - *What changed in the fits.* AECI->TH (still the same 7 Claude models
    with a METR run) flattened again because the new scale stretches the
    top more than the bottom (Opus 4.6 +2.8, 3 Opus −0.4): slope 0.1726 ->
    0.1548, i.e. 4.0 -> 4.5 AECI points per horizon doubling (R² 0.998 ->
    0.997). ECI<->AECI: -9.29 + 1.0645*ECI -> -18.49 + 1.1363*ECI (n=10,
    R² 0.993): ~1.14 AECI per ECI point at the top now. Pooled ECI->TH:
    n 20 -> 19 (GPT-5.3 Codex lost its ECI, see below), R² 0.967 -> 0.976,
    4.47 -> 4.77 ECI pts per doubling. Lab-adjusted: R² 0.984, n=19; the
    Anthropic/OpenAI intercept ratio fell ~1.5x -> 1.31x (Google 1.51x).
  - *What changed in the predictions (p50).* The frontier rose ~4–5 AECI
    points but the fit flattened by about the same number of doublings, so
    Claude predictions moved only +2–16%: Mythos 5.1 123.6 -> 126.7 h, Opus 5
    74.4 -> 77.0 h, Mythos 5 66.1 -> 68.8 h, Opus 5.5 153.1 -> 177.0 h (it
    rose most, +5.4 AECI). Fable 5.1 (implied AECI) 88.1 -> 101.1 h. Non-Claude
    predictions rose with Epoch's refit: GPT-6 Astra 38.8 -> 48.3 h.
  - *Claude Mythos 5.2* (dated Nov 9 2026, the card date per the owner; the
    card's chart plots it ~Oct 1, its internal release): AECI 177.12
    measured -> **254 h p50 / 33 h p80**. No public ECI (implied 172.14). It
    joins the AECI frontier and becomes the anchored-trend point in all
    three views. METR tested a stronger pre-release snapshot (§2.3.6) but the
    card reports no horizon, so the ledger row is still event-based.
  - *Claude Fable 5.2*: Epoch published its ECI by Nov 13 — 173.44 [169.93,
    177.49], dated Nov 9 — and it was added exactly as planned: ECI-only
    row, implied AECI 178.3 -> **307 h p50 / 39 h p80**. That is above Mythos
    5.2's 254 h because Fable's public ECI maps to an AECI 1.2 above Mythos
    5.2's measured 177.12 (well inside its CI). The two are different
    deployment variants, kept apart like every earlier Mythos/Fable pair,
    so neither number is adjusted toward the other. Fable 5.2 is a measured
    ECI record, so the ECI frontier trend goes 16.2 -> 16.6 pts/yr (n=14 ->
    15); its AECI is imputed, so the AECI trend is unchanged at 20.6. It
    also takes over the anchored-trend point in the TH and ECI views
    (newest, and higher than Mythos 5.2 on the same day).
  - *New non-Anthropic models.* One per lab release, matching how GPT-6
    Astra (not Sol/Luna) and GPT-5.6 Sol (not Terra/Luna) were chosen: the
    top-ECI model of the release. GPT-6.1 Sol (Sep 29; 168.94; openai
    lab-adjusted) -> 47.4 h p50; Gemini 4 Argon (Sep 30; 166.45; limited
    access; google lab-adjusted) -> 28.4 h p50. Lower tiers (GPT-6 Sol/Luna,
    GPT-6.1 Terra), and labs not on the chart (Meta's Muse Wonder 162.02,
    xAI) were left out. The Nov 13 refresh added, by the same rule, Kimi
    K3.1 Pro (Oct 23; 161.37; pooled fit, no Moonshot METR data) -> 16.1 h
    p50. Gemini 4 Carbon (169.76) was then listed by Epoch as *unreleased*, so
    it stayed out of scope; it shipped Nov 10 and was added Dec 17. Neither new model sets the ECI frontier (GPT-6
    Astra's 169.07 is still the measured record).
  - *GPT-5.3 Codex lost its ECI* (no row in the Nov 9 file), so it is now
    "estimated from TH" like Codex Max and drops out of the ECI fits. Its
    MODELS key stays, so it returns if Epoch restores it.
  - *Frontier trends* (chart's 2024+ running-max OLS): AECI 18.0 -> 20.6
    pts/yr (n=12 -> 13, Mythos 5.2 joins); ECI 15.1 -> 16.2 pts/yr (n=15 ->
    14: GPT-5.3 Codex leaves with its ECI, Opus 5.5's 168.36 is now below
    Astra's 169.07 and drops off, and Opus 4.6 — no longer behind Codex —
    rejoins). The
    card's own fits: 15.3/yr breaking to 28.7/yr at Oct 2025 (1.88x, 95% CI
    1.62–2.28x), or 16.2/yr with a +8.8 jump at Mythos Preview; both include
    its internal model.
- **AECI vintage swap, Dec 11 2026 (RSI working paper) — and the chart's
  one per-model exception, Model 7.**
  - *Uniform consequences.* Mythos Preview (Early) now has both a METR run
    (17.4 h p50) and a measured AECI, so it joins the AECI->TH fit: n 7 -> 8,
    and the first calibration point from the frontier era. The fit flattens
    from 4.48 to 4.87 AECI points per doubling (R² 0.997 -> 0.988), and even
    with the point inside it the line over-predicts it (25.2 h fitted vs 17.4 h
    measured). ECI<->AECI: -26.46 + 1.1909*ECI (n=10, R² 0.989). Claude
    predictions fell 4–19% (Mythos Preview +2%): Mythos 5.2 254 -> 228 h, Fable 5.2 307 -> 250 h,
    Opus 5.5 177 -> 170 h, Mythos 5.1 127 -> 114 h. ECI-side fits unchanged.
  - *Model 7 (unreleased) — DELIBERATE EXCEPTION, owner's call.* The chart's
    scope rule is "models with a public release or a METR run" (it is why
    the Fable 5.2 card's Internal Model was left out). Model 7 has neither;
    it is added anyway, alone — Models 2 early, 2, 4, 5 and 6 from the same
    figure stay out. It is dated by its internal date (Nov 10) + a 45-day
    release delay = Dec 25 2026 (owner's choice, Dec 14). It was first dated
    Dec 3, using the mean internal->public delay of the Mythos-class releases
    in the figure (Preview 6 d, Mythos 5 9 d, 5.1 26 d, 5.2 49 d = 22.5 d,
    rounded up), but that date passed with no release; 45 d sits just under
    the latest Mythos delay (49 d). The tooltip says "predicted, 45-day
    delay". Its
    AECI is measured, so it routes through the AECI fit: **607 h p50 / 90 h
    p80**. Measured effect: no conversion fit changes (no METR run, no public
    ECI); the AECI frontier trend goes 22.04 -> 22.72 pts/yr (n=14 -> 15,
    +3.1%; it was 22.84 at the Dec 3 date); it becomes the AECI frontier record and the anchored-trend point
    in all three views (its ECI, 178.67, is imputed). For comparison, the
    uniform alternative of adding all six internal models (with the 22.5-day
    delay rule) gives 23.8/yr and takes Mythos 5.2 off the AECI frontier. Visible in the
    UI via the name "Model 7 (unreleased)" and a sentence in both views'
    footnotes. To undo: drop its row from `aeci_systemcards.csv` and its
    MODELS/PREDICTED_DATES entries; nothing else refers to it.
  - *Frontier trends:* AECI 20.6 -> 22.72 pts/yr (22.04 without Model 7);
    the paper's own fit, which includes the internal models, is 15.3/yr
    breaking to 32.3/yr at Oct 2025. ECI unchanged at 16.6.
- **Kaplan post + Epoch refresh, Dec 17 2026.**
  - *Kaplan's Dec 4 post* ("Measuring model capabilities for pacing the
    frontier", anthropic.com/research/measuring-capabilities-pacing-frontier)
    draws its charts from data embedded in the page (series,x,y,label CSV).
    The values come straight from there, with no digitizing. It is the same
    Dec 4 data as the RSI paper, which says so. Every Claude model in both
    matches to within 0.05, so it is the same scale, not a rescaled one. It is
    published to 1 decimal.
  - *Opus 4.7 161.1 and Opus 4.8 164.4 AECI added* (`source=kaplan_post`;
    internal dates Apr 10 / May 18, from decimal years 2026.274 / .378 at
    doy/365, ±1 day). They are absent from the RSI paper's chart but part of
    the same vintage, so including them is the uniform rule. Measured effect:
    ECI<->AECI gains 2 pairs (n 10 -> 12). Opus 4.7 16.6 -> 16.7 h and Opus
    4.8 25.4 -> 26.8 h, now routed through their measured AECI. Neither is an
    AECI frontier point (Mythos Preview's 167.95 is already above them).
  - *Fable AECI: kept imputed (owner's call).* Kaplan labels the scores
    169.9 / 174.6 / 179.4 "Fable 5 / 5.1 / 5.2"; the RSI paper labels the
    identical scores and dates "Mythos 5 / 5.1 / 5.2". So Anthropic measures
    one score per underlying model, and the Fable 5.1 point is "from an
    earlier internal version of that model". Using those scores for Fable
    would have meant: ECI<->AECI n 10 -> 13 (R² 0.989 -> 0.992), and Fable 5
    / 5.1 / 5.2 51.6 / 83.8 / 250.2 h -> 58.7 / 114.1 / 227.9 h (measured
    on the old ECI file). Not adopted. Fable models keep the ECI -> implied
    AECI route.
  - *Kaplan's OpenAI AECI series* (13 models, GPT-4 120.2 ... GPT-6.2 Astra
    176.4, run at public settings, "not like-for-like") is recorded here but
    not used: the AECI stays Anthropic-only (owner's call).
  - *Epoch refresh (Dec 17 download).* The ECI file was replaced whole.
    Epoch re-ran the index: 248 of 256 scores moved and 16 models are new.
    The newest Claude models fell most: Fable 5.2 173.44 -> 172.06, Fable
    5.1 166.99 -> 166.05, Opus 5.5 168.54 -> 167.79. The anchors are
    unchanged (3.5 Sonnet 130, GPT-5 150). ECI<->AECI: -26.46 + 1.1909*ECI
    -> -29.16 + 1.2110*ECI (n=12, R² 0.989). Pooled ECI->TH R² 0.976 ->
    0.974, 4.77 pts/doubling. Lab-adjusted R² 0.984 -> 0.982 (Anthropic ~1.31x
    OpenAI, ~1.51x Google). Predictions: Fable 5.2 250 -> 221 h (implied AECI
    180.1 -> 179.2, now 0.2 below Kaplan's 179.4), Fable 5.1 84 -> 78 h,
    GPT-6.1 Sol 44 -> 41 h, others within ±6%. Gemini 4 Argon is re-dated
    Sep 30 -> Oct 13 (Epoch now lists it as API access).
  - *New models (owner's say-so):* GPT-6.2 Astra (Nov 17; 170.54) -> 60 h,
    GPT-6.3 Astra (Dec 11; 175.08) -> 118 h, Gemini 4 Carbon (Nov 10;
    168.64; Epoch now lists it as released, API access) -> 39 h, and Gemini
    4 Neon (Nov 18; 170.48) -> 52 h p50, all via lab-adjusted fits. Not
    added: GPT-6.2 Sol, Gemini 4 Hydrogen, GLM-5.4 (156.66), Qwen4-Max, and
    others.
  - *Frontier trends:* ECI 16.63 -> 16.68 pts/yr (n 15 -> 16). GPT-6.3 Astra
    is the new measured ECI record. The refresh alone would give 16.28; the
    four new models add +0.4. AECI unchanged at 22.72. The anchored trend
    is still Model 7 (Dec 25, the newest point).
- **AECI vintage swap, Dec 17 2026 (AI R&D Risk Update, Fig. 2.1.1.A).**
  Anthropic's "AI R&D Risk Update: December 2026" (anthropic.com/document/
  dec-2026-aird-risk-update -> assets.claude.com PDF, p. 8) charts AECI
  scores "updated after" the Dec 4 data behind the RSI paper and Kaplan's
  post. So it is the newest vintage and, by the one-vintage rule, replaces
  the file whole (`source=aird_dec2026`).
  - *Digitized, not exact.* The figure is a 2048x1317 PNG (kept, with its
    config, in `analysis/figures/`), read by the new
    `analysis/digitize_figure.py`. Each marker centre comes from a circle
    fit to ~150 sub-pixel edge points along rays, dropping rays that hit
    neighbours, so overlapping markers aren't biased. Axes come from
    gridlines (snapped to whole pixels in this image; 9-line fit, residual
    ≤0.05 pts) and tick marks (≤0.3 d). Error bars come from following each
    marker's own whisker to its cap.
  - *Accuracy.* Self-test on synthetic charts in the same style (`--selftest`,
    6 charts x 18 markers, with overlaps): worst error 0.03 pts per value,
    0.2 d per date, 0.11 pts per CI end. A cap that can't be seen is left
    blank, never guessed.
  - *Real figure.* Filled-marker radii agree to 0.07 px and edge residuals
    are 0.03–0.06 px. An end-to-end check refits the figure's own trend from
    the digitized points: 14.95 -> 32.60 pts/yr with a break on Oct 8 2025,
    vs the legend's "15.0/yr, breakpoint Oct 2025 -> 32.6/yr, 2.17x" (2.18x
    here). Claude 3.5 Sonnet reads 129.91. It is exactly 130.00 in the RSI
    paper and Kaplan's post, plausibly a fixed anchor of the scale; if so,
    ~0.1 pts is the digitizing error here. Treat values as ±0.1.
  - *CIs are back.* They are the figure's thin grey global 95% ranges
    (1,000 IRT refits resampling benchmarks), not the violet "gap to 3 prior
    releases" bars. Claude 3.5 Sonnet's range is narrower than its marker
    (< ±1.2), so its CI is blank.
  - *Values vs the Dec 4 vintage.* 2026 models are mostly 0.5–0.85 lower
    (Mythos 5.2 179.44 -> 178.89, Opus 5.5 177.37 -> 176.85, Mythos Preview
    167.95 -> 167.10). Model 7 is higher, 186.32 -> 187.06. Models before
    2025 are within ±0.3. Internal dates move by 0–1.5 d, except Mythos 5.1:
    Aug 6 -> Aug 16 (Kaplan had flagged that point as "an earlier internal
    version"). Excluded internal models: Model 2 early 171.30 (Jul 10),
    Model 2 175.15 (Aug 7), Model 4 181.16 (Sep 26), Model 5 179.35 (Oct 21,
    hollow), Model 6 182.86 (Nov 6).
  - *Opus 4.7/4.8 are not in this figure.* The one-vintage rule doesn't
    mix in the Dec 4 values, so ECI<->AECI goes n 12 -> 10. Their scores
    are now converted from the RSI-paper vintage (rule above; line
    current = 0.15 + 0.9969*old, n=16): Opus 4.7 161.1 -> 160.74, Opus 4.8
    164.4 -> 164.03. Horizons: Opus 4.7 16.7 -> 17.0 h, Opus 4.8 26.8 ->
    27.3 h (p80 2.6 / 4.2 h). The ECI-implied route would have given 17.3 /
    26.0 h.
  - *Fits.* AECI->TH (n=8): 4.87 -> 4.81 pts per doubling, R² 0.988 ->
    0.987. ECI<->AECI: -29.16 + 1.2110*ECI (n=12) -> -27.62 + 1.1983*ECI
    (n=10, R² 0.986). ECI-side fits are unchanged.
  - *Predictions (p50).* Model 7 607 -> 754 h (+24%), two ~11% effects
    stacking. (1) Its AECI rose 0.74 while every other 2026 model fell
    0.3–0.85; it is the largest residual (+1.17) on the old->new line. (2) The
    AECI->TH slope steepened 0.1423 -> 0.1441, which raises predictions more
    the further out they sit: +3% at AECI 140, +8.5% at 170, +12% at 187.
    For other models (1) is negative and the two roughly cancel. Mythos 5.2 228 -> 232 h, Opus 5.5 170 -> 173 h,
    Opus 5 66 -> 68 h, Mythos 5.1 114 -> 111 h, Mythos Preview 44 -> 43 h.
    Fable models move <1% (the implied-AECI line shifted with the vintage).
  - *Frontier trends.* AECI 22.72 -> 22.67 pts/yr (n=15). Without Model 7
    it is 21.82, so Model 7's display-scope effect is now +0.85. ECI is
    unchanged at 16.68.
- **Weekly update, Dec 18 2026 (first scheduled run).**
  - *Releases checked:* Anthropic, none since Mythos/Fable 5.2 (Nov 9).
    OpenAI, none since GPT-6.3 Astra (Dec 11, already on the chart). Google:
    Gemini Helium (Dec 18; a cheaper Hydrogen successor, not in Epoch yet),
    Gemini Titanium (Dec 17; gated cyber-defence model, not in Epoch), and
    Gemini Decision 2 (Dec 15; a classifier, out of scope). Helium and
    Titanium are inside the 3-day wait, so next week's run picks them up if
    Epoch scores them. No new AECI publication.
  - *Epoch refresh (Dec 18 download).* Replaced whole. One new row, Mistral
    5 Flash Preview (Dec 17, 160.37), out of scope. Small re-run drift
    elsewhere. Fable 5.2 172.06 -> 172.51, Opus 5.5 167.79 -> 168.18, Fable
    5.1 166.05 -> 166.36, GPT-6.3 Astra 175.08 -> 174.70. Anchors unchanged.
    ECI<->AECI: -27.62 + 1.1983*ECI -> -26.37 + 1.1892*ECI (n=10, R² 0.987).
    Pooled ECI->TH 4.77 -> 4.79 pts/doubling (R² 0.974). Lab-adjusted R²
    unchanged at 0.982. AECI->TH unchanged.
  - *Predictions (p50):* GPT-6.3 Astra 118 -> 110 h (-7%), GPT-6 Astra 46 ->
    48 h, GPT-6.1 Sol 41 -> 43 h, GPT-6.2 Astra 60 -> 63 h, Fable 5.2 222 ->
    229 h (+3%). Everything else is within ±4%. Measured-AECI Claude
    predictions are unchanged.
  - *Frontier trends:* ECI 16.68 -> 16.75 pts/yr (n 16 -> 17). The uniform
    running-max rule now admits Gemini 3.1 Pro (Feb 19; 156.02 -> 156.25),
    which edges past Opus 4.6 (Feb 5; 156.21) by 0.04. AECI unchanged at
    22.67.
- **Opus 5.6 added, Dec 21 2026 (release day).** Source: System Card for
  Opus 5.6 and Sonnet 5.6, sec. 8.2, Figure 8.2.A (p. 220).
  - *Same vintage, so appended, not swapped.* The figure redraws the Dec 17
    risk-update data (its caption reuses that trend line). Digitized
    independently, the 16 rows in our file agree to mean +0.015, sd 0.05, max
    0.08 pts, i.e. digitizing noise. So the file keeps its rows and gains one
    (`source=opus56_card`), under the existing "mixable when they agree on the
    models they share" test. Replacing the file whole instead would give 416 h
    rather than 418 h for Opus 5.6 and lose Mythos 5.2's upper CI end.
  - *Value.* AECI **182.97** [175.96, 199.64], internal date Nov 6. It was
    "Model 6" in the risk update (182.86 there). Caveats from the card: the
    score is the model's first snapshot, plotted at the date of a later one;
    and METR says the snapshot it tested was stronger on AI R&D than the
    released model. So the released model's own AECI may differ slightly.
  - *Prediction.* 418 h p50 / 62 h p80 via the AECI fit. The AECI range alone
    spans ~150-4,600 h. No METR horizon was published: METR's report uses 10
    capability tasks and its MCI index instead.
  - *Fits unchanged* (no METR run, no ECI yet). Epoch had not scored it on
    Dec 21; when it does, Opus 5.6 joins the ECI<->AECI basis like Opus 5/5.5.
  - *Frontier trend.* AECI 22.67 -> 22.86 pts/yr (n 15 -> 16). Without Model 7
    it is 22.21 (was 21.82), so Model 7's display-scope effect is now +0.65.
  - *Not added:* Sonnet 5.6 (178.14 [172.31, 192.93], Dec 15) and Sonnet 5.5
    (174.13 [168.64, 187.16], Sep 16), per the flagship-tiers rule. The Epoch
    file was left for the weekly run; GPT-Ada (OpenAI, limited access, released
    Dec 21, ECI 177.39) is inside the 3-day wait and would be an ECI record.
  - *Digitizer changes* (`digitize_figure.py`): several ring colours;
    per-marker whisker colour and cap width; hollow candidates must cover half
    the circle and be blank inside (rejects letters and crossing lines); the
    whisker walk stops after 6 px of empty background, so a label beyond the
    end is no longer read as a cap. The risk-update figure re-reads
    identically and the self-test accuracy is unchanged.
- **GPT-Ada added + Epoch refresh, Dec 21 2026.**
  - *GPT-Ada* (OpenAI, limited access, Dec 21): Epoch ECI **177.39** [172.72,
    182.81]. Added on release day at the owner's request, ahead of the usual
    3-day wait. The score is thin: 11 benchmarks, vs 15 for GPT-6.3 Astra and
    20-28 for other recent flagships, and several of the 11 are at or near
    100%. So the tooltip tags it "provisional: 11 benchmarks" (`ECI_NOTE` in
    `eci_conversions.py`, display only). Update or drop the tag at each
    refresh as coverage grows (count distinct benchmarks per model in the
    zip's `processed_data_for_eci.csv`). Prediction: 182 h p50 / 30 h p80 via
    the openai lab-adjusted ECI fit. It enters no conversion fit.
  - *Epoch refresh.* Replaced whole; 16 new rows, 268 moved. Bigger than
    usual at the old end: GPT-4 121.57 -> 122.76, GPT-4o 128.13 -> 128.58.
    That steepens the ECI->TH fits: pooled 4.79 -> 4.67 pts/doubling (R²
    0.975), lab-adjusted slope 0.1472 -> 0.1508 (R² 0.984). ECI<->AECI:
    -26.37 + 1.1892*ECI -> -27.68 + 1.1985*ECI (n=10, R² 0.989).
  - *Predictions (p50):* a steeper line lifts the far end most. Gemini 4
    Carbon 41 -> 50 h, Gemini 4 Neon 50 -> 61 h, GPT-6 Astra 48 -> 55 h,
    GPT-6.2 Astra 63 -> 70 h, GPT-6.3 Astra 110 -> 122 h, Gemini 4 Argon
    28 -> 31 h, Fable 5.2 229 -> 222 h. Measured-AECI models are unchanged.
  - *Frontier trend (ECI):* 16.75 -> 16.85 pts/yr from the refresh (Claude 3.7
    joins the running max, Gemini 3.1 Pro leaves it), then -> **17.29** with
    GPT-Ada (n=18). AECI unchanged at 22.86.
  - *OpenAI's own index (OECI): not used yet.* openai.com and
    deploymentsafety.openai.com were blocked by the session's network policy.
    OECI is OpenAI's variant of the index (public plus internal benchmarks),
    so its scores must not be plotted as Epoch ECI; they'd need a conversion
    line fitted on shared models, like the older AECI vintages.
    Second-hand, unverified: a tutorial site gives GPT-Ada 176.9 and GPT-6.3
    Astra 174.6 on OECI v1.3; search text for OpenAI's Ada addendum quotes a
    provisional Epoch ECI of 178. Internal models: a Dec 15 LessWrong post
    (Dewi Gould, "Comparing Anthropic's and OpenAI's AI R&D metrics") says
    OpenAI had published no OECI for them. Not checked against OpenAI's own
    Dec 21 documents.
- **Weekly update, Dec 25 2026.**
  - *Releases since Dec 21:* none found from Anthropic, OpenAI or Google
    (Anthropic from its own news page; the other two from web search only,
    since openai.com is blocked). Carried over from last week: Gemini Helium,
    now past the 3-day wait and scored by Epoch. Not in Epoch, so not added:
    Gemini Titanium and GPT-6.2 Cyber (both gated cyber models).
  - *Gemini Helium added* (Dec 18): ECI **166.72**, 9 benchmarks -> 32 h p50 /
    7 h p80 via the google lab-adjusted fit. It enters no conversion fit and
    sets no frontier. It is the sole model of its release, so the weekly
    rule ("top-ECI model of each release") admits it. Inconsistency to know
    about: its predecessor Gemini 4 Hydrogen (Nov 12, 165.63) was left out on
    Dec 17, when the owner picked models by hand.
  - *Epoch refresh.* Replaced whole; three new rows (Opus 5.6 174.70, Sonnet
    5.6 168.94, Helium). Charted scores moved by at most 0.14 (GPT-Ada 177.39
    -> 177.25). Pooled and lab-adjusted ECI->TH unchanged to the precision
    quoted in the UI.
  - *Opus 5.6 joined the ECI<->AECI fit* (measured on both; n 10 -> 11), per
    the uniform rule. -27.62 + 1.1982*ECI -> -29.43 + 1.2111*ECI, R² 0.989 ->
    0.992. Its ECI rests on only 9 benchmarks (CI 10.2 pts wide), so this is
    the least settled point in the fit. Before it joined, the line put its
    AECI at 181.7 vs 182.97 measured (1.3 low). Effect: only the Fable models
    use this line on the default route. Fable 5 51.5 -> 53.8 h, Fable 5.1
    80.7 -> 85.2 h, Fable 5.2 222 -> 236 h (+4 to +6%; the refresh alone moves
    them under 1%). Fable 5.2 now sits 1.5% above Mythos 5.2 (232 h).
  - *Other predictions (p50):* GPT-Ada 182 -> 179 h, GPT-6.3 Astra 122 ->
    121 h, everything else within 1%.
  - *Provisional tags* (`ECI_NOTE`): Opus 5.6 and Helium (9 benchmarks each)
    join GPT-Ada (still 11).
  - *Frontier trends:* ECI 17.29 -> 17.27 pts/yr (n=18). Without GPT-Ada it
    is 17.04, with Opus 5.6 as the record instead. AECI unchanged at 22.86.
  - *AECI:* no new publication. Anthropic's "Piloting a speed limit on AI
    self-improvement" (Dec 21) mentions an internal **Model 8** (training
    finished Dec 3), with no AECI; internal models stay out.
  - *Model 7* reached its predicted date (Dec 25) with no release found. The
    date is left as is (45-day rule, owner's choice); re-dating is the owner's
    call.
  - *Not checked:* metr.org was blocked by the network policy, so new METR
    horizons were looked for by web search only (none found).
- **Weekly update, Jan 1 2027.**
  - *Releases since Dec 25:* none found (Anthropic from its news and
    system-card pages; OpenAI and Google by web search only, their sites are
    blocked). No models added. No new AECI publication.
  - *Epoch refresh.* Replaced whole, because the late-December models were
    scored on partial suites. Opus 5.6 **174.70 -> 176.46** (9 -> 11
    benchmarks), Helium 166.72 -> 167.00 (9 -> 12), GPT-Ada 177.25 -> 177.67
    (still 11), GPT-6.3 Astra 174.66 -> 174.50 (15 -> 18), Fable 5.2 172.09
    -> 172.61. Everything else on the chart moved < 0.5. Two rows dropped by
    Epoch (Gemini 2.5 Flash Sep 2025, GPT-3.5 Turbo Jan 2024) and two added
    (DeepSeek V4.1 Flash 1214, MiMo-V2.6 Pro); none is on the chart.
  - *Fits.* Pooled ECI->TH 4.67 -> 4.69 pts/doubling (R² 0.974); lab-adjusted
    slope 0.1508 -> 0.1503 (R² 0.983). ECI<->AECI -29.43 + 1.2111*ECI ->
    -25.79 + 1.1848*ECI (n=11, R² 0.993). AECI->TH unchanged.
  - *Opus 5.6 is the swing point in ECI<->AECI.* Holding it at its old 174.70
    would have given Fable 5 / 5.1 / 5.2 = 54 / 88 / 251 h; with the new score
    they are 50 / 81 / 227 h. So Dec 25's +4-6% on the Fables has mostly
    reversed: a partial-suite score moved them and the fuller one moved them
    back. The 3-day wait does not guarantee a settled score.
  - *Other predictions (p50):* GPT-6.2 Astra 70 -> 74 h, GPT-6.3 Astra 121 ->
    116 h, GPT-Ada 179 -> 187 h; the rest within about 3%. Measured-AECI
    models unchanged.
  - *Frontier trends:* ECI 17.27 -> 17.40 pts/yr (n=18; 17.29 without
    GPT-Ada). AECI unchanged at 22.86.
  - *Model 7* is now a week past its predicted date with no release found.
    Left as is pending the owner's call.
  - **METR's Nov 20 2026 update: not on the chart, and missed by the weekly
    runs until now.** Second-hand only (metr.org is blocked): p50 on TH1.1 and
    TH2 tasks pooled is **40.3 h for GPT-6 Astra** [13, 2,645] and **39 h for
    Opus 5.5** [12, 1,253]; ~29-32 h under alternative human-time estimates;
    doubling every 3.61 months [2.08, 4.94]. No p80 found. Our last
    predictions before it came out: GPT-6 Astra 47.1 h (Nov 13; 17% high),
    Opus 5.5 177 h (Nov 9; 4.5x high, though inside METR's interval).
    Caveat: our predictions are on the TH1.1 scale. Search text of METR's post
    (metr.org/blog/2026-11-20-q4-2026-capability-update) says TH2 is harder,
    so any given model scores lower on the combined suite than on TH1.1
    alone, which explains an unknown part of the gap. Not yet a clean test. Not acted on: no fit, data or
    ledger "actual" rows changed. Next step is METR's own data file, then a
    decision on whether the pooled scale can replace or sit beside TH1.1.
- **METR inside the ECI (checked Oct 4 2026): measured, small, left alone.**
  Epoch's index takes METR Time Horizons' average task score as one of its
  60 benchmarks, so every METR-tested model's public ECI partly encodes the
  very result the ECI->TH fits regress on. How much it matters, measured
  from the zip's own files: re-solving each model's ECI from
  `processed_data_for_eci.csv` with Epoch's published benchmark difficulties
  and slopes (`edi_scores.csv`) reproduces the published scores to a mean
  0.03 points; dropping the METR row moves the METR-tested models by
  -0.24 to +0.34 points (GPT-5.3 Codex, which has only 4 benchmarks; most
  move <0.1). Refitting the conversion on those METR-free ECIs changes no
  prediction by more than 2% (GPT-6 Astra 38.8 h -> 38.1 h; Claude AECI
  routes 0%) and the pooled R² 0.967 -> 0.965. Replacing Epoch's published
  scores with our own re-derivation would be a new derived quantity for a
  ~1% effect, so the published ECI stays. Re-check on refreshes: if METR's
  weight in the index grows (it is 1 of 4–30 benchmarks per model today),
  this can stop being negligible.
  *Nov 9 2026 re-check: could not be reproduced faithfully.* The same
  re-derivation (per-model fit of performance = sigmoid(slope·(ECI − EDI)))
  now misses Epoch's published scores by a mean ~0.9 points (max ~10), not
  0.03, and taking the best model version per model is worse — Epoch's
  aggregation changed with the per-model format and isn't documented in the
  zip. Indicative only: dropping the METR row moves the METR-tested models
  by -0.45 (GPT-4) to +0.21 (3 Opus), most <0.15, so still small. Fixing the
  reproduction is an open item.
- **METR-tested models still without an ECI.** GPT-4 1106, GPT-5.1 Codex
  Max and (since Nov 9 2026) GPT-5.3 Codex are "estimated from TH". Codex Max has no row in the Oct 4 file
  (the Aug 2 one had 149.96). Epoch's "GPT-4 Turbo (Nov 2023)" (126.47)
  pools three API versions — 1106-preview, 0125-preview and gpt-4-turbo —
  so equating it with METR's 1106 run is a judgement call; measured effect
  of making it anyway: n 20 -> 21, at most 1.4% on any prediction. Not done.
- **Kimi K3 counts as open weights, ahead of the data**: Epoch lists K3 as
  *API access* — Moonshot shipped K2.x as open weights but had not released
  K3's at the Jul 24 2026 snapshot. It is grouped with the open-weights markers
  anyway (owner's call, on the expectation that the weights are imminent), so
  the gold color is a deliberate divergence from `Model accessibility` in the
  CSV rather than a read of it. Revisit if the release doesn't happen. Its fit
  routing is unrelated to this and unaffected: no METR-tested Moonshot model,
  hence no ANCOVA intercept, hence the pooled ECI fit.
- **Open-weights reference models** (DeepSeek-R1, GLM-5.2): plotted for the
  open-vs-closed gap. Public ECI only — no METR run, no AECI — so they enter
  no fit anywhere (and sit below the running-max score frontier, so they can't
  join the score trends either). Their labs have no METR-tested model, hence
  no ANCOVA intercept: predictions route through the pooled ECI fit (flagged
  in `basis`; the chart's "ECI lab-adj" button falls back to pooled for them).
  DeepSeek keeps the shared open-weights gold; Z.ai/GLM-5.2 has its own pink —
  with the finance chart drawing whole trend lines, three-plus gold series
  became indistinguishable, so Zhipu was pulled out of the group color and
  Mistral (open-adjacent, behind the frontier — owner's call) took the gold
  slot. Same entity keeps the same color across both charts.
- **Slowdown scenario defaults**: it is a hypothetical, so it starts switched
  OFF, and its start date defaults to one year from whenever the page is
  opened (`DECAY_START_DEFAULT`) rather than a fixed date that would silently
  age into the past. The toggle label and legend both derive their year from
  that date, so nothing has to be hand-edited as time passes.
- **The slowdown does apply to ECI/AECI, and always did.** `scoreDecel` decays
  the score growth rate by the same fraction per *TH-doubling-equivalent* of
  score gained (K = ln2 / TH-fit slope), which is algebraically the same
  scenario as the TH-space decay: with ln(TH) = a + b·score, the substitution
  (y−y0)/ln2 = (s−s0)/K makes the two laws identical. It only looked absent
  because the score y-axis was fitted to the datapoints alone, so both trend
  lines left the top of the frame right where the decay begins. `scoreDomain`
  now grows to frame the curves while the scenario is displayed.
  One residual inconsistency worth knowing: the two views fit their baselines
  independently, so they don't describe quite the same world. The ECI trend
  (14.8 pts/yr) implies a 3.59-month TH doubling, close to the TH view's fixed
  3.5 months — there, the two slowdowns agree to within ~0.3 points at 2029.
  The AECI trend (14.4 pts/yr) implies 3.06 months, i.e. faster horizon growth
  than the TH view assumes, so it accrues more decay: 7.3 points of shortfall
  by 2029 against 5.9 if the TH curve's shortfall were imported directly. Both are defensible; the gap is a statement about the
  AECI-vs-TH baseline disagreement, not about the slowdown model.
- **Horizon unit ladder**: `fmtH` shows a value in the largest unit it reaches
  at least TWO of — 90 min stays minutes, 8 hours stays hours, 24 months reads
  "2 years". Day/week/month are the 8h/40h/160h working units the right-hand
  axis labels use; a year is 12 such months (1920h). The threshold tests the
  ROUNDED figure, so the larger unit never prints "1.x" and the smaller never
  prints a boundary value — that is what keeps "24 months" from appearing.
  Before this the ladder stepped at 1x every rung except months->years.
- **Permanent labels are placed by one rule, not per-model offsets.** The
  hand-tuned `{dx, dy}` per model went stale every time a model landed
  nearby (by the Opus 5.5 update, 1–6 label pairs overlapped per view, 6 at
  phone width). `placeLabels` now tries, for each label in order: a ring of
  spots touching the dot (only if no other dot is nearer the label than its
  own, so it can't be misread as a neighbour's); then a wider ring drawn
  with a thin leader line (which may not cross another dot or label); else
  the label is hover-only. Order: frontier points first, then newest, then
  the higher point on a same-day tie. `LBL` is just the set of names
  eligible for a permanent label. Which names survive depends on width —
  e.g. at 1100px Fable 5.1 and Opus 5 are hover-only in the TH view. The
  render test asserts zero overlapping permanent labels in all three views.
- **Responsive sizing**: the shell grows into the viewport (`SHELL_W`) instead
  of the old fixed 900px, and `CHART_HEIGHT` is 5/8 of viewport height (floor
  540, ceiling 950). Height is deliberately NOT "whatever is left after the
  chrome" — that fits 1080p scroll-free but leaves the plot squat, so the page
  now scrolls ~130px at 1080p in exchange for a properly proportioned chart.
  Width is then capped by height at 2:1, which is what stops the shell running
  to its 1600 ceiling and cancelling out the height; past that ratio the plot
  letterboxes and visually flattens the exponential the chart exists to show.
  Resulting plot aspect is ~2.1:1 at 1080p and ~1.8:1 at 1440p. Prose blocks
  keep a separate `PROSE_W` so line length stays readable when the chart is
  wider than text should be.
- **Trend lines can't drive the y-ceiling past the top labelled tick.** The
  chart runs to 2030, where the 3.5-month doubling reaches ~65 years. Letting
  that set the ceiling added a decade of unlabelled axis and pushed every
  measured point into the lower half, so `yhiDyn` caps the trend contribution
  at the highest tick (6 yr) and the fast line simply clips there. Real data
  and predictions are uncapped and still raise it. The alternative — extending
  YTICKS to ~72 yr — was rejected: it costs ~15% vertical compression of the
  whole chart to show one extrapolated line nobody should read literally.
- **Prediction-basis hover copy** lives in `BASIS_DOC` in index.html and quotes
  fit statistics (R², n, points-per-doubling, the ~1.5x Anthropic/OpenAI
  intercept ratio) straight from this script's report. Regenerating the fits
  can move those numbers, so re-read the report and update the copy whenever
  `--emit-js` changes FITS. Predicted dots also carry a "via ..." line naming
  the route actually used, which tracks the selected basis rather than the
  baked-in `PRED_RAW.basis` string.
- **Dates**: Mythos Preview (Early) plots at 2026-02-24 (system-card
  internal-availability date), overriding the YAML's 2026-04-07; the
  override lives in `gen_model_data.DATE_OVERRIDES` and is mirrored in
  `eci_conversions.IDX_DATE_OVERRIDES`.

- **Finance chart (revenue/valuations) rules are uniform by construction.**
  Revenue: every dated full-company annualized figure counts — all confidence
  tiers and all flavors (ARR / run rate / interpolation), because the flavor
  mix is the labs' reporting inconsistency, not ours to adjudicate; it is
  surfaced in tooltips instead of filtered on. Valuations: every closed round
  with a dated post-money valuation, primary and secondary alike (both are
  market-priced events); "late discussions"/cancelled rounds are out. Trends:
  unweighted OLS of ln(USD) on time wherever a company has ≥4 qualifying
  points in a series, dots-only below that — no per-company exceptions. All
  trend lines extrapolate exactly six months past the day the page is opened
  (uniform horizon that never silently ages, like DECAY_START_DEFAULT).
  Two readings to keep honest about: these are *reported* figures at irregular
  intervals, so the fits measure growth in what gets reported; and Anthropic's
  10.6x/yr revenue slope is real in the data but leans on a tiny 2023 base.
  The legend chips toggle companies in/out of the display (useful because the
  giants compress everyone else on the log axis) — display only: hiding a
  company rescales the axes but never refits any trend.
- **"Trend from last report / <model>" tooltip line**: hovering the
  current-era trend (fast TH/score line, or a finance company line) at a date
  past its most recent frontier point also shows the fitted slope re-anchored
  through that point, styled like the trend line it belongs to. Pure display
  arithmetic, not a second fit and never fed back into anything — it exists
  because an OLS line can sit well under a hot streak's latest report
  (Anthropic's May 2026 $47B is ~2x its fitted line). One DELIBERATE special
  case, owner's call: for TH/ECI/AECI the anchor is the newest
  frontier-setting point on screen even when predicted, imputed or estimated —
  unlike the frontier and trend fits, which stay measured-only. Today that
  means Mythos 5.1 in all three views: its predicted horizon (TH), its imputed
  ECI (163.64, above Fable 5's measured 161.55) and its measured AECI. Since
  Oct 4 it is Opus 5.5 in all three views (predicted TH, measured ECI and
  AECI). Since Nov 9 it is Mythos 5.2 in all three views (predicted TH,
  imputed ECI 172.14, measured AECI); since Nov 13, Fable 5.2 in the TH and
  ECI views (predicted TH, measured ECI 173.44); since Dec 11, Model 7
  (unreleased) in all three (predicted TH, imputed ECI 178.67, measured
  AECI). With "show tested models only" on, derived points are hidden
  and the anchor reverts to the newest measured point.
- **Developed vs released dates (tooltips only)**: the RSI paper's Figure 1
  dates each model at internal development, which `aeci_systemcards.csv`
  keeps in `internal_date`. `eci_conversions.py` generates `DEV_DATES` in
  `index.html` from that column, and the hover tooltip then reads
  "<internal> (developed), <plotted date> (released)". Model 7 says
  "(predicted, 45-day delay)" instead of "(released)"; Mythos Preview
  (Early) was never released, so it shows the developed date only. Plotting
  is unchanged: points and fits still use the public release date. Fable
  models get no developed date, because the paper charts the Mythos
  variants only. Date-only strings like "2026-02-05" parse as UTC midnight,
  so all date-only tooltip formats pass `timeZone:"UTC"`. Without it, US
  viewers saw the previous day (Model 7, then dated Dec 3, showed "Dec 2"). The
  render test runs in America/New_York to catch that bug.
- **Finance-chart colors**: labs shared with the capability chart keep their
  color (same entity, same hue, both charts; the open-weights gold covers
  DeepSeek, Moonshot, MiniMax and Mistral). The non-gold hues — xAI #2fbcd3,
  Z.ai #e069a8, Cohere #8f7bf0 —
  were checked with the dataviz palette validator against the #12121f surface:
  chroma, adjacent-pair CVD separation, normal-vision separation and contrast
  all pass. (The validator's lightness-band check fails for the *pre-existing*
  palette on this very dark surface; the new hues match that established
  brightness rather than repainting the page.)

## Validation ledger

`ledger.csv` is the out-of-sample scorecard: what the fits predicted, written
down *before* the outcome existed, then checked against reality. In-sample R²
says nothing about the predictions this project exists to make; special-casing
inflates it. The ledger is the counterweight — predicted values are append-only
and never edited, only their `actual`/`actual_date` fields get filled.

- Finance rows are automated: `python3 finance_data.py --ledger` (run it after
  a data refresh) appends the current fits' six-month-out revenue/valuation
  predictions for every fitted company, and scores any past prediction that
  has come due against the nearest report within ±60 days. Re-running on the
  same day is a no-op.
- `th_*` rows are event-based (empty `target_date`): fill `actual` by hand
  when METR publishes a run of that model. Seeded with the two AECI-fit
  predictions from the open-items list.

First observation for calibration (Aug 14 2026): the pre-refresh OpenAI
revenue fit (4.00x/yr, data through Feb 2026) implied ~$53B for Aug 13 2026;
Bloomberg reported "more than $40B" that day, so the trend overshot by ~30%
over a six-month horizon (or less, if 40B is a real underestimate). The
refreshed fit softened to 3.88x/yr.

Second observation (Aug 15 2026, owner-supplied figure not yet in Epoch's
dataset): Anthropic reportedly hit $63B annualized on Jun 30 2026. The OLS
fit (10.6x/yr, data through May 15) put Jun 30 at $40.3B — 56% under, because
the line averages back through the tiny 2023 base. The "trend from last
report" reading (May 15's $47B extended at the fitted slope) put it at
$63.3B — a ratio of 1.00, i.e. implied May->Jun growth of 10.2x/yr against
the fitted 10.6x/yr. Early but consistent lesson from both observations: the
plain OLS lines lag the current level for hot companies (exactly the bias the
anchored tooltip line displays), while the anchored reading was excellent at
a ~6-week horizon. Score the Feb 2027 ledger rows with this in mind.

Third observation (Aug 17 2026 refresh): Epoch ingested Anthropic's $65B run
rate dated Jul 31 (Bloomberg). Against the pre-refresh fit (data through
May 15): OLS said $49.2B (actual 1.32x above), anchored-from-May said $77.3B
(actual 0.84x). With the Jun 30 $63B figure this brackets a sharp July
deceleration — 63 -> 65 in a month is ~1.4x/yr annualized, versus 10x/yr
May -> June. One month proves little, but the pattern so far: OLS too low,
anchored-at-full-slope too high past ~6 weeks. The refreshed fit is
10.94x/yr (n=15) — the new point pulled it UP, since $65B sits above even
the steep line.

## Refreshing the finance data

Epoch updates the AI-companies CSVs roughly weekly. To refresh:

```
cd analysis
curl -sSL -o data/ai_companies_revenue_reports.csv https://epoch.ai/data/ai_companies_revenue_reports.csv
curl -sSL -o data/ai_companies_funding_rounds.csv  https://epoch.ai/data/ai_companies_funding_rounds.csv
python3 finance_data.py                # eyeball the new fits (growth, n, R^2)
python3 finance_data.py --emit-js      # paste over the FIN_RAW/FIN_FITS block in index.html
python3 finance_data.py --check-html   # must pass
python3 finance_data.py --ledger       # score due predictions, log this vintage's
cd render_test && npm test             # both finance views still render
```

Things a refresh can surface, and what to do:

- **A new company** → the script exits with an error naming it. Add it to
  `COMPANY_KEY` in `finance_data.py` and to `COL`/`FIN_NAME`/`FIN_ORDER` in
  `index.html`; validate any new color (see the finance-chart colors note).
- **A company crosses n=4** → it gains a trend line automatically. That is the
  uniform rule working, not something to review away.
- **Revised history** — Epoch edits old rows, not just appends. The diff of the
  committed CSVs shows exactly what moved; quote any notable revision in the
  commit message. Fits can drift on a refresh even with no new reports.

## Verification

- `python3 gen_model_data.py --check` — M_RAW in index.html matches the YAML.
- `python3 analysis/eci_conversions.py --check-html` — PRED_RAW, IDX_RAW and
  FITS in index.html match the regressions.
- `python3 analysis/finance_data.py --check-html` — FIN_RAW and FIN_FITS in
  index.html match the Epoch AI-companies CSVs.
- `cd analysis/render_test && npm install && npm test` — headless-Chromium
  smoke test of every chart view/toggle.
- All chart data is GENERATED (`gen_model_data.py`, `eci_conversions.py
  --emit-js`, `finance_data.py --emit-js`) — never hand-edit
  M_RAW/PRED_RAW/IDX_RAW/FITS or FIN_RAW/FIN_FITS.

## Environment notes (Claude Code on the web sessions)

The session's network egress allowlist was extended with: substack.com,
abstatisticalconsulting.substack.com, epoch.ai, datawrapper.dwcdn.net,
lesswrong.com (+ wildcards). anthropic.com itself remains blocked at the
gateway regardless of allowlist entries (platform special-casing), but the
CDN host that actually serves the system-card PDFs, www-cdn.anthropic.com, is
reachable — the Opus 5 card was pulled straight from it with curl, no manual
upload needed, and so was the Fable 5.1 card (Sep 1 2026). The PDFs are big
(Opus 5 is 16 MB / 193 pages, Fable 5.1 is 16 MB / 212 pages), which is over
WebFetch's limit, so curl + pypdf rather than WebFetch. The system python's
`cryptography` module is broken (pypdf/pdfplumber import fails); a throwaway
venv with pypdf + pymupdf works. The AECI figure is a raster image: pull it
out with pymupdf and digitize (dot centroids + whisker caps against the tick
marks) rather than expecting a dataset behind it. Substack bot-blocks
plain fetchers on
/home/post/ URLs but its JSON API works: 
`<publication>.substack.com/api/v1/posts/<slug>`.

## Open items / ideas

- Prediction intervals (the fits are unweighted OLS on point estimates;
  METR CIs are huge and unused, AECI CIs only drawn as whiskers).
- Epoch's ECI file now carries 90% CIs (`eci_ci_low`/`eci_ci_high`, since
  the Oct 2026 format change); ECI mode could draw whiskers from them. Not
  wired in yet.
- The "Pin trend to 13.5/yr (system card)" toggle quotes an older card's
  rate. The Opus 5.5 card fit 14.7/yr with a one-time +5.9 jump (or 14.4 ->
  22.2/yr with a Sep 2025 break); the current Fable 5.2 card fits 16.2/yr +
  8.8 jump, or 15.3 -> 28.7/yr with an Oct 2025 break, and now prefers the
  slope change; the Dec 2026 RSI paper reports 15.3 -> 32.3/yr with an Oct
  2025 break. Which (if any) the pin should track is an open call.
- The current AECI vintage (RSI paper) publishes no CIs, so AECI whiskers
  are gone until a vintage with CIs replaces it.
- Re-derive Epoch's Nov 2026 ECI scores from `processed_data_for_eci.csv`
  (see "METR inside the ECI") so the METR-circularity check is measured
  again rather than indicative.
- CLI sensitivity switches (`--drop-reward-hacked`, `--with-gpt35`) affect
  the report only, not the generated chart arrays (which always use the
  default fits).
- ~~A validation ledger~~ — exists now: `ledger.csv` + `finance_data.py
  --ledger` (see "Validation ledger" above). The capability-side entries
  (Mythos/Fable 5 at 61.3h/8.2h, Opus 5 at 71.4h/9.5h, plus the Sep 1 2026
  re-predictions and Mythos 5.1 at 69.8h/9.3h) are seeded as event-based
  rows; extending `--ledger`-style automation to
  `eci_conversions.py` is still open.
- Opus 5's Epoch ECI landed on Aug 2 2026 (161.05, dated 2026-07-24) and
  replaced the imputed 164.2. It is the first prediction-only row with BOTH
  indices measured, so it joins the ECI<->AECI basis (n=10 -> 11) and pulled
  that line close to 1:1 — AECI = 0.30 + 0.991*ECI, from 4.70 + 0.959*ECI.
  Its horizon still routes through the AECI fit, as for any Anthropic model.
