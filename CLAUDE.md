# CLAUDE.md

@AGENTS.md

`AGENTS.md` above holds the code rules a diff is checked against; jev-lint reads
only that file. This file holds how to work here and is read only by Claude.

## Environment

- Python: `C:\ComfyUI\comfyui_venv_sycl\Scripts\python.exe`. Do not create
  another virtual environment.
- Before importing `llama_cpp`, prepend the DLL directories to `PATH` for the
  current process (PowerShell 7):

  ```powershell
  $llamaDllDirs = @(
      'C:\ComfyUI\comfyui_venv_sycl\Lib\site-packages\llama_cpp\lib'
      'C:\ComfyUI\comfyui_venv_sycl\Lib\site-packages\llama_cpp\bin'
      'C:\ComfyUI\comfyui_venv_sycl\Library\bin'
  )
  $env:PATH = ($llamaDllDirs + $env:PATH) -join [IO.Path]::PathSeparator
  ```

- Never open, print or copy `api_key.txt`. It holds the user's real key.

## Verification

There are no automated tests. `jev_backend.py` imports `comfy` and
`folder_paths`, so the package cannot be imported outside ComfyUI without
stubbing them.

- For a sandbox change, check by hand that the scripts in the README's examples
  still run, and that the newly allowed or blocked construct behaves as
  intended. Also try at least one script that should still be rejected.
- Say which of these a human should check in ComfyUI: `MultiOutputScript`; `MultiOutputScript (Jev)` through the
  TypeSafe API (needs a real key) and through a local GGUF model; `centi`. Use `examples/example_workflow.json`.
- Never say manual validation was done unless the user did it.

## Writing Style

`CHANGELOG.md` and the READMEs describe changes from the user's side: what a
node now does and what the user sees, not the internal function names. Follow
the existing entries.

## Reporting

At the end of a code change, report what changed, what was checked and how,
the documentation updated or why none was needed, the manual checks above that
apply, remaining risks, and one recommended commit message following
`AGENTS.md`.
