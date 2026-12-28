import pytest


class FakeLlama:
    """Answers through a fake decision API. The load options and the request are visible to the tests."""

    metadata = {}
    opened = []
    requests = []
    answers = {}

    def __init__(self, **options):
        self.options = options
        FakeLlama.opened.append(self)

    def create_decision(self, state, questions):
        FakeLlama.requests.append((state, questions))
        return {"answers": self.answers}

    def token_bos(self):
        return -1

    token_eos = token_bos

    def close(self):
        pass


@pytest.fixture(
    params=[("mistral3.decision.type", "nvidia-nemotron-decision"), ("lfm3.decision.type", "lfm3-d1")],
    ids=["nemotron", "d1-2b"],
)
def engine(scriptflow, monkeypatch, tmp_path, request):
    backend = scriptflow.jev_backend
    key, decision_type = request.param
    monkeypatch.setattr(FakeLlama, "metadata", {key: decision_type, "tokenizer.chat_template": "template"})
    monkeypatch.setattr(FakeLlama, "opened", [])
    monkeypatch.setattr(FakeLlama, "requests", [])
    monkeypatch.setattr(backend, "_loaded_model", None)
    monkeypatch.setattr(backend, "Llama", FakeLlama)
    monkeypatch.setattr(backend, "Jinja2ChatFormatter", lambda **_kwargs: None, raising=False)
    management = backend.comfy.model_management
    monkeypatch.setattr(management, "get_torch_device", lambda: "gpu", raising=False)
    monkeypatch.setattr(management, "free_memory", lambda size, device: None, raising=False)
    path = tmp_path / "decision.gguf"
    path.write_bytes(b"GGUF")
    return backend.LocalJev(str(path))


def test_questions_about_one_state_go_to_the_decision_api_in_one_request(engine, monkeypatch):
    # The options come back in another order than they were given.
    monkeypatch.setattr(FakeLlama, "answers", {
        "q0": {"type": "noul", "noul": 0.75},
        "q1": {"type": "choice", "probabilities": {"2": 0.1, "cat": 0.9}},
        "q2": {"type": "score", "probabilities": {"1": 0.3, "0": 0.2, "2": 0.5}},
    })
    questions = [
        ("noul", "Yes?", None),
        ("choice", "Which?", {"cat": None, 2: "two of them"}),
        ("score", "How much?", ["low", "mid", "high"]),
    ]

    assert engine.ask("text", questions) == [[0.75, 0.25], [0.9, 0.1], [0.2, 0.3, 0.5]]
    assert FakeLlama.requests == [("text", {
        "q0": {"type": "noul", "instructions": "Yes?"},
        "q1": {"type": "choice", "instructions": "Which?", "criteria": {"cat": None, "2": "two of them"}},
        "q2": {"type": "score", "instructions": "How much?", "criteria": ["low", "mid", "high"]},
    })]


def test_state_is_passed_as_plain_json_types(engine, monkeypatch):
    monkeypatch.setattr(FakeLlama, "answers", {"q0": {"type": "noul", "noul": 1.0}})

    engine.ask({"size": (1, 2), 3: "three"}, [("noul", "Q?", None)])

    assert FakeLlama.requests[0][0] == {"size": [1, 2], "3": "three"}


def test_model_is_loaded_with_the_whole_prompt_in_one_physical_batch(engine, monkeypatch):
    monkeypatch.setattr(FakeLlama, "answers", {"q0": {"type": "noul", "noul": 1.0}})

    engine.ask("text", [("noul", "Q?", None)])

    options = FakeLlama.opened[-1].options
    assert options["n_ctx"] == options["n_batch"] == options["n_ubatch"] == 8192


def test_build_without_the_decision_api_stops_with_a_clear_error(engine, monkeypatch):
    monkeypatch.delattr(FakeLlama, "create_decision")

    with pytest.raises(RuntimeError, match="cannot run this decision model"):
        engine.ask("text", [("noul", "Q?", None)])


def test_build_that_does_not_know_the_model_stops_with_a_clear_error(engine, monkeypatch):
    def create_decision(self, state, questions):
        raise NotImplementedError("No decision adapter registered")

    monkeypatch.setattr(FakeLlama, "create_decision", create_decision)

    with pytest.raises(RuntimeError, match="cannot run this decision model"):
        engine.ask("text", [("noul", "Q?", None)])


def test_d1_3b_keeps_its_own_prompt_format(scriptflow):
    model = FakeLlama()
    model.metadata = {"lfm2.decision.type": "lfm2-d1"}

    assert not scriptflow.jev_backend._uses_decision_api(model)
