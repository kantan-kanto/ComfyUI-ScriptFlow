"""Prints the metrics of section 2.4 of the report for every model in data/.

    python analyze.py [MODEL ...]      (jev, clef_flash, qwen35, elephant, nemotron, d1, d1_2b; default: all)
"""

import json
import sys
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parent.parent / "data"
MIDPOINTS = {6: [0.05, 0.20, 0.40, 0.60, 0.80, 0.95], 11: [level / 10 for level in range(11)]}
GROUPS = "KNTUP"


def read(name):
    path = DATA / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


ITEMS = read("items.json")
PAIRS = [pair[0] for pair in ITEMS["pairs"]]
KNOWN = ITEMS["probabilities"]


def load(model):
    """Returns {question: {statement ID: value}}. Level questions become estimates, one entry per order."""
    # The Qwen3.5-9B run with token masses covers all 31 pairs; results_qwen35.json has 26 of them.
    rows = read("results_qwen35_mass.json" if model == "qwen35" else f"results_{model}.json")
    values = {}
    for row in rows:
        if row.get("run", 1) == 1:
            values.setdefault(row["q"], {})[row["id"]] = row["p_yes"]
    if model == "qwen35":
        false = read("results_qwen35_false.json")
        values["F1"] = {row["id"]: row["p_yes"] for row in false["noul"]}
        scores = {"S6": read("results_qwen35_score.json")["score"], "S11": read("results_qwen35_score11.json")["score"]}
        scores["F6"] = false["score"]
    else:
        scores = {}
        for row in read(f"results_{model}_score.json") or []:
            scores.setdefault(row["q"], []).append(row)
    for name, score_rows in scores.items():
        for row in score_rows:
            estimate = float(np.dot(row["p"], MIDPOINTS[len(row["p"])]))
            values.setdefault(f"{name} {row['order']}", {})[row["id"]] = estimate
    return values


def ranks(values):
    values = np.asarray(values)
    return np.array([(values < value).sum() + ((values == value).sum() - 1) / 2 for value in values])


def report(title, values):
    print(f"\n{title}")
    for group in GROUPS:
        pairs = [pair for pair in PAIRS if pair[0] == group and pair + "a" in values]
        if pairs:
            first, second = (np.array([values[pair + side] for pair in pairs]) for side in "ab")
            print(f"  {group}: {first.mean():.3f} / {second.mean():.3f}, pair sum {(first + second).mean():.3f}")
    even = np.array([value for key, value in values.items() if key[0] == "U"])
    print(f"  U: distance from 0.5 {abs(even - 0.5).mean():.3f}, range {even.min():.2f}-{even.max():.2f}")
    if "P1a" in values:
        keys = sorted(KNOWN)
        got, true = [values[key] for key in keys], [KNOWN[key] for key in keys]
        rho = np.corrcoef(ranks(got), ranks(true))[0, 1]
        error = np.abs(np.subtract(got, true)).mean()
        side = sum((value > 0.5) == (known > 0.5) for value, known in zip(got, true))
        print(f"  P: mean error {error:.3f}, rank correlation {rho:+.2f}, right side of 0.5 {side}/10")
        print("     " + ", ".join(f"{key} {KNOWN[key]:.2f}->{values[key]:.2f}" for key in sorted(keys, key=KNOWN.get)))


def with_negation(values):
    other = {"a": "b", "b": "a"}
    return {key: (value + 1 - values[key[:-1] + other[key[-1]]]) / 2 for key, value in values.items()}


def classify(values):
    names = {(True, False): "true", (False, True): "false", (False, False): "unsure", (True, True): "contradiction"}
    for group in GROUPS:
        found = [
            f"{pair}={names[values[pair + 'a'] >= 0.5, values[pair + 'b'] >= 0.5]}"
            for pair in PAIRS
            if pair[0] == group and pair + "a" in values
        ]
        if found:
            print("  " + " ".join(found))


def main():
    for model in sys.argv[1:] or ("jev", "clef_flash", "qwen35", "elephant", "nemotron", "d1", "d1_2b"):
        print(f"\n===== {model}")
        values = load(model)
        for name, answers in values.items():
            report(name, answers)
            if not name.startswith("F"):
                report(f"{name}, with the negated statement", with_negation(answers))
        print("\nQ1, both statements of a pair split at 0.5")
        classify(values["Q1"])
        for true, false in (("Q1", "F1"), ("S6 ascending", "F6 ascending"), ("S6 descending", "F6 descending")):
            if false in values:
                both = {key: (value + 1 - values[false][key]) / 2 for key, value in values[true].items()}
                report(f"{true}, with {false}", both)
        for name in ("S6", "S11", "F6"):
            if f"{name} ascending" in values:
                low, high = values[f"{name} ascending"], values[f"{name} descending"]
                print(f"\n{name}: mean difference between orders {np.mean([abs(low[k] - high[k]) for k in low]):.3f}")


if __name__ == "__main__":
    main()
