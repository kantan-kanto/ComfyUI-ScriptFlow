# Mutation Testing

Mutation testing changes the code one small step at a time (a `>` becomes
`>=`, a string becomes empty, an entry is dropped) and runs the tests against
each change. A change the tests do not notice, a survivor, shows behavior that
no test checks. ScriptFlow uses [fermut](https://pypi.org/project/fermut/)
0.9.1 or later.

## Running

Run `tools/run-mutation.ps1` (PowerShell 7). It tests the committed code in a
clone under the temporary directory, never the working tree:

- fermut copies the project it tests. Run in the repository, it could copy the
  untracked `api_key.txt`. The clone holds committed files only, and the script
  stops if `api_key.txt` is in it.
- In fermut's copy, pytest imports the repository root as a package before any
  `conftest.py` runs, and the package imports ComfyUI modules. The script puts
  empty stand-ins for `comfy`, `folder_paths` and `llama_cpp` on `PYTHONPATH`.

Commit a change before testing it. The script reuses its clone between runs, so
fermut reuses its result cache.

| Mode | Tests | Time |
| --- | --- | --- |
| `-Mode Diff` (default) | Lines changed since `-Base` (default: the upstream branch) in `__init__.py` and `jev_backend.py` | 1 to 2 minutes |
| `-Mode Full` | Every line of `__init__.py` | About 9 minutes |

`jev_backend.py` is not run in full. Most of it loads GGUF models and reads
their probabilities, which the tests cannot reach without a model. Its survivors
take more than 10 minutes to produce and nearly all of them are that code.

The script prints the survivors and killed mutants per file. It leaves out the
root `conftest.py`, which Diff mode also mutates when it changed: fermut has no
option to skip a file.

## When to Run

Run Diff mode after committing and before pushing, when the unpushed commits
change `__init__.py`, or `JevBackend`, `_Unanswered` or `_json_default` in
`jev_backend.py`.

Do not run it when the unpushed commits change only:

- tests, `conftest.py` or `pytest.ini`;
- `README.md`, `README.ja.md`, `CHANGELOG.md`, `docs/`, `examples/` or `images/`;
- the out-of-scope parts of `jev_backend.py` listed under Accepted Survivors.

Run Full mode once per release, before the release commit, and update the
baseline as described below.

ComfyUI-LLM-Session runs fermut on uncommitted changes, before committing.
ScriptFlow runs it after committing because the clone that keeps `api_key.txt`
out holds committed code only.

## Sorting Survivors

For each survivor, decide which of these it is:

- **A gap**: the mutant changes what a script, a node or the Jev backend does,
  and no test notices. Add a test named after the behavior it checks, such as
  `test_recursion_past_call_depth_limit_stops`.
- **Equivalent**: the mutant cannot change the result. For example `args[0]`
  becomes `args[-1]` where `args` always has one item. Leave it.
- **Message or log text**: the mutant changes only the wording of an error or a
  log line. Leave it, unless the wording is the behavior.
- **Out of scope**: see the accepted survivors below.

Do not add a test only to kill a mutant: a test that pins how the code is
written, rather than what it does, makes refactoring harder.

A survivor on any of these is always a gap, except one that changes only
message text:

- an entry of `_BLOCKED_AST_NODES` or `_BLOCKED_CALL_NAMES`;
- a check that rejects names or attributes starting with `__`, in
  `_validate_ast_tree` or in `_SafeScriptInterpreter`;
- the boundary of `_DEFAULT_MAX_STEPS`, `_DEFAULT_MAX_CALL_DEPTH`,
  `_MAX_RANGE_SIZE`, the loop iteration limit or the `strftime()` format length.

## Accepted Survivors

A full run of `__init__.py` as released in v1.3.5, with the tests of
2026-12-06, had 200 survivors of 2170 mutants (score 88.5%; 434 skipped by the
type check). They are of these kinds:

| Kind | Survivors | Why they stay |
| --- | ---: | --- |
| ComfyUI node definitions | 85 | `INPUT_TYPES` defaults and options, `CATEGORY`, display names and the `AnyType` wildcard only change what ComfyUI shows or connects. The names saved workflows depend on are tested in `tests/test_node_contract.py`. |
| Message and log text | 74 | Error and log wording. |
| Equivalent | 34 | For example `args[0]` becomes `args[-1]` where `args` has one item, a default argument that every caller passes, or a branch that no parsed script reaches. |
| Limit values | 6 | The tests check each limit at its boundary through the constant, not the number itself. A change to the numbers is recorded in `CHANGELOG.md` (AGENTS.md). |
| API key file name | 1 | Tests use a key file in a temporary directory and never read `api_key.txt`. |

A Diff run can also mutate the parts of `jev_backend.py` that need a model or
the TypeSafe API: the engines `LocalJev`, `ClefJev` and `TypeSafeJev`, and the
functions that list, load and unload models and compute their probabilities.
Their survivors are out of scope. The tests cannot reach that code without a
model or a real key; check it by hand in ComfyUI instead.

## Updating the Baseline

In a release, after the Full run:

1. Sort every survivor that is not of a kind in the table, or that makes a kind
   larger than its count. Add the tests for the gaps and run Full mode again.
2. When the counts or the kinds have changed, update the table and the sentence
   above it (version, date, counts and score) in the release commit.

A later full run that has more survivors than the table, or survivors of
another kind, has a gap to sort.
