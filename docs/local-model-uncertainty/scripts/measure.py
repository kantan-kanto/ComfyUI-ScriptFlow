"""Asks a local GGUF model the questions of the report through this node's own backend, without ComfyUI.

    python measure.py MODEL.gguf OUTPUT_PREFIX [--questions Q1 Q2 F1 S6 S11 F6]

Writes OUTPUT_PREFIX.json (Q1, Q2, F1) and OUTPUT_PREFIX_score.json (S6, S11, F6). Every answer is first appended to
OUTPUT_PREFIX.partial.jsonl, so an interrupted run continues where it stopped. Delete that file to measure again.
llama_cpp must be importable (on Windows, with its DLL folders on PATH).
"""

import argparse
import json
import sys
import time
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
QUESTIONS = ("Q1", "Q2", "F1", "S6", "S11", "F6")
NOUL_FALSE = "Is this statement false?"
SCORE_TRUE = "How likely is this statement to be true?"
SCORE_FALSE = "How likely is this statement to be false?"
RANGES = ["0-10%", "10-30%", "30-50%", "50-70%", "70-90%", "90-100%"]
POINTS = [f"{percent}%" for percent in range(0, 101, 10)]
SCORES = {"S6": (SCORE_TRUE, RANGES), "S11": (SCORE_TRUE, POINTS), "F6": (SCORE_FALSE, RANGES)}


def load_backend():
    """Imports jev_backend.py with stand-ins for the ComfyUI modules it uses."""
    comfy = types.ModuleType("comfy")
    management = comfy.model_management = types.ModuleType("comfy.model_management")
    management.get_torch_device = lambda: None
    management.free_memory = lambda size, device: None
    management.soft_empty_cache = lambda: None
    folder_paths = types.ModuleType("folder_paths")
    folder_paths.models_dir = ""
    folder_paths.get_folder_paths = lambda key: []
    sys.modules.update({"comfy": comfy, "comfy.model_management": management, "folder_paths": folder_paths})
    sys.path.insert(0, str(HERE.parents[2]))
    import jev_backend

    return jev_backend


def tasks(items, questions):
    """Yields (statement ID, question ID, order, statement, question for the engine)."""
    statements = [(pair + side, text) for pair, *texts in items["pairs"] for side, text in zip("ab", texts)]
    for name in questions:
        for order in ("ascending", "descending") if name in SCORES else (None,):
            for statement_id, text in statements:
                if name in SCORES:
                    question, levels = SCORES[name]
                    asked = ("score", question, levels if order == "ascending" else levels[::-1])
                else:
                    asked = ("noul", NOUL_FALSE if name == "F1" else items["questions"][name], None)
                yield statement_id, name, order, text, asked


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model")
    parser.add_argument("output_prefix")
    parser.add_argument("--questions", nargs="+", choices=QUESTIONS, default=QUESTIONS)
    arguments = parser.parse_args()

    items = json.loads((HERE.parent / "data" / "items.json").read_text(encoding="utf-8"))
    partial = Path(arguments.output_prefix + ".partial.jsonl")
    rows = [json.loads(line) for line in partial.read_text(encoding="utf-8").splitlines()] if partial.exists() else []
    done = {(row["id"], row["q"], row.get("order")) for row in rows}
    todo = [task for task in tasks(items, arguments.questions) if task[:3] not in done]

    backend = load_backend()
    if backend.is_clef_model(arguments.model):
        engine = backend.ClefJev(arguments.model)
    else:
        engine = backend.LocalJev(arguments.model)
    started = time.time()
    try:
        with partial.open("a", encoding="utf-8") as log:
            for count, (statement_id, name, order, text, asked) in enumerate(todo, 1):
                probabilities = engine.ask(text, [asked])[0]
                row = {"id": statement_id, "q": name}
                if name in SCORES:
                    # Stored from the lowest level up, whichever order was shown.
                    row |= {"order": order, "p": probabilities if order == "ascending" else probabilities[::-1]}
                else:
                    row |= {"run": 1, "p_yes": probabilities[0]}
                rows.append(row)
                log.write(json.dumps(row) + "\n")
                log.flush()
                if count % 31 == 0 or count == len(todo):
                    print(f"{count}/{len(todo)} {name} {time.time() - started:.0f} s", flush=True)
    finally:
        backend.unload_local_model()

    for suffix, selected in (
        ("", [row for row in rows if "p_yes" in row]),
        ("_score", [row for row in rows if "p" in row]),
    ):
        if selected:
            text = "[\n" + ",\n".join(json.dumps(row) for row in selected) + "\n]\n"
            Path(f"{arguments.output_prefix}{suffix}.json").write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
