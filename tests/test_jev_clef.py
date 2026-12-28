import ctypes
import math
import types

import pytest


NOUL, CHOICE, SCORE, OPTION = 1, 2, 3, 4
QUESTIONS = [
    ("noul", "Is it red?", None),
    ("choice", "Which one?", {"pear": "A pear", "apple": None}),
    ("score", "How much?", ["low", "mid", "high"]),
]
MARKED = [
    (NOUL, "Is it red?"),
    (OPTION, '{"description":"The proposition is true or the answer is yes.","option_id":"true"}'),
    (OPTION, '{"description":"The proposition is false or the answer is no.","option_id":"false"}'),
    (CHOICE, "Which one?"),
    (OPTION, '{"option_id":"apple"}'),
    (OPTION, '{"description":"A pear","option_id":"pear"}'),
    (SCORE, "How much?"),
    (OPTION, '{"description":"low","option_id":"0"}'),
    (OPTION, '{"description":"mid","option_id":"1"}'),
    (OPTION, '{"description":"high","option_id":"2"}'),
]
# The fake head gives option n of the request the score n, counted from 0. Clef sees apple before pear.
E = math.e
EXPECTED = [
    [1 / (1 + E), E / (1 + E)],
    [E / (1 + E), 1 / (1 + E)],
    [1 / (1 + E + E**2), E / (1 + E + E**2), E**2 / (1 + E + E**2)],
]


class FakeBatch:
    def __init__(self):
        self.tokens = []
        self.orders = {}
        self.spans = {}
        self.span_types = {}
        self.freed = False

    def marked(self):
        """The text and type of each marked run of tokens, in order."""
        runs = []
        previous = None
        for index, token in enumerate(self.tokens):
            mark = self.spans.get(index) or self.orders.get(index)
            if mark and mark == previous:
                runs[-1][1] += chr(token)
            elif mark:
                runs.append([self.span_types[mark] if index in self.spans else mark, chr(token)])
            previous = mark
        return [tuple(run) for run in runs]


class FakeLib:
    """The llama.cpp functions shared by all builds. The rows of llama_get_embeddings_ith are set per build."""

    llama_pos = ctypes.c_int32

    def __init__(self):
        self._lib = types.SimpleNamespace()
        self.batch = None
        self.status = 0

    def llama_batch_ext_init(self, _ctx):
        self.batch = FakeBatch()
        return self.batch

    def llama_batch_ext_free(self, batch):
        batch.freed = True

    def llama_batch_ext_add_token(self, batch, _sequence, token):
        batch.tokens.append(token)

    def llama_batch_ext_set_pos(self, _batch, _index, _position):
        pass

    def llama_batch_ext_set_output_embd(self, _batch, _index, _value):
        pass

    def llama_process(self, _ctx, _process_type, _batch):
        return self.status


class SpanLib(FakeLib):
    """llama-cpp-python 0.4.10 and later: the old rows are readable, but always 0."""

    accept_type = accept_span = True
    missing_span = None

    def llama_batch_ext_set_pool_span_type(self, batch, span, span_type):
        batch.span_types[span] = span_type
        return self.accept_type

    def llama_batch_ext_set_pool_span(self, batch, index, span):
        batch.spans[index] = span
        return self.accept_span

    def llama_get_embeddings_pool_span(self, _ctx, span):
        if span == self.missing_span:
            return ctypes.POINTER(ctypes.c_float)()
        options = [number for number, span_type in sorted(self.batch.span_types.items()) if span_type == OPTION]
        return (ctypes.c_float * 1)(options.index(span))

    def llama_get_embeddings_ith(self, _ctx, _row):
        return (ctypes.c_float * 1)(0.0)


class OrderLib(FakeLib):
    """llama-cpp-python 0.4.2: tokens are marked one by one through a function without a binding."""

    def __init__(self, symbol):
        super().__init__()

        def set_order(batch, index, order):
            batch.orders[index] = order
            return True

        setattr(self._lib, symbol, set_order)

    def llama_get_embeddings_ith(self, _ctx, row):
        return (ctypes.c_float * 1)(row)


@pytest.fixture
def ask(scriptflow, monkeypatch):
    backend = scriptflow.jev_backend
    llm = types.SimpleNamespace(
        ctx=None, n_ctx=lambda: 8192, tokenize=lambda text, add_bos, special: list(map(ord, text.decode("utf-8")))
    )
    monkeypatch.setattr(backend, "load_clef_model", lambda path: llm)
    monkeypatch.setattr(backend, "llama_get_memory", lambda ctx: ctx, raising=False)
    monkeypatch.setattr(backend, "llama_memory_clear", lambda memory, data: None, raising=False)

    def ask(lib, questions=QUESTIONS):
        monkeypatch.setattr(backend, "llama_lib", lib, raising=False)
        return backend.ClefJev("clef.gguf").ask("A red pear.", questions)

    return ask


def test_clef_answers_with_pool_spans_when_decision_order_is_not_exported(ask):
    lib = SpanLib()
    answers = ask(lib)
    assert answers == [pytest.approx(expected) for expected in EXPECTED]
    assert lib.batch.marked() == MARKED
    assert sorted(set(lib.batch.spans.values())) == list(range(1, len(MARKED) + 1))
    assert lib.batch.freed


@pytest.mark.parametrize("symbol", range(3))
def test_clef_answers_with_decision_order_when_pool_spans_are_missing(scriptflow, ask, symbol):
    lib = OrderLib(scriptflow.jev_backend._CLEF_SET_ORDER_SYMBOLS[symbol])
    answers = ask(lib)
    assert answers == [pytest.approx(expected) for expected in EXPECTED]
    assert lib.batch.marked() == MARKED
    assert lib.batch.freed


def test_clef_without_either_api_names_the_llama_cpp_python_build(ask):
    with pytest.raises(RuntimeError, match="llama-cpp-python build cannot run Clef models"):
        ask(FakeLib())


@pytest.mark.parametrize(
    ("failure", "message"),
    [
        ({"accept_type": False}, "rejected a question or option"),
        ({"accept_span": False}, "rejected a question or option"),
        ({"status": -1}, "llama_process failed"),
        ({"missing_span": 3}, "returned no score"),
    ],
)
def test_clef_stops_when_llama_cpp_rejects_a_span_or_returns_no_score(ask, failure, message):
    lib = SpanLib()
    for name, value in failure.items():
        setattr(lib, name, value)
    with pytest.raises(RuntimeError, match=message):
        ask(lib)
    assert lib.batch.freed


@pytest.mark.parametrize("text", ["", " ", "\n\t", "\u3000"])
@pytest.mark.parametrize("position", [0, 1, 3])
@pytest.mark.parametrize(("kind", "criteria"), [("noul", None), ("choice", {"a": None, "b": None}), ("score", ["low", "high"])])
def test_clef_rejects_an_empty_or_blank_question_at_any_position(ask, text, position, kind, criteria):
    lib = SpanLib()
    questions = [*QUESTIONS[:position], (kind, text, criteria), *QUESTIONS[position:]]
    with pytest.raises(ValueError, match="cannot answer an empty or blank question"):
        ask(lib, questions)
    assert lib.batch is None
