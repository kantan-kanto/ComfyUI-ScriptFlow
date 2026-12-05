import json
import re
from pathlib import Path

import pytest


README = Path(__file__).resolve().parents[1] / "README.md"


def run_script(scriptflow, code, **inputs):
    return scriptflow.MultiOutputScript().run(code, **inputs)


def readme_python_block(heading):
    """The first ```python block after `heading` in README.md."""
    text = README.read_text(encoding="utf-8")
    section = text[text.index(heading):]
    return re.search(r"```python\n(.*?)```", section, re.DOTALL).group(1)


@pytest.mark.parametrize(
    ("width", "height", "expected"),
    [(1920, 1080, (512, 384)), (1080, 1920, (384, 512)), (1024, 1024, (512, 384))],
)
def test_readme_script_example_picks_resolution(scriptflow, width, height, expected):
    code = readme_python_block("### Script Example")

    result = run_script(scriptflow, code, in_value_1=width, in_value_2=height)

    assert result[3:5] == expected


def test_readme_transcript_recipe_produces_documented_json(scriptflow):
    code = readme_python_block("### Convert `LLM Dialogue Cycle`")
    transcript = "\n".join(
        [
            "[2026-05-16T12:00:00] USER -> A: initial prompt",
            "[2026-05-16T12:00:01] A: 彼女は少し考えた。「こんにちは。」",
            "[2026-05-16T12:00:02] B: 彼は笑った。「やあ。」「調子はどう？」",
        ]
    )

    result = json.loads(run_script(scriptflow, code, in_text_1=transcript)[0])

    assert result["schema"] == "kantan.dialogue.v1"
    assert result["utterances"] == [
        {"index": 1, "speaker": "A", "text": "こんにちは。", "timestamp": "2026-05-16T12:00:01"},
        {"index": 2, "speaker": "B", "text": "やあ。\n調子はどう？", "timestamp": "2026-05-16T12:00:02"},
    ]


@pytest.mark.parametrize(
    "code",
    [
        "import os",
        "from os import path",
        "class A:\n    pass",
        "try:\n    x = 1\nexcept Exception:\n    x = 2",
        "with x:\n    pass",
        "f = lambda: 1",
        "x = 1\ndel x",
        "def f():\n    global ot1\n    ot1 = 'x'",
        "def f():\n    yield 1",
        "ot1 = open('api_key.txt').read()",
        "ot1 = eval('1')",
        "exec('ot1 = 1')",
        "compile('1', '', 'eval')",
        "ot1 = str(globals())",
        "ot1 = getattr(it1, 'upper')()",
        "setattr(it1, 'x', 1)",
        "ot1 = it1.__class__",
        "ot1 = __import__('os')",
    ],
)
def test_blocked_construct_is_rejected_before_running(scriptflow, code):
    with pytest.raises(ValueError, match="safe mode"):
        run_script(scriptflow, code)


@pytest.mark.parametrize(
    "code",
    [
        "ot1 = 'x'.format()",
        "ot1 = 'x'.encode()",
        "ov1 = math.factorial(5)",
        "ot1 = str(random.seed(1))",
    ],
)
def test_call_outside_allowlist_is_rejected(scriptflow, code):
    with pytest.raises(ValueError, match="Unsupported"):
        run_script(scriptflow, code)


def test_endless_loop_stops_at_step_limit(scriptflow):
    with pytest.raises(RuntimeError, match="step limit"):
        run_script(scriptflow, "while True:\n    x = 1")


def test_oversized_range_is_rejected(scriptflow):
    with pytest.raises(RuntimeError, match="range"):
        run_script(scriptflow, "for i in range(10000000):\n    x = i")


def test_deep_recursion_stops_at_call_depth_limit(scriptflow):
    with pytest.raises(RuntimeError, match="call depth"):
        run_script(scriptflow, "def f(n):\n    return f(n + 1)\nov1 = f(0)")


@pytest.mark.parametrize(("code", "message"), [("ot1 = 1", "ot1 must be str"), ("ov1 = 'x'", "ov1")])
def test_output_of_wrong_type_is_rejected(scriptflow, code, message):
    with pytest.raises(ValueError, match=message):
        run_script(scriptflow, code)


def test_centi_divides_integers_by_100(scriptflow):
    assert scriptflow.Centi().run(int_1=150, int_3=-5) == (1.5, None, -0.05)
