# Changelog

All notable changes to ComfyUI-ScriptFlow will be documented in this file.

## [1.3.9] - 2026-12-28

- `MultiOutputScript (Jev)` runs local d1-2B GGUF models, Liquid AI's open-weight decision model released after d1-3B
  - A GGUF whose `lfm3.decision.type` metadata is `lfm3-d1` (such as `LiquidAI/d1-2B-GGUF`) is asked in the prompt format stored in the GGUF, instead of the lettered-option approximation used for general local models
  - Prompts longer than 512 tokens no longer stop with `llama_decode failed` on this model
  - One forward pass for up to 16 questions about the same `state`; `jev.choice` and `jev.probabilities` take up to 255 options and `jev.score` takes 2 to 10 levels
  - Text only, with the `state` and the questions of one pass limited to 8,192 tokens
  - Needs a llama-cpp-python build that supports the model; tested with d1-2B Q8_0 and llama-cpp-python 0.4.11 on Windows (Intel Arc, SYCL build)
- Added d1-2B results to the technical report `docs/local-model-uncertainty/` (English and Japanese)
  - d1-2B answers yes to both a statement and its negation less often than d1-3B; percentage ranges for `jev.score` work in ascending order only

## [1.3.8] - 2026-12-28

- `MultiOutputScript (Jev)` always asks the TypeSafe API for `jev-1.16.0`, and no longer reads the environment variable `TYPESAFE_DEFAULT_MODEL`
  - The Comfy Registry's automated check flagged v1.3.6 for reading an environment variable
  - Setting the variable to use another Jev version, added in v1.3.6, no longer works

## [1.3.7] - 2026-12-28

- `MultiOutputScript (Jev)` runs local Nemotron 3.5 Decision GGUF models, NVIDIA's open-weight decision model
  - A GGUF whose `mistral3.decision.type` metadata is `nvidia-nemotron-decision` (such as `dbirks/NVIDIA-Nemotron-3.5-Decision-8B-GGUF`) is asked in the prompt format stored in the GGUF, instead of the lettered-option approximation used for general local models
  - Prompts longer than 512 tokens no longer stop with `llama_decode failed` on this model
  - One forward pass per question; `jev.choice` and `jev.probabilities` take 2 to 256 options and `jev.score` takes 2 to 256 levels
  - Text only, with the `state` and one question limited to 8,192 tokens
  - Needs a llama-cpp-python build with Nemotron Decision support; other builds stop with an error that says so
  - Tested with Nemotron 3.5 Decision 8B Q8_0 and llama-cpp-python 0.4.11 on Windows (Intel Arc, SYCL build); Linux and macOS are untested
- Added Nemotron 3.5 Decision 8B and d1-3B results to the technical report `docs/local-model-uncertainty/` (English and Japanese)
  - Nemotron's `jev.noul` values are low for uncertain statements; picking from six percentage ranges with `jev.score` shows the size of the probability from one question
  - d1-3B often answers yes to both a statement and its negation, and `jev.score` does not show the size of a probability

## [1.3.6] - 2026-12-28

- `MultiOutputScript (Jev)` runs local elephant-1 GGUF models, Base Labs' open-weight decision model
  - A GGUF whose `qwen35.decision.type` metadata is `openjev` (such as `NiCr42/elephant-1-decision-GGUF`) is asked in the prompt format elephant-1 was tuned on, instead of the lettered-option approximation used for general local models
  - Prompts longer than 512 tokens no longer stop with `llama_decode failed` on this model
  - Two forward passes per question, one for the `state` and one for the question; `jev.choice` and `jev.probabilities` take 2 to 26 options and `jev.score` takes 2 to 26 levels
  - Text only, with the `state` and one question limited to 8,192 tokens
  - Tested with elephant-1 Q8_0 and llama-cpp-python 0.4.11 on Windows (Intel Arc, SYCL build); Linux and macOS are untested
- `MultiOutputScript (Jev)` runs local Clef GGUF models again with llama-cpp-python 0.4.10 and later
  - These versions replaced the llama.cpp functions that Clef's decision head is read through, so every question to a Clef model stopped with `This llama-cpp-python build cannot run Clef models`
  - Older builds from 0.4.2 keep working, and the answers are the same apart from small rounding differences
  - Tested with Clef-Flash Q8_0 and llama-cpp-python 0.4.2, 0.4.10 and 0.4.11 on Windows (Intel Arc, SYCL build); Linux and macOS are untested
- `MultiOutputScript (Jev)` stops with an error when a local Clef model is asked an empty question or one with only whitespace
  - An empty question sent together with others could return a plausible but meaningless value, because its options were scored as options of the question before it; a question with only whitespace also returned a meaningless value
  - Other local models and the TypeSafe API are unchanged
- `MultiOutputScript (Jev)` asks the TypeSafe API for `jev-1.16.0`, TypeSafe's first long-term support model, instead of `jev-latest`
  - Answers no longer change when TypeSafe points `jev-latest` to a newer release; TypeSafe supports `jev-1.16.0` until at least December 16, 2028
  - `jev-latest` pointed to `jev-1.14.0` at the time of this change, so answers and probabilities can shift; check scripts with a tuned threshold
  - Set the environment variable `TYPESAFE_DEFAULT_MODEL` before starting ComfyUI to use another version, such as `jev-1.14.0` or `jev-latest`
  - The run summary in the console ends with the version that answered
- Added elephant-1 results to the technical report `docs/local-model-uncertainty/` (English and Japanese), with the scripts that measure a local model and calculate the results
  - elephant-1 also returns low `jev.noul` values for 50/50 statements; picking a percentage level with `jev.score` brings them near 0.5
- `README.md` and `README.ja.md` list the supported open-weight models in one table, with the GGUF and the llama-cpp-python version each one needs


## [1.3.5] - 2026-10-12

- The ComfyUI Registry archive no longer includes `docs/` and `images/` (added `.comfyignore`), which reduces it from about 3 MB to about 50 KB
  - No change to the nodes; 1.3.4 was uploaded to the Registry but stayed pending review, and this release republishes it
  - Both folders stay in the GitHub repository; in a Registry install, the README's demo image and the link to the technical report point to files that are not installed


## [1.3.4] - 2026-10-09

- `MultiOutputScript (Jev)` runs local d1 GGUF models, Liquid AI's open-weight decision model
  - A GGUF whose `lfm2.decision.type` metadata is `lfm2-d1` (such as `LiquidAI/d1-3B-GGUF`) is asked in the prompt format d1 was tuned on, and the answer is read from the next-token probabilities of its yes/no, option code, or digit reply, instead of the lettered-option approximation used for general local models
  - One forward pass per question; `jev.choice` and `jev.probabilities` take 2 to 26 options and `jev.score` takes 2 to 10 levels
  - Text only, with the `state` and one question limited to 8,192 tokens
  - Tested with d1-3B Q8_0 and the JamePeng fork of llama-cpp-python 0.4.2 on Windows (Intel Arc, SYCL build); Linux and macOS are untested
- Added a technical report, `docs/local-model-uncertainty/` (English and Japanese), on how Jev, Clef-Flash, and a general local model (Qwen3.5-9B) answer questions whose answer cannot be known
  - With a general local model, a low `jev.noul` value can mean "cannot say it is true" rather than "unlikely"
  - Asking about both a statement and its negation, or picking a percentage level with `jev.score`, separates the two; the report has the measurements, example scripts, and the statements and results as JSON
  - `README.md` and `README.ja.md` link to the report from the notes of `MultiOutputScript (Jev)`

## [1.3.3] - 2026-10-05

- `MultiOutputScript (Jev)` runs local Clef GGUF models, Cloudflare's open-weight decision model
  - A GGUF whose architecture is `clef` (llama.cpp native format, such as `ggml-org/Clef-Flash-GGUF`) is answered by the model's decision head instead of the lettered-option approximation used for general local models
  - Every question about one `state` is answered in one forward pass, so batched questions cost one pass per request
  - Needs the JamePeng fork of llama-cpp-python 0.4.2 or later; other local models keep working with older builds
  - Text only, with the `state` and all questions of a request limited to 8,192 tokens
  - Tested with Clef-Flash Q8_0 on Windows (Intel Arc, SYCL build); Linux and macOS are untested
- Added an application recipe to `README.md` and `README.ja.md` that checks a prompt enhancer's output against its system prompt with `MultiOutputScript (Jev)`
  - The script splits the system prompt into rules, asks Jev whether the output breaks each one in a single request, and reports a score and the rules that are likely broken
  - A second script for long system prompts checks the system prompt in parts of about 1,000 characters, staying under the script step limit


## [1.3.2] - 2026-10-03

- `MultiOutputScript (Jev)` batches questions without script changes
  - Questions are queued while the script runs; the run stops when the script first uses an answer's value, the queued questions are sent, and the script reruns from the start with the answers
  - Questions about the same `state` are sent in one request (one TypeSafe `system_one` call with several questions); requests for different states are sent in parallel with the TypeSafe API and one after another with a local model
  - Storing an answer, passing it to a user-defined function, or calling `float()` on it does not stop the run
  - Scripts ask the same questions and produce the same outputs as before; each rerun starts from the same `random` state and time
- Changed `max_jev_calls` to limit requests instead of questions; a run stops with an error before sending requests that would exceed it
- `MultiOutputScript (Jev)` prints `[ComfyUI-ScriptFlow] Jev requests: N, states: S, questions: Q, responses: M` to the console after each run, including runs that end with an error
  - Questions answered from the run's cache are not counted
- Set the `httpx2` and `typesafe_sdk` loggers to WARNING when `typesafe-sdk` is installed, removing two INFO lines per TypeSafe API request
- `datetime.datetime.now()` and `datetime.date.today()` return the time the run started in both script nodes, so repeated calls in one script return the same value


## [1.3.1] - 2026-09-29

- Fixed ComfyUI Registry publishing of 1.3.0
  - The Registry's automated dynamic-execution scan flagged the local Jev backend because it called the llama-cpp-python evaluation helper, whose method name matches Python's built-in code evaluation
  - The local backend now decodes the prompt with `llama_batch_init` / `llama_decode` / `llama_batch_free` directly; answers and probabilities are unchanged
  - Local models are loaded with `n_batch` equal to the 8192-token context so a whole prompt is decoded in one call


## [1.3.0] - 2026-09-29

- Added `MultiOutputScript (Jev)` node (`utils`)
  - Same inputs, outputs, and script rules as `MultiOutputScript`, plus a `jev` namespace that answers typed questions about text
  - `jev.yes(state, question[, threshold])`, `jev.noul(state, question)`, `jev.choice(state, question, options)`, `jev.probabilities(state, question, options)`, and `jev.score(state, question, levels)`
  - Using a `jev.noul()` probability directly as a condition raises an error instead of always being true
  - Identical questions within a run are asked only once; `max_jev_calls` limits API requests or model evaluations per run
  - Default script picks one of eight aspect ratios for the prompt in `in_text_1`, sizes it to the megapixels in `in_value_1`, and lists every ratio's probability in `out_text_1`

- Added two backends selected by the `model` input; scripts are the same for both
  - `TypeSafe API`: asks TypeSafe AI's Jev through the optional `typesafe-sdk` package, with the API key read from `api_key.txt` in the node's installation directory on every run
  - Local GGUF models as a fallback when the Jev API is not available: models under `models/LLM` and `models/text_encoders`, including paths registered in `extra_model_paths.yaml` on other drives
  - The local backend reads the decision from next-token probabilities of lettered options in one forward pass through the optional `llama-cpp-python` package, adapted from SemIf (OpenJev, MIT License); no text is generated and nothing is sent over the network
  - The local model is loaded on the first `jev` question of a run and always unloaded when the run ends, freeing VRAM on CUDA, Intel XPU, and other ComfyUI devices

- Kept `MultiOutputScript` and `centi` unchanged
  - `jev` is not available in `MultiOutputScript`, which still makes no network requests and loads no models
  - Existing nodes do not require `typesafe-sdk` or `llama-cpp-python`

- Added `api_key.txt` to `.gitignore`
- Moved release notes from `README.md` to `CHANGELOG.md`
- Replaced the README demo with a `MultiOutputScript (Jev)` demo at the top of the README


## [1.2.0] - 2026-05-31

- Replaced direct Python execution with a safe AST interpreter for ComfyUI Registry compatibility.
- Added Python-subset support for helper functions, loops, dictionaries, lists, string methods, f-strings, `random`, `datetime`, and `math`.
- Replaced trace-based timeout handling with step and loop limits.
- Kept existing `MultiOutputScript` inputs and outputs unchanged.


## [1.1.1] - 2026-04-06

- Added safe-mode AST validation before script execution.
- Blocked unsafe syntax (`Import`, `ImportFrom`, `Global`, `Nonlocal`, `ClassDef`, `Try`, `With`, `AsyncWith`).
- Blocked unsafe dynamic execution, file/input access, namespace inspection, and dynamic attribute mutation calls.
- Added execution timeout guard (`1.5s` default) to stop runaway scripts.
- Updated security notes for trusted-workflow usage.


## [1.1.0] - 2026-04-03

Added `centi` node (`utils`).
- Minimal connector-only utility node.
- Three optional integer inputs: `int_1`, `int_2`, `int_3`.
- Three float outputs: `float_1`, `float_2`, `float_3`.
- Each connected input is converted by `int_n / 100`; unconnected inputs return `None`.


## [1.0.1] - 2026-04-01

- Improved documentation and project metadata.


## [1.0.0] - 2026-03-31

- Initial release
