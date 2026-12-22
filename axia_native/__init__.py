"""Axia Native — self-hosting Stage0→Stage1→Stage2 (Axia Core) e runtime C99."""
from __future__ import annotations

__version__ = "0.7.1"

from .selfhost import (  # noqa: F401
    DEFAULT_ENTRY,
    NATIVE_DIR,
    NativeCompileError,
    compile_c_to_exe,
    compile_source_to_c,
    compile_source_to_exe,
    compiler_bundle_source,
    ddc_report,
    ensure_stage0_c99,
    native_runtime_info,
    run_native_program,
    zig_executable,
)
