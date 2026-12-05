import importlib.util
import sys
import types
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


def _stub_comfyui_modules():
    # jev_backend imports these at module level but only calls them when a local
    # model is listed or loaded, which the sandbox tests never do.
    if "comfy.model_management" not in sys.modules:
        comfy = types.ModuleType("comfy")
        comfy.model_management = types.ModuleType("comfy.model_management")
        sys.modules["comfy"] = comfy
        sys.modules["comfy.model_management"] = comfy.model_management
    if "folder_paths" not in sys.modules:
        folder_paths = types.ModuleType("folder_paths")
        folder_paths.models_dir = ""
        folder_paths.get_folder_paths = lambda _key: []
        sys.modules["folder_paths"] = folder_paths
    # An empty llama_cpp makes jev_backend take its "not installed" path, so the
    # tests do not need the llama.cpp DLLs on PATH.
    sys.modules.setdefault("llama_cpp", types.ModuleType("llama_cpp"))


@pytest.fixture(scope="session")
def scriptflow():
    """The repository's ComfyUI package, imported as `scriptflow`."""
    _stub_comfyui_modules()
    spec = importlib.util.spec_from_file_location(
        "scriptflow", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["scriptflow"] = module
    spec.loader.exec_module(module)
    return module
