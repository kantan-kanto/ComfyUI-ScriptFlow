import contextlib
import random
import types

import pytest


class FakeEngine:
    """Answers Jev questions from a table keyed by (kind, question), and records each request."""

    def __init__(self, answers):
        self.answers = answers
        self.requests = []

    def ask(self, state, questions):
        self.requests.append((state, list(questions)))
        return [list(self.answers[(kind, question)]) for kind, question, _criteria in questions]


def run_jev(scriptflow, code, answers=None, *, max_calls=8, state="state"):
    engine = FakeEngine(answers or {})
    jev = scriptflow.JevBackend(engine, max_calls, False)
    result = scriptflow._run_jev_script(code, jev, (state, None, None, None, None, None))
    return result, engine, jev


@pytest.mark.parametrize(
    ("call", "p", "expected"),
    [
        ("jev.yes(it1, 'q')", 0.9, "True"),
        ("jev.yes(it1, 'q')", 0.5, "True"),
        ("jev.yes(it1, 'q')", 0.49, "False"),
        ("jev.yes(it1, 'q', 0.7)", 0.7, "True"),
        ("jev.yes(it1, 'q', 0.7)", 0.6, "False"),
    ],
    ids=["default_threshold_exceeded", "default_threshold_met", "default_threshold_missed", "own_threshold_met", "own_threshold_missed"],
)
def test_jev_yes_compares_the_probability_with_the_threshold(scriptflow, call, p, expected):
    result, engine, _jev = run_jev(scriptflow, f"ot1 = str({call})", {("noul", "q"): [p]})

    assert result[0] == expected
    assert engine.requests == [("state", [("noul", "q", None)])]


def test_jev_noul_returns_a_probability_to_compare_or_format(scriptflow):
    code = "p = jev.noul(it1, 'q')\not1 = f'{p:.2f}'\nov1 = 1 if p >= 0.2 else 0"

    result, _engine, _jev = run_jev(scriptflow, code, {("noul", "q"): [0.25]})

    assert result[0] == "0.25"
    assert result[3] == 1


def test_jev_noul_used_as_a_condition_is_rejected(scriptflow):
    with pytest.raises(ValueError, match="Compare jev.noul\\(\\) with a threshold"):
        run_jev(scriptflow, "if jev.noul(it1, 'q'):\n    ot1 = 'yes'", {("noul", "q"): [0.9]})


def test_jev_choice_probabilities_and_score_read_the_answer(scriptflow):
    code = "\n".join(
        [
            "ot1 = jev.choice(it1, 'pick', ['a', 'b'])",
            "probs = jev.probabilities(it1, 'pick', ['a', 'b'])",
            "ot2 = f\"{probs['a']:.1f},{probs['b']:.1f}\"",
            "ot3 = f\"{jev.score(it1, 'rate', ['low', 'mid', 'high']):.2f}\"",
        ]
    )
    # "a" wins, so a choice that picked the largest option name instead would return "b".
    answers = {("choice", "pick"): [0.7, 0.3], ("score", "rate"): [0.2, 0.3, 0.5]}

    result, engine, _jev = run_jev(scriptflow, code, answers)

    assert result[:3] == ("a", "0.7,0.3", "1.30")
    # Reading probs['a'] needs the answer, so the score question goes in a second request.
    assert engine.requests == [
        ("state", [("choice", "pick", {"a": None, "b": None})]),
        ("state", [("score", "rate", ["low", "mid", "high"])]),
    ]


@pytest.mark.parametrize(
    ("call", "message"),
    [
        ("jev.yes(it1)", "jev.yes\\(\\) expects 2 or 3 arguments"),
        ("jev.yes(it1, 'q', 0.5, 1)", "jev.yes\\(\\) expects 2 or 3 arguments"),
        ("jev.noul(it1)", "jev.noul\\(\\) expects 2 arguments"),
        ("jev.noul(it1, 'q', 0.5)", "jev.noul\\(\\) expects 2 arguments"),
        ("jev.choice(it1, 'q')", "jev.choice\\(\\) expects 3 arguments"),
        ("jev.probabilities(it1, 'q')", "jev.probabilities\\(\\) expects 3 arguments"),
        ("jev.score(it1, 'q')", "jev.score\\(\\) expects 3 arguments"),
        ("jev.ask(it1, 'q')", "Unsupported namespace call: jev.ask"),
    ],
)
def test_jev_call_with_wrong_name_or_argument_count_is_rejected(scriptflow, call, message):
    with pytest.raises(ValueError, match=message):
        run_jev(scriptflow, f"x = {call}")


def test_undefined_name_in_a_jev_script_is_still_an_error(scriptflow):
    with pytest.raises(NameError, match="Name is not defined: missing"):
        run_jev(scriptflow, "x = missing")


def test_float_of_a_queued_probability_stays_queued(scriptflow):
    # Without this, the first float() would stop the run and the questions would need two requests.
    code = "a = float(jev.noul(it1, 'q1'))\nb = float(jev.noul(it1, 'q2'))\not1 = f'{a + b:.1f}'"

    result, _engine, jev = run_jev(scriptflow, code, {("noul", "q1"): [0.25], ("noul", "q2"): [0.5]})

    assert result[0] == "0.8"
    assert jev.requests == 1


@pytest.mark.parametrize(
    "condition",
    ["c is None", "c is not None", "None is c", "None is not c"],
)
def test_identity_check_on_a_queued_answer_waits_for_the_answer(scriptflow, condition):
    code = f"c = jev.choice(it1, 'q', ['a', 'b'])\not1 = 'checked' if {condition} else 'other'"

    _result, _engine, jev = run_jev(scriptflow, code, {("choice", "q"): [0.1, 0.9]})

    assert jev.requests == 1


def test_script_error_after_answers_arrive_is_raised(scriptflow):
    with pytest.raises(TypeError):
        run_jev(scriptflow, "ot1 = jev.choice(it1, 'q', ['a', 'b']) + 1", {("choice", "q"): [0.1, 0.9]})


def test_rerun_after_answers_starts_from_the_same_random_state(scriptflow):
    random.seed(5)
    expected = random.random()
    random.seed(5)

    result, _engine, _jev = run_jev(
        scriptflow,
        "r = random.random()\nc = jev.choice(it1, 'q', ['a', 'b'])\not1 = f'{r}:{c}'",
        {("choice", "q"): [0.1, 0.9]},
    )

    assert result[0] == f"{expected}:b"


_TWO_STATES = "a = jev.noul(it1, 'q')\nb = jev.noul(it2, 'q')\not1 = f'{a:.1f},{b:.1f}'"


def test_script_needing_exactly_the_allowed_requests_runs(scriptflow):
    engine = FakeEngine({("noul", "q"): [0.5]})
    jev = scriptflow.JevBackend(engine, 2, False)

    result = scriptflow._run_jev_script(_TWO_STATES, jev, ("one", "two", None, None, None, None))

    assert result[0] == "0.5,0.5"
    assert jev.requests == 2


def test_parallel_backend_sends_one_request_per_state(scriptflow):
    engine = FakeEngine({("noul", "q"): [0.5]})
    jev = scriptflow.JevBackend(engine, 8, True)

    result = scriptflow._run_jev_script(_TWO_STATES, jev, ("one", "two", None, None, None, None))

    assert result[0] == "0.5,0.5"
    assert sorted(state for state, _questions in engine.requests) == ["one", "two"]
    assert jev.requests == 2


def test_parallel_backend_raises_a_failed_request(scriptflow):
    class FailingEngine(FakeEngine):
        def ask(self, state, questions):
            if state == "two":
                raise ConnectionError("request failed")
            return super().ask(state, questions)

    jev = scriptflow.JevBackend(FailingEngine({("noul", "q"): [0.5]}), 8, True)

    with pytest.raises(ConnectionError, match="request failed"):
        scriptflow._run_jev_script(_TWO_STATES, jev, ("one", "two", None, None, None, None))


def test_script_needing_more_requests_than_allowed_stops(scriptflow):
    code = "a = jev.noul(it1, 'q')\nb = jev.noul(it2, 'q')\nov1 = 1 if a > b else 0"

    with pytest.raises(RuntimeError, match="max_jev_calls"):
        engine = FakeEngine({("noul", "q"): [0.5]})
        jev = scriptflow.JevBackend(engine, 1, False)
        scriptflow._run_jev_script(code, jev, ("one", "two", None, None, None, None))


@pytest.fixture
def captured_run(scriptflow, monkeypatch):
    calls = []

    def run_jev_script(code, jev, inputs):
        calls.append((code, jev, inputs))
        return ("done",)

    monkeypatch.setattr(scriptflow, "_run_jev_script", run_jev_script)
    return calls


def test_typesafe_model_runs_with_the_api_client_in_parallel(scriptflow, monkeypatch, captured_run):
    client = object()
    monkeypatch.setattr(scriptflow, "_typesafe_client", lambda: contextlib.nullcontext(client))
    monkeypatch.setattr(scriptflow, "TypeSafeJev", lambda c: ("typesafe", c))

    result = scriptflow.MultiOutputScriptJev().run("code", "TypeSafe API", 3, "t1", in_value_2=2.0)

    assert result == ("done",)
    code, jev, inputs = captured_run[0]
    assert code == "code"
    assert (jev.engine, jev.max_calls, jev.parallel) == (("typesafe", client), 3, True)
    assert inputs == ("t1", None, None, None, 2.0, None)


@pytest.mark.parametrize(("clef", "engine_kind"), [(False, "local"), (True, "clef")])
def test_local_model_runs_sequentially_and_is_unloaded(scriptflow, monkeypatch, captured_run, clef, engine_kind):
    unloads, checked = [], []
    monkeypatch.setattr(scriptflow, "list_local_models", lambda: {"m.gguf": "/models/m.gguf"})
    monkeypatch.setattr(scriptflow, "is_clef_model", lambda path: checked.append(path) or clef)
    monkeypatch.setattr(scriptflow, "LocalJev", lambda path: ("local", path))
    monkeypatch.setattr(scriptflow, "ClefJev", lambda path: ("clef", path))
    monkeypatch.setattr(scriptflow, "unload_local_model", lambda: unloads.append(True))

    scriptflow.MultiOutputScriptJev().run("code", "m.gguf", 5)

    _code, jev, _inputs = captured_run[0]
    assert checked == ["/models/m.gguf"]
    assert (jev.engine, jev.max_calls, jev.parallel) == ((engine_kind, "/models/m.gguf"), 5, False)
    assert unloads == [True]


def test_local_model_is_unloaded_when_the_script_fails(scriptflow, monkeypatch):
    unloads = []
    monkeypatch.setattr(scriptflow, "list_local_models", lambda: {"m.gguf": "/models/m.gguf"})
    monkeypatch.setattr(scriptflow, "is_clef_model", lambda path: False)
    monkeypatch.setattr(scriptflow, "LocalJev", lambda path: FakeEngine({}))
    monkeypatch.setattr(scriptflow, "unload_local_model", lambda: unloads.append(True))

    with pytest.raises(ValueError, match="ot1 must be str"):
        scriptflow.MultiOutputScriptJev().run("ot1 = 1", "m.gguf", 5)

    assert unloads == [True]


def test_unknown_model_is_rejected(scriptflow, monkeypatch):
    monkeypatch.setattr(scriptflow, "list_local_models", lambda: {})

    with pytest.raises(ValueError, match="GGUF model not found.*missing.gguf"):
        scriptflow.MultiOutputScriptJev().run("ot1 = 'x'", "missing.gguf", 5)


class FakeClient:
    def __init__(self, api_key, model):
        self.api_key = api_key
        self.model = model


def test_typesafe_client_reads_the_stripped_key_from_the_key_file(scriptflow, monkeypatch, tmp_path):
    key_file = tmp_path / "api_key.txt"
    key_file.write_text("  test-key \n", encoding="utf-8")
    monkeypatch.setattr(scriptflow, "_API_KEY_PATH", key_file)
    monkeypatch.setattr(scriptflow, "TypeSafeClient", FakeClient)

    assert scriptflow._typesafe_client().api_key == "test-key"


@pytest.mark.parametrize(
    ("content", "message"),
    [(None, "API key file not found"), (" \n", "API key is not set")],
    ids=["missing_file", "empty_file"],
)
def test_typesafe_client_without_a_key_is_an_error(scriptflow, monkeypatch, tmp_path, content, message):
    key_file = tmp_path / "api_key.txt"
    if content is not None:
        key_file.write_text(content, encoding="utf-8")
    monkeypatch.setattr(scriptflow, "_API_KEY_PATH", key_file)
    monkeypatch.setattr(scriptflow, "TypeSafeClient", FakeClient)

    with pytest.raises(EnvironmentError, match=message):
        scriptflow._typesafe_client()


def test_typesafe_client_without_the_sdk_is_an_error(scriptflow, monkeypatch):
    monkeypatch.setattr(scriptflow, "TypeSafeClient", None)

    with pytest.raises(RuntimeError, match="typesafe-sdk is not installed"):
        scriptflow._typesafe_client()


@pytest.mark.parametrize(
    ("variable", "model"),
    [(None, "jev-1.16.0"), (" ", "jev-1.16.0"), ("jev-latest", "jev-latest")],
    ids=["unset", "blank", "set"],
)
def test_typesafe_client_pins_the_lts_model_unless_the_sdk_variable_names_one(
    scriptflow, monkeypatch, tmp_path, variable, model
):
    key_file = tmp_path / "api_key.txt"
    key_file.write_text("test-key", encoding="utf-8")
    monkeypatch.setattr(scriptflow, "_API_KEY_PATH", key_file)
    monkeypatch.setattr(scriptflow, "TypeSafeClient", FakeClient)
    if variable is None:
        monkeypatch.delenv("TYPESAFE_DEFAULT_MODEL", raising=False)
    else:
        monkeypatch.setenv("TYPESAFE_DEFAULT_MODEL", variable)

    assert scriptflow._typesafe_client().model == model


def test_run_summary_names_the_model_that_answered_through_the_api(scriptflow, monkeypatch, capsys):
    def system_one(state, questions):
        return types.SimpleNamespace(model="jev-1.16.0", answers={"q0": types.SimpleNamespace(noul=0.75)})

    monkeypatch.setattr(scriptflow.jev_backend, "Noul", lambda instructions: instructions, raising=False)
    engine = scriptflow.TypeSafeJev(types.SimpleNamespace(system_one=system_one))
    jev = scriptflow.JevBackend(engine, 8, True)

    result = scriptflow._run_jev_script("ot1 = str(jev.noul(it1, 'q'))", jev, ("state", None, None, None, None, None))

    assert result[0] == "0.75"
    assert capsys.readouterr().out.endswith("questions: 1, responses: 1, model: jev-1.16.0\n")


def test_run_summary_names_no_model_for_a_local_engine(scriptflow, capsys):
    run_jev(scriptflow, "ot1 = str(jev.noul(it1, 'q'))", {("noul", "q"): [0.5]})

    assert capsys.readouterr().out.endswith("responses: 1\n")
