import pytest


TEXT_INPUTS = ("in_text_1", "in_text_2", "in_text_3")
VALUE_INPUTS = ("in_value_1", "in_value_2", "in_value_3")
TEXT_OUTPUTS = ("out_text_1", "out_text_2", "out_text_3")
VALUE_OUTPUTS = ("out_value_1", "out_value_2", "out_value_3")


def run_script(scriptflow, code, **inputs):
    return scriptflow.MultiOutputScript().run(code, **inputs)


def test_each_input_reaches_its_variable_and_each_variable_its_output(scriptflow):
    code = "ot1, ot2, ot3 = it1, it2, it3\nov1, ov2, ov3 = iv1, iv2, iv3"

    result = run_script(
        scriptflow,
        code,
        in_text_1="a",
        in_text_2="b",
        in_text_3="c",
        in_value_1=1,
        in_value_2=2,
        in_value_3=3,
    )

    assert result == ("a", "b", "c", 1, 2, 3)


def test_unconnected_inputs_are_empty_text_and_zero(scriptflow):
    code = "ot1 = str([it1, it2, it3, iv1, iv2, iv3])"

    assert run_script(scriptflow, code)[0] == "['', '', '', 0.0, 0.0, 0.0]"


def test_outputs_the_script_does_not_set_are_none(scriptflow):
    assert run_script(scriptflow, "x = 1") == (None,) * 6


def test_value_outputs_are_truncated_to_int(scriptflow):
    assert run_script(scriptflow, "ov1, ov2, ov3 = 2.7, -2.7, 3")[3:] == (2, -2, 3)


@pytest.mark.parametrize(
    ("name", "value", "message"),
    [(name, 1, f"{name} must be str") for name in TEXT_INPUTS]
    + [(name, "1", f"{name} must be int/float") for name in VALUE_INPUTS],
)
def test_input_of_wrong_type_is_rejected(scriptflow, name, value, message):
    with pytest.raises(ValueError, match=message):
        run_script(scriptflow, "x = 1", **{name: value})


@pytest.mark.parametrize(
    ("code", "message"),
    [(f"{name} = 1", f"{name} must be str") for name in ("ot1", "ot2", "ot3")]
    + [(f"{name} = 'x'", f"{name} must be int/float") for name in ("ov1", "ov2", "ov3")],
)
def test_output_of_wrong_type_is_rejected_for_every_slot(scriptflow, code, message):
    with pytest.raises(ValueError, match=message):
        run_script(scriptflow, code)


def test_centi_divides_every_input_by_100(scriptflow):
    assert scriptflow.Centi().run(int_1=150, int_2=250, int_3=-5) == (1.5, 2.5, -0.05)
    assert scriptflow.Centi().run() == (None, None, None)


# Saved ComfyUI workflows refer to these names (AGENTS.md, Saved-Workflow Compatibility).


def test_node_keys_are_unchanged(scriptflow):
    assert scriptflow.NODE_CLASS_MAPPINGS == {
        "MultiOutputScript": scriptflow.MultiOutputScript,
        "MultiOutputScriptJev": scriptflow.MultiOutputScriptJev,
        "centi": scriptflow.Centi,
    }


@pytest.mark.parametrize("node", ["MultiOutputScript", "MultiOutputScriptJev"])
def test_script_node_inputs_and_outputs_are_unchanged(scriptflow, node, monkeypatch):
    monkeypatch.setattr(scriptflow, "list_local_models", lambda: {})
    cls = scriptflow.NODE_CLASS_MAPPINGS[node]
    types = cls.INPUT_TYPES()

    required = {"code", "model", "max_jev_calls"} if node == "MultiOutputScriptJev" else {"code"}
    assert set(types["required"]) == required
    assert tuple(types["optional"]) == TEXT_INPUTS + VALUE_INPUTS
    assert cls.RETURN_NAMES == TEXT_OUTPUTS + VALUE_OUTPUTS
    assert cls.RETURN_TYPES == ("STRING",) * 3 + ("INT",) * 3
    assert cls.FUNCTION == "run"


def test_jev_node_offers_the_typesafe_api_before_local_models(scriptflow, monkeypatch):
    monkeypatch.setattr(scriptflow, "list_local_models", lambda: {"m.gguf": "/models/m.gguf"})

    models = scriptflow.MultiOutputScriptJev.INPUT_TYPES()["required"]["model"][0]

    assert models == ["TypeSafe API", "m.gguf"]


def test_centi_inputs_and_outputs_are_unchanged(scriptflow):
    cls = scriptflow.Centi

    assert tuple(cls.INPUT_TYPES()["optional"]) == ("int_1", "int_2", "int_3")
    assert cls.RETURN_NAMES == ("float_1", "float_2", "float_3")
    assert cls.RETURN_TYPES == ("FLOAT",) * 3
    assert cls.FUNCTION == "run"
