# AGENTS.md

Rules that every change to ComfyUI-ScriptFlow must follow. Each rule here can be
checked against a diff.

## Script Sandbox

User scripts run in `_SafeScriptInterpreter` in `__init__.py`. The sandbox is
what makes it safe to load a shared workflow, so these rules come first.

- Script code is never passed to `eval`, `exec` or `compile`, and is never run
  by the Python interpreter. It is parsed with `ast` and evaluated by
  `_SafeScriptInterpreter` only.
- Do not remove entries from `_BLOCKED_AST_NODES` or `_BLOCKED_CALL_NAMES`, and
  do not remove the check that rejects attribute names starting with `__`.
- An entry added to `_SAFE_FUNCTIONS`, `_SAFE_STR_METHODS`,
  `_SAFE_LIST_METHODS`, `_SAFE_DATETIME_ATTRS`, `_SAFE_MATH_FUNCTIONS` or
  `_SAFE_MATH_CONSTANTS` must not give a script access to files, the OS,
  imports, the network, dynamic execution, object internals, or unbounded
  memory or time.
- Do not raise or remove `_DEFAULT_MAX_STEPS`, `_DEFAULT_MAX_CALL_DEPTH` or
  `_MAX_RANGE_SIZE` without recording the change in `CHANGELOG.md`.
- A change to what scripts may use updates the "Execution Environment" section
  of both `README.md` and `README.ja.md` in the same commit.

## Tests

- A change to the sandbox (the allow and block lists, the limits, or
  `_validate_ast_tree`) updates `tests/test_script_sandbox.py` in the same
  commit: a construct newly allowed gets a test that it runs, and a construct
  that must stay blocked keeps its test.
- A change to a README script example that the tests run keeps its documented
  result, or updates the README and the test together.
- Tests run without ComfyUI, network access, model files or an API key.
- A mutation-testing survivor on an entry of `_BLOCKED_AST_NODES` or
  `_BLOCKED_CALL_NAMES`, on a check that rejects names starting with `__`, or
  on the boundary of a sandbox limit is a missing test, unless the mutant only
  changes message text. See `docs/mutation-testing.md`.

## Saved-Workflow Compatibility

- Do not rename or remove the node keys `MultiOutputScript`,
  `MultiOutputScriptJev` or `centi` in `NODE_CLASS_MAPPINGS`, their input and
  output names (`code`, `in_text_1`..`in_text_3`, `in_value_1`..`in_value_3`,
  `out_text_1`..`out_text_3`, `out_value_1`..`out_value_3`; `int_1`..`int_3`
  and `float_1`..`float_3` for `centi`), or their output types. Saved ComfyUI
  workflows depend on them.
- Do not rename or remove the script variables `it1`..`it3`, `iv1`..`iv3`,
  `ot1`..`ot3`, `ov1`..`ov3`, or the `jev` functions `yes`, `noul`, `choice`,
  `probabilities` and `score`. Existing scripts depend on them.
- A change that must alter one of these is its own commit and is recorded in
  `CHANGELOG.md`.

## Jev Backend

- The TypeSafe API key is read only from `api_key.txt` beside `__init__.py`
  (`_API_KEY_PATH`). Never print, log, or include it in an error message or an
  output.
- Local GGUF models are found, loaded and unloaded only through the functions
  in `jev_backend.py`. Node code in `__init__.py` does not load models itself.

## Documentation and Releases

- `README.md` and `README.ja.md` carry the same content. A change to one makes
  the matching change to the other in the same commit.
- A user-visible change adds an entry to `CHANGELOG.md` in the same commit.
- A release commit sets the same version in `pyproject.toml` and in the
  `**Version:**` line of both READMEs, and adds the release heading with its
  date to `CHANGELOG.md`.
- `docs/` and `images/` are excluded from the Registry archive by
  `.comfyignore`. Anything a Registry user needs to run the nodes goes in the
  READMEs, not only in `docs/`.

## Commit Messages

- One imperative sentence with no trailing period that describes every change
  in the commit, such as `Ask local d1 GGUF models in their own prompt format`.
  No `area:` prefix and no body.
