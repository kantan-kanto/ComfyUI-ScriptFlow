import types

import numpy as np
import pytest


class FakeLlama:
    """Tokenizes one character to one token. Metadata and load options are visible to the tests."""

    metadata = {"qwen35.decision.type": "openjev", "tokenizer.chat_template": "template"}
    opened = []

    def __init__(self, n_ctx=8192, **options):
        self.ctx = self
        self.context_size = n_ctx
        self.closed = False
        self.tokenized = []
        self.options = {"n_ctx": n_ctx, **options}
        FakeLlama.opened.append(self)

    def tokenize(self, text, add_bos, special):
        self.tokenized.append((text.decode("utf-8"), add_bos, special))
        return [ord(character) for character in text.decode("utf-8")]

    def n_ctx(self):
        return self.context_size

    def n_vocab(self):
        return 128

    def token_bos(self):
        return -1

    token_eos = token_bos

    def close(self):
        self.closed = True


@pytest.fixture
def backend(scriptflow, monkeypatch):
    module = scriptflow.jev_backend
    monkeypatch.setattr(FakeLlama, "opened", [])
    monkeypatch.setattr(module, "_loaded_model", None)
    return module


@pytest.fixture
def decoded(backend, monkeypatch):
    """Records each decode call as (text, first position, indexes with logits). B is e times as likely as A."""
    calls = []
    # Large enough that exponentiating them unshifted would overflow.
    logits = np.full(128, 1000.0, dtype=np.float32)
    logits[ord("B")] = 1001.0

    def batch_init(count, _embeddings, _sequences):
        return types.SimpleNamespace(
            token=[0] * count, pos=[0] * count, n_seq_id=[0] * count, seq_id=[[None] for _ in range(count)],
            logits=[0] * count, n_tokens=0,
        )

    def decode(_ctx, batch):
        assert batch.pos == list(range(batch.pos[0], batch.pos[0] + batch.n_tokens))
        wanted = [index for index, flag in enumerate(batch.logits) if flag]
        calls.append(("".join(map(chr, batch.token)), batch.pos[0], wanted))
        return 0

    fakes = {
        "llama_batch_init": batch_init,
        "llama_batch_free": lambda batch: None,
        "llama_decode": decode,
        "llama_get_memory": lambda ctx: ctx,
        "llama_memory_clear": lambda memory, data: calls.append("clear"),
        "llama_get_logits_ith": lambda ctx, index: np.ctypeslib.as_ctypes(logits),
    }
    for name, fake in fakes.items():
        monkeypatch.setattr(backend, name, fake, raising=False)
    return calls


HEAD = (
    "<|im_start|>system\nApply the question to the state. Choose exactly one of the listed options. "
    "Respond with only its uppercase letter, with no explanation or reasoning.<|im_end|>\n"
    "<|im_start|>user\n<state>\n{}\n</state>"
)
END = "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"


@pytest.mark.parametrize(
    ("kind", "criteria", "body"),
    [
        (
            "noul",
            None,
            "\n\nQuestion: Q?\n\nOptions:\nA. yes: the statement is true / the answer is yes\n"
            "B. no: the statement is false / the answer is no\n\nAnswer with one letter: A, B.",
        ),
        (
            "choice",
            {"cat": None, "dog": "it barks", "cow": None},
            "\n\nQuestion: Q?\n\nOptions:\nA. cat\nB. dog: it barks\nC. cow\n\nAnswer with one letter: A, B, C.",
        ),
        (
            "score",
            ["bad", None, "good"],
            "\n\nRate the state: Q?\n\nOptions:\nA. level 0: bad\nB. level 1\nC. level 2: good\n\n"
            "Answer with one letter: A, B, C.",
        ),
    ],
)
def test_elephant_prompt_follows_the_systemone_template(backend, kind, criteria, body):
    head, tail, count = backend._elephant_prompt("text", kind, "Q?", criteria)

    assert (head, tail) == (HEAD.format("text"), body + END)
    assert count == len(criteria or "AB")


def test_elephant_prompt_writes_a_structured_state_as_indented_json(backend):
    head, _tail, _count = backend._elephant_prompt({"名前": 1}, "noul", "Q?", None)

    assert head == HEAD.format('{\n  "名前": 1\n}')


@pytest.mark.parametrize(("count", "allowed"), [(1, False), (2, True), (26, True), (27, False)])
def test_elephant_question_takes_2_to_26_options(backend, count, allowed):
    criteria = {str(number): None for number in range(count)}
    if allowed:
        assert backend._elephant_prompt("s", "choice", "Q?", criteria)[2] == count
    else:
        with pytest.raises(ValueError, match=f"2-26 options, got {count}"):
            backend._elephant_prompt("s", "choice", "Q?", criteria)


def test_elephant_decodes_the_state_before_each_question(backend, decoded, monkeypatch):
    llm = FakeLlama()
    monkeypatch.setattr(backend, "load_local_model", lambda path: (llm, None))

    answers = backend.LocalJev("m.gguf").ask("text", [("noul", "Q1?", None), ("score", "Q2?", ["bad", "good"])])

    expected = [1 / (1 + np.e), np.e / (1 + np.e)]
    assert answers == [pytest.approx(expected), pytest.approx(expected)]
    head = HEAD.format("text")
    for calls, question in ((decoded[:3], "Q1?"), (decoded[3:], "Q2?")):
        clear, state_call, question_call = calls
        assert clear == "clear"
        assert state_call == (head, 0, [])
        assert question in question_call[0]
        assert question_call[1:] == (len(head), [len(question_call[0]) - 1])


def test_elephant_prompt_is_tokenized_with_special_tokens_and_letters_without(backend, decoded):
    llm = FakeLlama()

    backend._elephant_probabilities(llm, "text", "noul", "Q?", None)

    head, tail, _count = backend._elephant_prompt("text", "noul", "Q?", None)
    assert llm.tokenized == [("A", False, False), ("B", False, False), (head, False, True), (tail, False, True)]


def test_prompt_over_the_context_in_total_is_rejected(backend, decoded):
    for n_ctx in (10, 7):
        with pytest.raises(ValueError, match=f"Jev prompt is 10 tokens, over the {n_ctx} token context"):
            backend._next_token_logits(FakeLlama(n_ctx=n_ctx), "12345", "67890")
    backend._next_token_logits(FakeLlama(n_ctx=11), "12345", "67890")

    assert [call[0] for call in decoded if call != "clear"] == ["12345", "67890"]


@pytest.mark.parametrize(("decision_type", "options"), [("openjev", {"n_ubatch": 8192}), (None, {})])
def test_only_elephant_is_loaded_with_a_full_size_physical_batch(backend, monkeypatch, decision_type, options):
    metadata = {"tokenizer.chat_template": "template"}
    if decision_type:
        metadata["qwen35.decision.type"] = decision_type
    monkeypatch.setattr(FakeLlama, "metadata", metadata)
    monkeypatch.setattr(backend, "Llama", FakeLlama)
    monkeypatch.setattr(backend, "Jinja2ChatFormatter", lambda **kwargs: "formatter", raising=False)
    management = backend.comfy.model_management
    monkeypatch.setattr(management, "get_torch_device", lambda: "gpu", raising=False)
    monkeypatch.setattr(management, "free_memory", lambda size, device: None, raising=False)
    monkeypatch.setattr(backend.os.path, "getsize", lambda path: 1)

    llm, _formatter = backend.load_local_model("m.gguf")

    probe, model = FakeLlama.opened
    assert probe.options["model_path"] == "m.gguf"
    assert probe.options["vocab_only"] is True
    assert probe.closed
    assert llm is model
    assert not model.closed
    assert {key: value for key, value in model.options.items() if key == "n_ubatch"} == options


def test_loading_a_local_model_without_llama_cpp_is_an_error(backend, monkeypatch):
    monkeypatch.setattr(backend, "Llama", None)

    with pytest.raises(RuntimeError, match="llama-cpp-python is not installed"):
        backend.load_local_model("m.gguf")
