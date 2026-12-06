import ast
import datetime
import json
import math
import re
from pathlib import Path

import pytest


README = Path(__file__).resolve().parents[1] / "README.md"
NOW = datetime.datetime(2026, 5, 16, 12, 34, 56, 789)


def run_script(scriptflow, code, **inputs):
    return scriptflow.MultiOutputScript().run(code, **inputs)


def interpret(scriptflow, code, variables=None, **limits):
    """The variables after the interpreter runs `code` with a fixed start time."""
    interpreter = scriptflow._SafeScriptInterpreter(dict(variables or {}), NOW, **limits)
    return interpreter.run(code)


def evaluate(scriptflow, expression):
    return interpret(scriptflow, f"x = {expression}")["x"]


def run_unvalidated(scriptflow, code):
    """Run `code` without the AST check, to reach the interpreter's own checks."""
    interpreter = scriptflow._SafeScriptInterpreter({"s": "text"}, NOW)
    interpreter._run_block(ast.parse(code).body)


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
        "ot1 = input()",
        "ot1 = str(locals())",
        "ot1 = str(vars())",
        "delattr(it1, 'x')",
        "ot1 = str(hasattr(it1, 'x'))",
        "def f():\n    x = 1\n    def g():\n        nonlocal x\n        x = 2",
        "async def f():\n    async with x:\n        pass",
        "def f():\n    yield from [1]",
        "async def f():\n    await x",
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


@pytest.mark.parametrize(
    ("code", "message"),
    [
        ("x = __import__('os')", "Blocked function call: __import__"),
        ("x = s.__len__()", "Blocked method call: __len__"),
        ("x = s.__class__", "Blocked attribute access: __class__"),
        ("x = __builtins__", "Blocked name: __builtins__"),
        ("__x = 1", "Blocked name: __x"),
    ],
)
def test_interpreter_blocks_dunder_names_even_without_ast_check(scriptflow, code, message):
    with pytest.raises(ValueError, match=message):
        run_unvalidated(scriptflow, code)


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("len([1, 2, 3])", 3),
        ("min(3, 1, 2)", 1),
        ("max(3, 1, 2)", 3),
        ("sum([1, 2, 3])", 6),
        ("abs(-2)", 2),
        ("round(2.567, 1)", 2.6),
        ("int('7')", 7),
        ("float('1.5')", 1.5),
        ("str(5)", "5"),
        ("bool(0)", False),
        ("sorted([3, 1, 2])", [1, 2, 3]),
        ("reversed([1, 2, 3])", [3, 2, 1]),
        ("list(enumerate(['a']))", [(0, "a")]),
        ("list(range(3))", [0, 1, 2]),
        ("list(zip([1], [2]))", [(1, 2)]),
        ("any([0, 1])", True),
        ("all([1, 0])", False),
        ("pow(2, 3)", 8),
        ("divmod(7, 2)", (3, 1)),
        ("list('ab')", ["a", "b"]),
        ("dict([('a', 1)])", {"a": 1}),
        ("tuple([1, 2])", (1, 2)),
        ("'a-b'.replace('-', '+')", "a+b"),
        ("'abc'.find('c')", 2),
        ("' a '.strip()", "a"),
        ("'a b'.split()", ["a", "b"]),
        ("'a\\nb'.splitlines()", ["a", "b"]),
        ("'abc'.startswith('a')", True),
        ("'abc'.endswith('c')", True),
        ("','.join(['a', 'b'])", "a,b"),
        ("'AB'.lower()", "ab"),
        ("'ab'.upper()", "AB"),
        ("math.ceil(1.2)", 2),
        ("math.floor(1.8)", 1),
        ("math.sqrt(9)", 3.0),
        ("math.sin(0)", 0.0),
        ("math.cos(0)", 1.0),
        ("math.tan(0)", 0.0),
        ("math.asin(1)", math.pi / 2),
        ("math.acos(1)", 0.0),
        ("math.atan(1)", math.pi / 4),
        ("math.atan2(1, 1)", math.pi / 4),
        ("math.log(1)", 0.0),
        ("math.log10(100)", 2.0),
        ("math.exp(0)", 1.0),
        ("math.pow(2, 3)", 8.0),
        ("math.fabs(-1)", 1.0),
        ("math.isfinite(1.0)", True),
        ("math.pi", math.pi),
        ("math.e", math.e),
        ("math.tau", math.tau),
        ("random.randint(3, 3)", 3),
        ("random.uniform(2, 2)", 2.0),
        ("random.choice(['a'])", "a"),
        ("datetime.datetime.now()", NOW),
        ("datetime.date.today()", NOW.date()),
        ("datetime.datetime.now().isoformat()", NOW.isoformat()),
        ("datetime.date.today().isoformat()", "2026-05-16"),
        ("datetime.datetime.now().strftime('%Y%m%d')", "20260516"),
        ("datetime.date.today().strftime('%m/%d')", "05/16"),
    ],
)
def test_allowed_call_returns_the_python_result(scriptflow, expression, expected):
    assert evaluate(scriptflow, expression) == expected


@pytest.mark.parametrize(
    ("field", "expected"),
    [("year", 2026), ("month", 5), ("day", 16), ("hour", 12), ("minute", 34), ("second", 56), ("microsecond", 789)],
)
def test_datetime_field_is_readable(scriptflow, field, expected):
    assert evaluate(scriptflow, f"datetime.datetime.now().{field}") == expected


@pytest.mark.parametrize(("field", "expected"), [("year", 2026), ("month", 5), ("day", 16)])
def test_date_field_is_readable(scriptflow, field, expected):
    assert evaluate(scriptflow, f"datetime.date.today().{field}") == expected


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("7 + 2", 9),
        ("7 - 2", 5),
        ("7 * 2", 14),
        ("7 / 2", 3.5),
        ("7 // 2", 3),
        ("7 % 2", 1),
        ("2 ** 3", 8),
        ("+(-3)", -3),
        ("-(3)", -3),
        ("not 0", True),
        ("1 and 2", 2),
        ("[] and 1", []),
        ("0 or ''", ""),
        ("0 or 3", 3),
        ("1 == 1", True),
        ("1 != 1", False),
        ("1 < 2", True),
        ("2 <= 2", True),
        ("1 <= 2", True),
        ("3 <= 2", False),
        ("1 > 2", False),
        ("2 > 2", False),
        ("3 > 2", True),
        ("2 >= 2", True),
        ("None is None", True),
        ("None is not None", False),
        ("1 in [1]", True),
        ("1 not in [1]", False),
        ("1 < 2 < 3", True),
        ("1 < 3 < 2", False),
        ("'yes' if 1 else 'no'", "yes"),
        ("'abcd'[1:3]", "bc"),
        ("'abcd'[:2]", "ab"),
        ("'abcd'[::2]", "ac"),
        ("'abcd'[-1]", "d"),
        ("f'{s}'", "a'b"),
        ("f'{s!s}'", "a'b"),
        ("f'{s!r}'", "\"a'b\""),
        ("f'{e!a}'", "'\\xe9'"),
        ("f'{n:03d}'", "007"),
        ("f'{n:{w}}'", "  7"),
        ("f'n={n}.'", "n=7."),
    ],
)
def test_expression_evaluates_like_python(scriptflow, expression, expected):
    variables = {"s": "a'b", "e": "é", "n": 7, "w": 3}

    assert interpret(scriptflow, f"x = {expression}", variables)["x"] == expected


def test_subscript_assignment_and_augmented_assignment_update_the_item(scriptflow):
    variables = interpret(scriptflow, "d = {}\nd['k'] = 1\nd['k'] += 2\nitems = [0, 0]\nitems[1] = 5")

    assert variables["d"] == {"k": 3}
    assert variables["items"] == [0, 5]


def test_function_without_return_value_returns_none(scriptflow):
    code = "def f():\n    pass\ndef g():\n    return\nx = f()\ny = g()"

    variables = interpret(scriptflow, code)

    assert variables["x"] is None
    assert variables["y"] is None


def test_function_locals_do_not_leak_into_script_variables(scriptflow):
    variables = interpret(scriptflow, "def f():\n    y = 1\n    return y\nx = f()")

    assert variables["x"] == 1
    assert "y" not in variables


def test_undefined_name_is_an_error(scriptflow):
    with pytest.raises(NameError, match="Name is not defined: missing"):
        interpret(scriptflow, "x = missing")


def test_name_holding_none_is_readable(scriptflow):
    assert interpret(scriptflow, "x = None\ny = x")["y"] is None


def test_jev_is_not_available_in_multioutputscript(scriptflow):
    with pytest.raises(NameError, match="Name is not defined: jev"):
        run_script(scriptflow, "ot1 = str(jev.yes('q', 'a'))")


def test_random_bounds_are_passed_in_order(scriptflow, monkeypatch):
    monkeypatch.setattr(scriptflow.random, "randint", lambda a, b: (a, b))
    monkeypatch.setattr(scriptflow.random, "uniform", lambda a, b: (a, b))

    assert evaluate(scriptflow, "random.randint(1, 5)") == (1, 5)
    assert evaluate(scriptflow, "random.uniform(1, 5)") == (1.0, 5.0)


def test_random_random_returns_a_fraction(scriptflow):
    assert 0.0 <= evaluate(scriptflow, "random.random()") < 1.0


def test_list_append_adds_the_item(scriptflow):
    assert interpret(scriptflow, "x = [1]\nx.append(2)")["x"] == [1, 2]


@pytest.mark.parametrize(
    ("code", "message"),
    [
        ("x = [1]\nx.append(2, 3)", "append\\(\\) expects 1 argument"),
        ("x = [1].pop()", "Unsupported method call: pop"),
        ("x = int('1', base=10)", "Keyword arguments"),
        ("x = datetime.datetime.now().tzinfo", "Unsupported attribute access: tzinfo"),
        ("x = datetime.date.today().hour", "Unsupported attribute access: hour"),
        ("x = datetime.timedelta", "Unsupported namespace attribute: datetime.timedelta"),
        ("x = math.inf", "Unsupported namespace attribute: math.inf"),
        ("x = random.random(1)", "expects no arguments"),
        ("x = random.randint(1)", "expects 2 arguments"),
        ("x = random.uniform(1)", "expects 2 arguments"),
        ("x = random.choice()", "expects 1 argument"),
        ("x = datetime.datetime.now(1)", "expects no arguments"),
        ("x = datetime.date.today(1)", "expects no arguments"),
        ("x = datetime.datetime.now().strftime()", "expects 1 argument"),
        ("x = datetime.datetime.now().strftime(1)", "format must be str"),
        ("def f(a):\n    return a\nx = f(1, 2)", r"^f\(\) expected 1 arguments, got 2$"),
        ("x = [len][0]([1])", "^Unsupported function call$"),
        ("x = foo()", "Unsupported function call: foo"),
        ("x = [1].upper()", "Unsupported method call: upper"),
        ("x = 'a'.append(1)", "Unsupported method call: append"),
        ("x = 'a'.isoformat()", "Unsupported method call: isoformat"),
        ("x = 'a'.strftime('%Y')", "Unsupported method call: strftime"),
        ("x = datetime.date.today().weekday()", "Unsupported method call: weekday"),
        ("x = random.now()", "Unsupported namespace call: random.now"),
        ("x = random.today()", "Unsupported namespace call: random.today"),
        ("x = random.sqrt(4)", "Unsupported namespace call: random.sqrt"),
        ("x = datetime.datetime.today()", "Unsupported namespace call: datetime.datetime.today"),
        ("x = datetime.date.now()", "Unsupported namespace call: datetime.date.now"),
        ("x = random.pi", "Unsupported namespace attribute: random.pi"),
        ("x = 'a'.year", "Unsupported attribute access: year"),
        ("x = 1 << 2", "Unsupported operator: LShift"),
        ("x = ~1", "Unsupported unary operator: Invert"),
        ("a, b = [1]", "length mismatch"),
        ("s = 'a'\ns.y = 1", "Unsupported assignment target: Attribute"),
        ("s = 'a'\ns.y += 1", "Unsupported assignment target: Attribute"),
        ("assert False", "Unsupported syntax: Assert"),
        ("x = (", "Syntax error in code"),
    ],
)
def test_call_with_unsupported_target_or_arguments_is_rejected(scriptflow, code, message):
    with pytest.raises(ValueError, match=message):
        interpret(scriptflow, code)


@pytest.mark.parametrize(
    "signature",
    ["*args", "**kwargs", "*, a", "a=1"],
    ids=["varargs", "kwargs", "keyword_only", "default"],
)
def test_function_signature_beyond_positional_arguments_is_rejected(scriptflow, signature):
    with pytest.raises(ValueError, match="Unsupported function signature"):
        interpret(scriptflow, f"def f({signature}):\n    return 1")


def test_strftime_format_up_to_256_characters_is_accepted(scriptflow):
    variables = interpret(scriptflow, "x = datetime.datetime.now().strftime(f)", {"f": "a" * 256})

    assert variables["x"] == "a" * 256


def test_strftime_format_over_256_characters_is_rejected(scriptflow):
    with pytest.raises(ValueError, match="format is too long"):
        interpret(scriptflow, "x = datetime.datetime.now().strftime(f)", {"f": "a" * 257})


def test_loops_honor_break_continue_and_else(scriptflow):
    code = "\n".join(
        [
            "out = []",
            "for i in range(5):",
            "    if i == 1:",
            "        continue",
            "    if i == 3:",
            "        break",
            "    out.append(i)",
            "else:",
            "    out.append('for-else')",
            "for i in range(1):",
            "    out.append(i)",
            "else:",
            "    out.append('for-else')",
            "n = 0",
            "while n < 5:",
            "    n += 1",
            "    if n == 2:",
            "        continue",
            "    if n == 4:",
            "        break",
            "    out.append(n)",
            "else:",
            "    out.append('while-else')",
            "while False:",
            "    pass",
            "else:",
            "    out.append('while-else')",
        ]
    )

    assert interpret(scriptflow, code)["out"] == [0, 2, 0, "for-else", 1, 3, "while-else"]


def test_script_within_step_limit_runs(scriptflow):
    # One step for the statement and one for its value.
    assert interpret(scriptflow, "x = 1", max_steps=2)["x"] == 1


def test_script_over_step_limit_stops(scriptflow):
    with pytest.raises(RuntimeError, match="step limit"):
        interpret(scriptflow, "x = 1", max_steps=1)


_COUNTDOWN = "def f(n):\n    if n == 0:\n        return 0\n    return f(n - 1)\n"


def test_recursion_up_to_call_depth_limit_runs(scriptflow):
    assert interpret(scriptflow, _COUNTDOWN + "x = f(2)", max_call_depth=3)["x"] == 0


def test_recursion_past_call_depth_limit_stops(scriptflow):
    with pytest.raises(RuntimeError, match="call depth"):
        interpret(scriptflow, _COUNTDOWN + "x = f(3)", max_call_depth=3)


def test_returned_calls_do_not_use_up_call_depth(scriptflow):
    code = _COUNTDOWN + "for i in range(10):\n    x = f(2)"

    assert interpret(scriptflow, code, max_call_depth=3)["x"] == 0


def test_call_depth_limit_still_applies_after_returned_calls(scriptflow):
    code = _COUNTDOWN + "for i in range(10):\n    x = f(2)\nx = f(3)"

    with pytest.raises(RuntimeError, match="call depth"):
        interpret(scriptflow, code, max_call_depth=3)


def test_range_at_size_limit_is_accepted(scriptflow):
    size = scriptflow._MAX_RANGE_SIZE

    assert interpret(scriptflow, "x = len(range(n))", {"n": size})["x"] == size


def test_range_over_size_limit_is_rejected(scriptflow):
    with pytest.raises(RuntimeError, match="range\\(\\) result is too large"):
        interpret(scriptflow, "x = len(range(n))", {"n": scriptflow._MAX_RANGE_SIZE + 1})


_LOOPS = {
    "for": "count = 0\nfor c in s:\n    count += 1",
    "while": "count = 0\nwhile count < len(s):\n    count += 1",
}


@pytest.mark.parametrize("loop", _LOOPS)
def test_loop_at_iteration_limit_runs(scriptflow, loop):
    size = scriptflow._MAX_RANGE_SIZE
    variables = interpret(scriptflow, _LOOPS[loop], {"s": "a" * size}, max_steps=10**6)

    assert variables["count"] == size


@pytest.mark.parametrize("loop", _LOOPS)
def test_loop_over_iteration_limit_stops(scriptflow, loop):
    # A higher step limit lets the loop reach its own limit first.
    with pytest.raises(RuntimeError, match="^Loop exceeded iteration limit$"):
        interpret(scriptflow, _LOOPS[loop], {"s": "a" * (scriptflow._MAX_RANGE_SIZE + 1)}, max_steps=10**6)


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
