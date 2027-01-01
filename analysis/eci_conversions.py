#!/usr/bin/env python3
"""ECI <-> AECI <-> METR time-horizon conversions.

Extends analysis/aeci_metr_conversion.py (which recreates Alexander Barry's
AECI -> time-horizon fit) with Epoch's public Capabilities Index, giving three
fitted relationships:

    1. AECI -> ln(TH)   Claude models with an AECI and a METR result (n=8)
    2. ECI  -> ln(TH)   all models with a public ECI and a METR result (~20,
                        cross-lab: Claude / GPT / o-series / Gemini)
    3. ECI  -> AECI     Claude models with both indices (n=10)

Data sources:
    - METR-Horizon-v1.1 p50/p80 estimates: benchmark_results_1_1 (5).yaml
    - Public ECI: analysis/data/eci_scores.csv, the
      epoch_capabilities_index/eci_scores.csv member of Epoch AI's
      benchmark_data.zip (https://epoch.ai/benchmarks, CC-BY 4.0), one row per
      model keyed by Epoch's model name. Epoch's ECI DOES include METR Time
      Horizons as one of ~60 input benchmarks, so fit 2 is slightly circular;
      the measured effect is <2% on any prediction (see analysis/NOTES.md).
    - AECI: analysis/data/aeci_systemcards.csv - one vintage only: Figure
      2.1.1.A of Anthropic's "AI R&D Risk Update: December 2026" (scores
      updated after the Dec 4 data in the RSI working paper). The figure is a
      raster, read with analysis/digitize_figure.py (config and image in
      analysis/figures/; sub-pixel, ~±0.1 pts; see NOTES.md). Opus 5.6 comes
      from its own card's Figure 8.2.A, the same vintage redrawn. CIs are the
      global 95% ranges (Claude 3.5 Sonnet's is hidden behind the marker).
      Anthropic rerun the ECI fit globally at each release, so values drift
      between vintages (Mythos 5.1: 161.98 in its own card -> 172.62 in the
      Fable 5.2 card -> 174.58 in the RSI paper -> 173.79 here), which is
      why vintages are never mixed. See the `source` column.
      Superseded vintages live in analysis/data/aeci_vintages/. A Claude
      model missing from the current vintage takes its newest archived score,
      converted to the current scale (converted_aeci()); converted scores are
      flagged in the chart and enter no fit.

Usage:
    python analysis/eci_conversions.py               # print fits + tables
    python analysis/eci_conversions.py --eci 160.4   # convert a new model
    python analysis/eci_conversions.py --aeci 158.3

Sensitivity switches (affect the ECI fits, mirroring Barry's Apr 30 post):
    --drop-reward-hacked   exclude GPT-5.3 Codex / GPT-5.4, whose METR
                           horizons were depressed by reward-hacking attempts
    --with-gpt35           add GPT-3.5 Instruct at ECI 119 (Epoch's
                           back-extension of the index to earlier LLMs)

Chart integration (same pattern as gen_model_data.py):
    --emit-js              print the PRED_RAW array for index.html
    --check-html           verify index.html's PRED_RAW matches the fits
"""
import argparse
import csv
import os
import re
import sys

import numpy as np
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
METR_YAML = os.path.join(HERE, "..", "benchmark_results_1_1 (5).yaml")
ECI_CSV = os.path.join(HERE, "data", "eci_scores.csv")
AECI_CSV = os.path.join(HERE, "data", "aeci_systemcards.csv")
AECI_ARCHIVE = os.path.join(HERE, "data", "aeci_vintages")

# display name (must match the AECI csv) -> (metr_yaml_key, Epoch ECI model name, lab)
# None means the model lacks that value.
MODELS = {
    "Claude 3 Opus":           ("claude_3_opus_inspect",              "Claude 3 Opus",                    "anthropic"),
    "Claude 3.5 Sonnet":       ("claude_3_5_sonnet_20240620_inspect", "Claude 3.5 Sonnet",                "anthropic"),
    "Claude 3.5 Sonnet (new)": ("claude_3_5_sonnet_20241022_inspect", "Claude 3.5 Sonnet (October 2024)", "anthropic"),
    "Claude 3.7 Sonnet":       ("claude_3_7_sonnet_inspect",          "Claude 3.7 Sonnet",                "anthropic"),
    "Claude Opus 4":           ("claude_4_opus_inspect",              "Claude Opus 4",                    "anthropic"),
    "Claude Opus 4.1":         ("claude_4_1_opus_inspect",            "Claude Opus 4.1",                  "anthropic"),
    "Claude Sonnet 4.5":       (None,                                 "Claude Sonnet 4.5",                "anthropic"),
    "Claude Opus 4.5":         ("claude_opus_4_5_inspect",            "Claude Opus 4.5",                  "anthropic"),
    "Claude Opus 4.6":         ("claude_opus_4_6_inspect",            "Claude Opus 4.6",                  "anthropic"),
    "Claude Opus 4.7":         (None,                                 "Claude Opus 4.7",                  "anthropic"),
    "Claude Opus 4.8":         (None,                                 "Claude Opus 4.8",                  "anthropic"),
    # METR's Mythos Preview result is the Feb/Mar early checkpoint; the AECI
    # row describes the April 7 launch version, so no METR key here.
    "Claude Mythos Preview":   (None,                                 None,                               "anthropic"),
    # Mythos 5 and Fable 5 share an underlying model but are different
    # deployment variants: the system card's AECI point is labelled Mythos 5,
    # while Epoch measured the GA Fable 5. Kept as separate rows so the
    # cross-variant pair never enters the ECI->AECI fit.
    "Claude Mythos 5":         (None,                                 None,                               "anthropic"),
    "Claude Fable 5":          (None,                                 "Claude Fable 5",                   "anthropic"),
    # Opus 5 has no METR run, but now carries BOTH indices as measured values —
    # the Jul 24 system card's AECI and Epoch's published ECI — so unlike the
    # other prediction-only rows it joins the ECI<->AECI fit basis.
    "Claude Opus 5":           (None,                                 "Claude Opus 5",                    "anthropic"),
    # Mythos 5.1 / Fable 5.1 (Sep 1 2026): the same split as Mythos 5 / Fable 5
    # — the system card's AECI point is Mythos 5.1, Epoch scored the GA Fable 5.1.
    "Claude Mythos 5.1":       (None,                                 None,                               "anthropic"),
    "Claude Fable 5.1":        (None,                                 "Claude Fable 5.1",                 "anthropic"),
    # Opus 5.5 (Sep 22 2026): both indices measured (its own card's AECI and
    # Epoch's ECI), so like Opus 5 it joins the ECI<->AECI fit basis.
    "Claude Opus 5.5":         (None,                                 "Claude Opus 5.5",                  "anthropic"),
    # Mythos 5.2 / Fable 5.2 (Nov 9 2026): the same split again. The card's
    # AECI point is Mythos 5.2; Fable 5.2 waits for Epoch's ECI and appears
    # automatically once eci_scores.csv carries a "Claude Fable 5.2" row
    # (a row with no index and no METR run is skipped everywhere).
    "Claude Mythos 5.2":       (None,                                 None,                               "anthropic"),
    "Claude Fable 5.2":        (None,                                 "Claude Fable 5.2",                 "anthropic"),
    # Opus 5.6 (Dec 21 2026): AECI from its own card (it was "Model 6" in the
    # risk update). Epoch hadn't scored it at release; once eci_scores.csv has
    # the row it joins the ECI<->AECI fit basis like Opus 5 and 5.5.
    "Claude Opus 5.6":         (None,                                 "Claude Opus 5.6",                  "anthropic"),
    # DELIBERATE EXCEPTION (owner's call, Dec 11 2026; see NOTES.md): the one
    # unreleased internal model on the chart. Every other internal model in
    # the same figure (Models 2 early, 2, 4, 5, 6) stays out. Its AECI is
    # measured, so it routes through the AECI fit and sets the AECI frontier.
    "Model 7 (unreleased)":    (None,                                 None,                               "anthropic"),
    "GPT-4":                   ("gpt_4",                              "GPT-4 (Mar 2023)",                 "openai"),
    "GPT-4 Turbo":             ("gpt_4_turbo_inspect",                "GPT-4 Turbo (Apr 2024)",           "openai"),
    "GPT-4o":                  ("gpt_4o_inspect",                     "GPT-4o (May 2024)",                "openai"),
    "o1-preview":              ("o1_preview",                         "o1-preview",                       "openai"),
    "o1":                      ("o1_inspect",                         "o1",                               "openai"),
    "o3":                      ("o3_inspect",                         "o3",                               "openai"),
    "GPT-5":                   ("gpt_5_2025_08_07_inspect",           "GPT-5",                            "openai"),
    "GPT-5.2":                 ("gpt_5_2",                            "GPT-5.2",                          "openai"),
    # Epoch dropped GPT-5.3 Codex from its Nov 2026 file (like Codex Max
    # before it), so it is now "estimated from TH" and leaves the ECI fits.
    # The key stays so it comes back automatically if Epoch restores it.
    "GPT-5.3 Codex":           ("gpt_5_3_codex",                      "GPT-5.3 Codex",                    "openai"),
    "GPT-5.4":                 ("gpt_5_4",                            "GPT-5.4",                          "openai"),
    "GPT-5.5":                 (None,                                 "GPT-5.5",                          "openai"),
    "GPT-5.6 Sol":             (None,                                 "GPT-5.6 Sol",                      "openai"),
    # GPT-6 Astra: the GPT-6 flagship (Sol/Luna are the cheaper tiers). ECI only;
    # no METR run, so it routes through the openai lab-adjusted ECI fit.
    "GPT-6 Astra":             (None,                                 "GPT-6 Astra",                      "openai"),
    # GPT-6.1 Sol: top-scoring model of the GPT-6.1 release (Terra is the
    # lower tier), so it is the generation's flagship by the same rule.
    "GPT-6.1 Sol":             (None,                                 "GPT-6.1 Sol",                      "openai"),
    # GPT-6.2 Astra (Nov 17; Sol is the lower tier) and GPT-6.3 Astra (Dec 11):
    # added on the owner's say-so (Dec 17). ECI only; openai lab-adjusted fit.
    "GPT-6.2 Astra":           (None,                                 "GPT-6.2 Astra",                    "openai"),
    "GPT-6.3 Astra":           (None,                                 "GPT-6.3 Astra",                    "openai"),
    # GPT-Ada (Dec 21, limited access): added on release day at the owner's
    # request, ahead of the usual 3-day wait, so it carries an ECI_NOTE.
    "GPT-Ada":                 (None,                                 "GPT-Ada",                          "openai"),
    "Gemini 3 Pro":            ("gemini_3_pro",                       "Gemini 3 Pro",                     "google"),
    "Gemini 3.1 Pro":          ("gemini_3_1_pro",                     "Gemini 3.1 Pro",                   "google"),
    # Google's next flagship (limited access Sep 30, API Oct 13). No METR run;
    # routes through the google lab-adjusted ECI fit.
    "Gemini 4 Argon":          (None,                                 "Gemini 4 Argon",                   "google"),
    # Gemini 4 Carbon (Nov 10; out of scope while Epoch listed it unreleased)
    # and Gemini 4 Neon (Nov 18): added on the owner's say-so (Dec 17). ECI
    # only; google lab-adjusted fit.
    "Gemini 4 Carbon":         (None,                                 "Gemini 4 Carbon",                  "google"),
    "Gemini 4 Neon":           (None,                                 "Gemini 4 Neon",                    "google"),
    # Gemini Helium (Dec 18; the cheaper, high-volume line that succeeds Gemini 4
    # Hydrogen): sole model of its release, added by the weekly-run rule.
    "Gemini Helium":           (None,                                 "Gemini Helium",                    "google"),
    # Open-weights reference models (open-vs-closed gap): public ECI only, no
    # METR run and no AECI, so they never enter any fit. Their labs have no
    # METR data either, so predictions fall back to the pooled ECI fit.
    "DeepSeek-R1":             (None,                                 "DeepSeek-R1",                      "deepseek"),
    "GLM-5.2":                 (None,                                 "GLM-5.2",                          "zai"),
    # Kimi K3 is Moonshot's first API-access-only frontier model (K2.x were all
    # open weights), so it is NOT an open-weights reference point. Same routing
    # as those, though: no METR-tested Moonshot model, hence the pooled ECI fit.
    "Kimi K3":                 (None,                                 "Kimi K3",                          "moonshot"),
    # Kimi K3.1 Pro: top-ECI model of Moonshot's next release (same rule as
    # GPT-6.1 Sol / Gemini 4 Argon); pooled ECI fit, like K3.
    "Kimi K3.1 Pro":           (None,                                 "Kimi K3.1 Pro",                    "moonshot"),
    # Chart models with a METR result but no published index: their ECI/AECI
    # are estimated from the p50 horizon (inverted ECI fit) for display only
    # and never enter any fit.
    "GPT-4 1106":              ("gpt_4_1106_inspect",                 None,                               "openai"),
    "GPT-5.1 Codex Max":       ("gpt_5_1_codex_max_inspect",          None,                               "openai"),
    "Mythos Preview (Early)":  ("claude_mythos_preview_early_inspect",None,                               "anthropic"),
}

# Keep in sync with gen_model_data.DATE_OVERRIDES: the chart plots the early
# checkpoint at its system-card internal-availability date.
IDX_DATE_OVERRIDES = {"Mythos Preview (Early)": "2026-02-24"}


# Sensitivity-analysis inputs (see Barry's Apr 30 post). GPT-3.5's ECI comes
# from Epoch's back-extension of the index; it is blank in the main CSV.
REWARD_HACKED = ("GPT-5.3 Codex", "GPT-5.4")
GPT35 = {"name": "GPT-3.5 Instruct", "metr_key": "gpt_3_5_turbo_instruct",
         "eci": 119.0, "lab": "openai"}

# Models without a METR run that get plotted in index.html as predictions.
# Release dates from Epoch's CSV / system cards (Mythos Preview = the April 7
# launch version, not METR's early checkpoint).
PREDICTED_DATES = {
    "Claude Sonnet 4.5":     "2025-09-29",
    "Claude Opus 4.7":       "2026-04-16",
    "Claude Opus 4.8":       "2026-05-28",
    "Claude Mythos Preview": "2026-04-07",
    "Claude Mythos 5":       "2026-06-09",
    "Claude Fable 5":        "2026-06-09",
    # Epoch dates Opus 5 to the same day as its system card.
    "Claude Opus 5":         "2026-07-24",
    # System-card / GA date. The card's AECI chart plots the dot ~Aug 7 (the
    # evaluated snapshot, presumably); the release-date convention wins here.
    "Claude Mythos 5.1":     "2026-09-01",
    "Claude Fable 5.1":      "2026-09-01",
    "Claude Opus 5.5":       "2026-09-22",
    # System-card date (the card's chart plots the internal-release date,
    # ~Oct 1, as it did for the earlier models).
    "Claude Mythos 5.2":     "2026-11-09",
    "Claude Opus 5.6":       "2026-12-21",
    "Claude Fable 5.2":      "2026-11-09",
    # Internal date Nov 10 2026 (RSI paper Fig. 1; risk update agrees) + a 45-day
    # release delay (owner's choice, Dec 14). For reference, the Mythos-class
    # delays in that figure: Preview 6 d, Mythos 5 9 d, 5.1 26 d, 5.2 49 d
    # (mean 22.5 d, which gave the earlier Dec 3 date).
    "Model 7 (unreleased)":  "2026-12-25",
    "GPT-5.5":               "2026-04-23",
    "GPT-5.6 Sol":           "2026-07-09",
    # Announced (and dated by Epoch) Sep 3; public/API release was Sep 4.
    "GPT-6 Astra":           "2026-09-03",
    "GPT-6.1 Sol":           "2026-09-29",
    "GPT-6.2 Astra":         "2026-11-17",
    "GPT-6.3 Astra":         "2026-12-11",
    "GPT-Ada":               "2026-12-21",
    # Epoch re-dated Argon from Sep 30 (limited access) to Oct 13 (API access)
    # in its Dec 2026 file; the chart follows Epoch's date.
    "Gemini 4 Argon":        "2026-10-13",
    "Gemini 4 Carbon":       "2026-11-10",
    "Gemini 4 Neon":         "2026-11-18",
    "Gemini Helium":         "2026-12-18",
    "DeepSeek-R1":           "2025-01-20",
    "GLM-5.2":               "2026-06-16",
    "Kimi K3":               "2026-07-16",
    "Kimi K3.1 Pro":         "2026-10-23",
}
HTML = os.path.join(HERE, "..", "index.html")

# How the tooltip labels a model's plotted date when the AECI vintage also
# gives an internal ("developed") date. Default "released"; None = the plotted
# date IS the internal date (no public release to show).
RELEASE_NOTE = {
    "Model 7 (unreleased)":   "predicted, 45-day delay",
    "Mythos Preview (Early)": None,
}

# Tooltip tag for a measured ECI that isn't settled yet. Display only: the
# score is used like any other. Remove the entry once Epoch's coverage is
# in line with its peers'.
ECI_NOTE = {
    "GPT-Ada": "provisional: 11 benchmarks",
    "Claude Opus 5.6": "provisional: 11 benchmarks",
    "Gemini Helium": "provisional: 12 benchmarks",
}

# analysis name -> index.html display name, where they differ (so score-mode
# dots share labels/offsets with the time-horizon chart). Default is the
# analysis name minus its "Claude " prefix.
CHART_NAMES = {
    "Claude 3 Opus":           "3 Opus",
    "Claude 3.5 Sonnet":       "Claude 3.5 Sonnet",
    "Claude 3.5 Sonnet (new)": "Claude 3.5S v2",
    "Claude 3.7 Sonnet":       "Claude 3.7",
    "Claude Opus 4":           "Opus 4",
    "Claude Opus 4.1":         "Opus 4.1",
}


def load_metr(path=METR_YAML):
    """yaml_key -> (p50_minutes, p80_minutes, release_date) point estimates."""
    text = open(path, encoding="utf-8").read()
    out = {}
    for block in re.split(r"\n  (?=[a-z0-9_]+:)", text.split("\nresults:\n", 1)[1]):
        key = re.match(r"([a-z0-9_]+):", block.strip())
        if not key:
            continue
        vals = []
        for sec in ("p50_horizon_length", "p80_horizon_length"):
            m = re.search(sec + r":.*?estimate:\s*([\d.]+)", block, re.S)
            vals.append(float(m.group(1)) if m else None)
        d = re.search(r"release_date:\s*([\d-]+)", block)
        out[key.group(1)] = (*vals, d.group(1) if d else None)
    return out


def load_eci(path=ECI_CSV):
    """Epoch model name -> ECI score. Epoch's eci_scores.csv has one row per
    model (reasoning-effort variants already folded into the model)."""
    return {r["Model"]: float(r["eci"])
            for r in csv.DictReader(open(path, encoding="utf-8")) if r["eci"]}


def loglin_fit(x, y_minutes):
    """OLS ln(TH) = a + b*x. Returns predict(x)->minutes plus fit stats."""
    res = stats.linregress(np.asarray(x), np.log(y_minutes))
    return {"predict": lambda v: np.exp(res.intercept + res.slope * v),
            "slope": res.slope, "intercept": res.intercept,
            "r2": res.rvalue ** 2, "n": len(x),
            "doubling": np.log(2) / res.slope}


def ancova_fit(x, y_minutes, labs):
    """ln(TH) = a_lab + b*x: common slope, one intercept per lab."""
    labs_u = sorted(set(labs))
    y = np.log(y_minutes)
    X = np.column_stack([np.asarray(x, float)] +
                        [[1.0 if l == lu else 0.0 for l in labs] for lu in labs_u])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    slope, intercepts = beta[0], dict(zip(labs_u, beta[1:]))
    resid = y - X @ beta
    r2 = 1 - resid @ resid / ((y - y.mean()) @ (y - y.mean()))
    return {"predict": lambda v, lab: np.exp(intercepts[lab] + slope * v),
            "slope": slope, "intercepts": intercepts, "r2": r2, "n": len(y),
            "doubling": np.log(2) / slope}


def lin_fit(x, y):
    res = stats.linregress(np.asarray(x), np.asarray(y))
    return {"predict": lambda v: res.intercept + res.slope * v,
            "invert": lambda v: (v - res.intercept) / res.slope,
            "slope": res.slope, "intercept": res.intercept,
            "r2": res.rvalue ** 2, "n": len(x)}


def load_aeci(path=AECI_CSV):
    """display name -> (AECI point estimate, ci_low, ci_high). The CI is None
    when the vintage publishes none (the chart then draws no whisker)."""
    opt = lambda v: float(v) if v else None
    return {r["model"]: (float(r["aeci"]), opt(r["aeci_ci_low"]), opt(r["aeci_ci_high"]))
            for r in csv.DictReader(open(path, encoding="utf-8"))}


def load_dev_dates(path=AECI_CSV):
    """display name -> internal ("developed") date from the AECI vintage, where given."""
    return {r["model"]: r["internal_date"]
            for r in csv.DictReader(open(path, encoding="utf-8")) if r.get("internal_date")}


def archived_vintages(path=AECI_ARCHIVE):
    """[(file stem, {model: aeci}, {model: internal_date})], oldest first."""
    out = []
    for fn in sorted(f for f in os.listdir(path) if f.endswith(".csv")):
        rows = list(csv.DictReader(open(os.path.join(path, fn), encoding="utf-8")))
        out.append((fn[:-4], {r["model"]: float(r["aeci"]) for r in rows},
                    {r["model"]: r["internal_date"] for r in rows if r.get("internal_date")}))
    return out


def converted_aeci(current=None, names=None):
    """One rule for Claude models missing from the current AECI vintage: take
    the newest archived vintage that has the model, fit current = a + b*old by
    OLS over every model in both, and apply it. Returns
    {model: {aeci, old, vintage, a, b, n, dev}}. Display/prediction only -
    converted scores enter no fit (see NOTES.md)."""
    current = current if current is not None else {k: v[0] for k, v in load_aeci().items()}
    names = names if names is not None else [n for n, v in MODELS.items() if v[2] == "anthropic"]
    vintages = archived_vintages()
    out = {}
    for name in names:
        if name in current:
            continue
        for stem, old, dev in reversed(vintages):
            if name not in old:
                continue
            shared = [m for m in old if m in current]
            b, a = np.polyfit([old[m] for m in shared], [current[m] for m in shared], 1)
            out[name] = {"aeci": round(a + b * old[name], 2), "old": old[name],
                         "vintage": stem, "a": a, "b": b, "n": len(shared),
                         "dev": dev.get(name)}
            break
    return out


def dev_rows():
    """Chart name -> {dev, rel} for the tooltip's "(developed), (released)" line.
    Converted models keep the internal date from the vintage their score came from."""
    out = {}
    dates = load_dev_dates()
    for name, c in converted_aeci().items():
        if c["dev"]:
            dates[name] = c["dev"]
    for name, d in dates.items():
        chart = CHART_NAMES.get(name, name.replace("Claude ", ""))
        out[chart] = {"dev": d, "rel": RELEASE_NOTE.get(name, "released")}
    return dict(sorted(out.items(), key=lambda kv: kv[1]["dev"]))


def assemble(with_gpt35=False):
    metr, eci, aeci = load_metr(), load_eci(), load_aeci()
    conv = converted_aeci({k: v[0] for k, v in aeci.items()})
    rows = []
    for name, (mkey, ekey, lab) in MODELS.items():
        p50, p80, date = metr.get(mkey, (None, None, None)) if mkey else (None,) * 3
        a = aeci.get(name)
        rows.append({"name": name, "p50": p50, "p80": p80, "lab": lab,
                     "date": date or PREDICTED_DATES.get(name),
                     "eci": eci.get(ekey) if ekey else None,
                     "aeci": a[0] if a else None,
                     "aeciLo": a[1] if a else None, "aeciHi": a[2] if a else None,
                     "aeciConv": conv.get(name)})
    if with_gpt35:
        p50, p80, date = metr[GPT35["metr_key"]]
        rows.insert(0, {"name": GPT35["name"], "p50": p50, "p80": p80,
                        "lab": GPT35["lab"], "date": date,
                        "eci": GPT35["eci"], "aeci": None})
    return rows, eci


def build_fits(rows, drop=()):
    """drop: model names excluded from the ECI fits (the AECI fit is Barry's
    Claude-only regression and is never affected by the switches)."""
    fits = {}
    for m in ("p50", "p80"):
        a = [(r["aeci"], r[m]) for r in rows if r["aeci"] and r[m]]
        e = [(r["eci"], r[m], r["lab"]) for r in rows
             if r["eci"] and r[m] and r["name"] not in drop]
        fits[f"aeci_{m}"] = loglin_fit(*zip(*a))
        fits[f"eci_{m}"] = loglin_fit(*[[t[i] for t in e] for i in (0, 1)])
        fits[f"eci_{m}_lab"] = ancova_fit(*zip(*e))
    pairs = [(r["eci"], r["aeci"]) for r in rows if r["eci"] and r["aeci"]]
    fits["eci_aeci"] = lin_fit(*zip(*pairs))
    return fits


def predicted_rows(rows, fits):
    """Chart rows for models in PREDICTED_DATES (no METR result). Anthropic
    models go through the AECI fit (using the implied AECI when only a public
    ECI exists, e.g. Fable 5); other labs use the lab-adjusted ECI fit, since
    the AECI regression is Claude-only. `basis` records the route.
    Values in minutes, matching M_RAW in index.html."""
    out = []
    for r in rows:
        if r["p50"] is not None or r["name"] not in PREDICTED_DATES:
            continue
        if r["lab"] != "anthropic" and r["eci"] is not None:
            if r["lab"] in fits["eci_p50_lab"]["intercepts"]:
                p50 = fits["eci_p50_lab"]["predict"](r["eci"], r["lab"])
                p80 = fits["eci_p80_lab"]["predict"](r["eci"], r["lab"])
                basis = f"ECI {r['eci']} ({r['lab']} lab-adjusted ECI fit)"
            else:
                # Lab has no METR-tested model, so no ANCOVA intercept exists;
                # the pooled cross-lab fit is the only available route.
                p50 = fits["eci_p50"]["predict"](r["eci"])
                p80 = fits["eci_p80"]["predict"](r["eci"])
                basis = f"ECI {r['eci']} (pooled ECI fit; no {r['lab']} METR data)"
        elif r["aeci"] is not None:
            aeci, basis = r["aeci"], f"AECI {r['aeci']}"
            p50 = fits["aeci_p50"]["predict"](aeci)
            p80 = fits["aeci_p80"]["predict"](aeci)
        elif r.get("aeciConv"):
            c = r["aeciConv"]
            aeci = c["aeci"]
            basis = f"AECI {aeci} (converted from older AECI {c['old']})"
            p50 = fits["aeci_p50"]["predict"](aeci)
            p80 = fits["aeci_p80"]["predict"](aeci)
        elif r["eci"] is not None:
            aeci = fits["eci_aeci"]["predict"](r["eci"])
            basis = f"ECI {r['eci']} (implied AECI {aeci:.1f})"
            p50 = fits["aeci_p50"]["predict"](aeci)
            p80 = fits["aeci_p80"]["predict"](aeci)
        else:
            continue
        out.append({"n": r["name"].replace("Claude ", ""),
                    "d": PREDICTED_DATES[r["name"]], "basis": basis,
                    "p": p50, "p80": p80, "l": r["lab"]})
    out.sort(key=lambda r: (r["d"], r["n"]))
    return out


def idx_rows(rows, fits):
    """Score-mode chart rows: every model with at least one index gets both,
    the missing one imputed through the ECI<->AECI fit and flagged. Models
    with only a METR result get both indices estimated from the p50 horizon
    (display only - excluded from every fit)."""
    f = fits["eci_aeci"]
    out = []
    for r in rows:
        if r["date"] is None:
            continue
        eci, aeci = r["eci"], r["aeci"]
        eci_imp = aeci_imp = est = conv = False
        if aeci is None and r.get("aeciConv"):
            # Converted from an older vintage: drawn and tagged like a derived
            # score (never sets the frontier), labelled as a conversion.
            aeci, aeci_imp, conv = r["aeciConv"]["aeci"], True, True
        if eci is None and aeci is None:
            if r["p50"] is None:
                continue
            # Invert the lab-appropriate fit (mirroring the prediction routes):
            # the pooled fit would inflate Claude scores, since Anthropic
            # models sit above the cross-lab TH-per-point line.
            if r["lab"] == "anthropic":
                a = fits["aeci_p50"]
                aeci = round((np.log(r["p50"]) - a["intercept"]) / a["slope"], 2)
                eci = round(f["invert"](aeci), 2)
            else:
                th = fits["eci_p50_lab"]
                eci = round((np.log(r["p50"]) - th["intercepts"][r["lab"]]) / th["slope"], 2)
                aeci = round(f["predict"](eci), 2)
            est = True
        elif eci is None:
            eci, eci_imp = round(f["invert"](aeci), 2), True
        elif aeci is None:
            aeci, aeci_imp = round(f["predict"](eci), 2), True
        name = CHART_NAMES.get(r["name"], r["name"].replace("Claude ", ""))
        out.append({"n": name, "d": IDX_DATE_OVERRIDES.get(name, r["date"]),
                    "eci": eci, "aeci": aeci,
                    "eciImp": eci_imp, "aeciImp": aeci_imp,
                    "eciEst": est, "aeciEst": est, "aeciConv": conv,
                    "eciNote": ECI_NOTE.get(r["name"], ""),
                    "aeciLo": None if (aeci_imp or est) else r["aeciLo"],
                    "aeciHi": None if (aeci_imp or est) else r["aeciHi"],
                    "p50": r["p50"], "p80": r["p80"], "l": r["lab"]})
    out.sort(key=lambda r: (r["d"], r["n"]))
    return out


def emit_js(preds, idx, fits, dev):
    lines = ["// Conversion-fit constants (same fits as this script's report):",
             "// ln(TH_minutes) = a + b*score for the TH fits; AECI = a + b*ECI for eciAeci.",
             "const FITS = {"]
    for js, key in [("eciP50", "eci_p50"), ("eciP80", "eci_p80"),
                    ("aeciP50", "aeci_p50"), ("aeciP80", "aeci_p80"),
                    ("eciAeci", "eci_aeci")]:
        f = fits[key]
        lines.append(f'  {js + ":":9} {{ a: {f["intercept"]:.4f}, b: {f["slope"]:.6f} }},')
    for js, key in [("eciP50Lab", "eci_p50_lab"), ("eciP80Lab", "eci_p80_lab")]:
        f = fits[key]
        ints = ", ".join(f"{lab}: {v:.4f}" for lab, v in sorted(f["intercepts"].items()))
        lines.append(f'  {js + ":":9} {{ b: {f["slope"]:.6f}, {ints} }},')
    lines.append("};")
    lines.append("const PRED_RAW = [")
    for r in preds:
        lines.append(f'  {{ n: {chr(34) + r["n"] + chr(34) + ",":18} d: "{r["d"]}", '
                     f'basis: "{r["basis"]}", p: {r["p"]:.6f}, p80: {r["p80"]:.6f}, '
                     f'l: "{r["l"]}" }},')
    lines.append("];")
    lines.append("const IDX_RAW = [")
    for r in idx:
        flags = "".join(f", {k}: true" for k in ("eciImp", "aeciImp", "eciEst", "aeciEst", "aeciConv") if r[k])
        if r["eciNote"]:
            flags += f', eciNote: "{r["eciNote"]}"'
        ci = (f', aeciLo: {r["aeciLo"]}, aeciHi: {r["aeciHi"]}'
              if r["aeciLo"] is not None else "")
        th = (f', p50: {r["p50"]}, p80: {r["p80"]}' if r["p50"] is not None else "")
        lines.append(f'  {{ n: {chr(34) + r["n"] + chr(34) + ",":22} d: "{r["d"]}", '
                     f'eci: {r["eci"]}, aeci: {r["aeci"]}{flags}{ci}{th}, l: "{r["l"]}" }},')
    lines.append("];")
    lines.append("// Internal (\"developed\") dates from the AECI vintage, for the tooltip.")
    lines.append("const DEV_DATES = {")
    for n, v in dev.items():
        rel = "null" if v["rel"] is None else f'"{v["rel"]}"'
        lines.append(f'  {chr(34) + n + chr(34) + ":":24} {{ dev: "{v["dev"]}", rel: {rel} }},')
    lines.append("};")
    return "\n".join(lines)


def check_html(preds, idx, fits, dev):
    html = open(HTML, encoding="utf-8").read()
    ok = True

    def compare(name, want, got):
        nonlocal ok
        for w, g in zip(want, got):
            if (w != g) if isinstance(w, str) else abs(w - g) > 1e-4 * max(1, abs(w)):
                print(f"[DIFF] {name}: {w} != {g}")
                ok = False

    for js, key in [("eciP50", "eci_p50"), ("eciP80", "eci_p80"),
                    ("aeciP50", "aeci_p50"), ("aeciP80", "aeci_p80"),
                    ("eciAeci", "eci_aeci")]:
        m = re.search(js + r':\s*\{ a: (-?[\d.]+), b: (-?[\d.]+) \}', html)
        if not m:
            print(f"[MISSING fit] {js}")
            ok = False
            continue
        compare(js, [round(fits[key]["intercept"], 4), round(fits[key]["slope"], 6)],
                [float(m.group(1)), float(m.group(2))])
    for js, key in [("eciP50Lab", "eci_p50_lab"), ("eciP80Lab", "eci_p80_lab")]:
        m = re.search(js + r':\s*\{ b: (-?[\d.]+), anthropic: (-?[\d.]+), '
                      r'google: (-?[\d.]+), openai: (-?[\d.]+) \}', html)
        if not m:
            print(f"[MISSING fit] {js}")
            ok = False
            continue
        f = fits[key]
        compare(js, [round(f["slope"], 6)] +
                    [round(f["intercepts"][lab], 4) for lab in ("anthropic", "google", "openai")],
                list(map(float, m.groups())))

    for r in preds:
        m = re.search(r'n:\s*"' + re.escape(r["n"]) + r'",\s*d:\s*"([\d-]+)",\s*'
                      r'basis:\s*"([^"]*)",\s*p:\s*([\d.]+),\s*p80:\s*([\d.]+)', html)
        if not m:
            print(f"[MISSING pred] {r['n']}")
            ok = False
            continue
        compare(r["n"], [r["d"], r["basis"], r["p"], r["p80"]],
                [m.group(1), m.group(2), *map(float, m.groups()[2:])])
    for r in idx:
        m = re.search(r'n:\s*"' + re.escape(r["n"]) + r'",\s*d:\s*"([\d-]+)",\s*'
                      r'eci:\s*([\d.]+),\s*aeci:\s*([\d.]+)'
                      r'(,\s*eciImp:\s*true)?(,\s*aeciImp:\s*true)?'
                      r'(,\s*eciEst:\s*true)?(,\s*aeciEst:\s*true)?(,\s*aeciConv:\s*true)?'
                      r'(?:,\s*eciNote:\s*"([^"]*)")?'
                      r'(?:,\s*aeciLo:\s*([\d.]+),\s*aeciHi:\s*([\d.]+))?'
                      r'(?:,\s*p50:\s*([\d.]+),\s*p80:\s*([\d.]+))?', html)
        if not m:
            print(f"[MISSING idx] {r['n']}")
            ok = False
            continue
        compare(r["n"], [r["d"], r["eci"], r["aeci"], r["eciImp"], r["aeciImp"],
                         r["eciEst"], r["aeciEst"], r["aeciConv"], r["eciNote"],
                         r["aeciLo"] or 0.0, r["aeciHi"] or 0.0,
                         r["p50"] or 0.0, r["p80"] or 0.0],
                [m.group(1), float(m.group(2)), float(m.group(3)),
                 bool(m.group(4)), bool(m.group(5)),
                 bool(m.group(6)), bool(m.group(7)), bool(m.group(8)),
                 m.group(9) or "",
                 float(m.group(10) or 0), float(m.group(11) or 0),
                 float(m.group(12) or 0), float(m.group(13) or 0)])
    m = re.search(r"const DEV_DATES = \{(.*?)\n\};", html, re.S)
    got = {} if not m else {
        g[0]: {"dev": g[1], "rel": None if g[2] == "null" else g[2].strip('"')}
        for g in re.findall(r'"([^"]+)":\s*\{ dev: "([\d-]+)", rel: (null|"[^"]*") \}', m.group(1))}
    if got != dev:
        for n in sorted(set(dev) | set(got)):
            if dev.get(n) != got.get(n):
                print(f"[DIFF] DEV_DATES {n}: {dev.get(n)} != {got.get(n)}")
        ok = False
    print("OK: index.html PRED_RAW+IDX_RAW+DEV_DATES match fits" if ok else "*** MISMATCH ***")
    return ok


def hours(minutes):
    return minutes / 60


def fmt_th(minutes):
    return f"{minutes:8.1f} min = {hours(minutes):7.2f} h"


def report(rows, fits, eci_all):
    print("=== Fitted relationships ===")
    for k, label in [("aeci_p50", "AECI -> p50 TH"), ("aeci_p80", "AECI -> p80 TH"),
                     ("eci_p50", "ECI  -> p50 TH"), ("eci_p80", "ECI  -> p80 TH")]:
        f = fits[k]
        print(f"{label}: ln(TH_min) = {f['intercept']:+.3f} {f['slope']:+.4f}*x   "
              f"R^2={f['r2']:.3f}  n={f['n']}  (TH doubles per {f['doubling']:.2f} pts)")
    for m in ("p50", "p80"):
        f = fits[f"eci_{m}_lab"]
        ints = "  ".join(f"{lab}={v:+.3f}" for lab, v in f["intercepts"].items())
        print(f"ECI  -> {m} TH, lab-adjusted: slope {f['slope']:+.4f}, intercepts {ints}   "
              f"R^2={f['r2']:.3f}  n={f['n']}")
    f = fits["eci_aeci"]
    print(f"ECI  -> AECI:  AECI = {f['intercept']:+.2f} {f['slope']:+.4f}*ECI   "
          f"R^2={f['r2']:.3f}  n={f['n']}")

    print("\n=== Per-model table (measured vs fitted, hours) ===")
    hdr = f"{'model':24s} {'ECI':>7s} {'AECI':>6s} | {'p50 meas':>9s} {'viaECI':>7s} {'viaAECI':>8s} | {'p80 meas':>9s} {'viaECI':>7s} {'viaAECI':>8s}"
    print(hdr)
    for r in rows:
        def cell(v, f=None, x=None):
            if f and x:
                return f"{hours(f['predict'](x)):7.1f}"
            return f"{hours(v):9.1f}" if v else " " * (9 if f is None else 7)
        p50e = cell(None, fits["eci_p50"], r["eci"]) if r["eci"] else "       "
        p50a = cell(None, fits["aeci_p50"], r["aeci"]) if r["aeci"] else "        "
        p80e = cell(None, fits["eci_p80"], r["eci"]) if r["eci"] else "       "
        p80a = cell(None, fits["aeci_p80"], r["aeci"]) if r["aeci"] else "        "
        if p50a.strip():
            p50a = f"{p50a:>8s}"
        if p80a.strip():
            p80a = f"{p80a:>8s}"
        eci_s = f"{r['eci']:7.2f}" if r["eci"] else " " * 7
        aeci_s = f"{r['aeci']:6.1f}" if r["aeci"] else " " * 6
        print(f"{r['name']:24s} {eci_s} {aeci_s} | "
              f"{cell(r['p50'])} {p50e} {p50a:>8s} | {cell(r['p80'])} {p80e} {p80a:>8s}")

    print("\n=== Cross-index imputation (models with only one index) ===")
    f = fits["eci_aeci"]
    for r in rows:
        if r["lab"] != "anthropic" or (r["eci"] is None) == (r["aeci"] is None):
            continue
        if r["aeci"] is not None:
            print(f"{r['name']:24s} AECI {r['aeci']:6.1f} -> implied public ECI {f['invert'](r['aeci']):6.2f}")
        else:
            print(f"{r['name']:24s} ECI  {r['eci']:6.2f} -> implied AECI {f['predict'](r['eci']):6.1f}")
    print("\n=== Converted from older AECI vintages (display/prediction only) ===")
    for r in rows:
        c = r.get("aeciConv")
        if c:
            print(f"{r['name']:24s} AECI {c['old']} ({c['vintage']}) -> {c['aeci']:.2f}   "
                  f"[current = {c['a']:+.2f} + {c['b']:.4f}*old, n={c['n']}]")
    print("\nBarry's Jun 20 post predictions (Mythos 5: p50 61.3 h, p80 8.2 h) were"
          " made on the Fable 5 card's AECI vintage; the current file is the"
          " Dec 2026 risk-update vintage, so they no longer reproduce exactly (see NOTES.md).")


def convert(fits, eci=None, aeci=None, lab=None):
    if eci is not None and aeci is None:
        aeci = fits["eci_aeci"]["predict"](eci)
        print(f"ECI {eci:.2f} -> implied AECI {aeci:.1f}")
    elif aeci is not None and eci is None:
        eci = fits["eci_aeci"]["invert"](aeci)
        print(f"AECI {aeci:.1f} -> implied ECI {eci:.2f}")
    for m in ("p50", "p80"):
        via_e = fits[f"eci_{m}"]["predict"](eci)
        via_a = fits[f"aeci_{m}"]["predict"](aeci)
        print(f"  {m} horizon: via ECI fit {fmt_th(via_e)}   |   via AECI fit {fmt_th(via_a)}")
        if lab:
            via_l = fits[f"eci_{m}_lab"]["predict"](eci, lab)
            print(f"  {m} horizon, lab-adjusted ({lab}): {fmt_th(via_l)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--eci", type=float, help="public Epoch ECI of a model")
    ap.add_argument("--aeci", type=float, help="Anthropic internal ECI of a model")
    ap.add_argument("--lab", choices=["anthropic", "openai", "google"],
                    help="also show the lab-adjusted ECI fit for this lab")
    ap.add_argument("--drop-reward-hacked", action="store_true",
                    help="exclude GPT-5.3 Codex / GPT-5.4 from the ECI fits")
    ap.add_argument("--with-gpt35", action="store_true",
                    help="add GPT-3.5 Instruct at ECI 119 to the ECI fits")
    ap.add_argument("--emit-js", action="store_true",
                    help="print PRED_RAW array for index.html")
    ap.add_argument("--check-html", action="store_true",
                    help="verify index.html PRED_RAW matches the fits")
    args = ap.parse_args()

    rows, eci_all = assemble(with_gpt35=args.with_gpt35)
    drop = REWARD_HACKED if args.drop_reward_hacked else ()
    fits = build_fits(rows, drop=drop)
    if args.emit_js or args.check_html:
        # Generated arrays never depend on sensitivity flags: default fits,
        # GPT-3.5 always present in the index rows (it has a chart dot).
        base_rows, _ = assemble()
        base_fits = build_fits(base_rows)
        preds = predicted_rows(base_rows, base_fits)
        idx = idx_rows(assemble(with_gpt35=True)[0], base_fits)
        if args.emit_js:
            print(emit_js(preds, idx, base_fits, dev_rows()))
        if args.check_html:
            sys.exit(0 if check_html(preds, idx, base_fits, dev_rows()) else 1)
    elif args.eci is not None or args.aeci is not None:
        convert(fits, args.eci, args.aeci, args.lab)
    else:
        if drop:
            print(f"[sensitivity] ECI fits exclude: {', '.join(drop)}")
        if args.with_gpt35:
            print(f"[sensitivity] ECI fits include {GPT35['name']} at ECI {GPT35['eci']}")
        report(rows, fits, eci_all)


if __name__ == "__main__":
    main()
