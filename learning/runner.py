"""Run a fresh, fuel-metered WebAssembly instance for each input."""
import os
from functools import lru_cache
from pathlib import Path
from threading import Lock

from django.core.exceptions import ValidationError
import wasmtime
from wasmtime.component import Component, Linker

_lock = Lock()
DEFAULT = Path(__file__).resolve().parent.parent / "sandbox" / "python.wasm"


@lru_cache(maxsize=1)
def _runtime():
    config = wasmtime.Config()
    config.consume_fuel = True
    config.cranelift_opt_level = "none"
    engine = wasmtime.Engine(config)
    try:
        module = Component.from_file(engine, os.getenv("QUEST_WASM", str(DEFAULT)))
    except (OSError, wasmtime.WasmtimeError) as exc:
        raise ValidationError("Python runtime unavailable. Rebuild the web image.") from exc
    return engine, module


def execute(source, data=""):
    if (not isinstance(source, str) or not source.strip() or len(source) > 8000
            or not isinstance(data, str) or len(data) > 1024 or "\0" in source + data):
        raise ValidationError("Enter a program up to 8000 characters and input up to 1024.")
    if not _lock.acquire(timeout=10):
        raise ValidationError("Python is busy. Please try again.")
    try:
        engine, module = _runtime()
        # No WASI, inherited environment, file handles, network or host functions.
        with wasmtime.Store(engine) as store, Linker(engine) as linker:
            store.set_limits(memory_size=64 << 20)
            store.set_fuel(50_000_000)
            instance = linker.instantiate(store, module)
            run = instance.get_func(store, "run")
            ok, output = run(store, source, data)
            run.post_return(store)
            if len(output) > 4096:
                return False, "Output limit exceeded."
            return ok, output
    except (wasmtime.WasmtimeError, wasmtime.Trap) as exc:
        # CPython tries to open the source file for syntax diagnostics.
        # The guest has no filesystem imports, so that operation traps.
        if "_PyErr_ProgramDecodedTextObject" in str(exc):
            return False, "SyntaxError: check indentation, punctuation and incomplete statements."
        if "fuel" in str(exc):
            return False, "Execution limit reached. Check for an infinite loop."
        return False, "Program stopped. Check memory usage and unsupported operations."
    finally:
        _lock.release()


def grade_program(source, tests):
    passed = 0
    for case in tests:
        ok, output = execute(source, case["stdin"])
        if ok and output.rstrip("\r\n") == case["stdout"].rstrip("\r\n"):
            passed += 1
    return {"source": source, "passed": passed, "total": len(tests)}
