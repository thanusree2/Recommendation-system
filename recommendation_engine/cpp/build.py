"""Compile the native C++ backend and benchmark (OpenMP + SIMD enabled).

Usage (from project root)::

    .\\.venv\\Scripts\\python.exe -m recommendation_engine.cpp.build
    .\\.venv\\Scripts\\python.exe -m recommendation_engine.cpp.build --force
    .\\.venv\\Scripts\\python.exe -m recommendation_engine.cpp.build --vec-report

Compiler resolution order:
1. ``CXX`` environment variable
2. ``g++`` / ``clang++`` on ``PATH``
3. the portable MinGW-w64 bundled under ``tools/w64devkit``
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

CPP_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CPP_DIR.parents[1]
BUILD_DIR = CPP_DIR / "build"
EXE_SUFFIX = ".exe" if os.name == "nt" else ""

BASE_FLAGS = [
    "-O3",
    "-std=c++17",
    "-march=native",   # enable AVX/AVX2 etc. so SIMD loops vectorize
    "-fopenmp",        # OpenMP threads + `#pragma omp simd`
    "-Wall",
    "-Wextra",
]


def default_output() -> Path:
    return BUILD_DIR / f"recommend{EXE_SUFFIX}"


def benchmark_output() -> Path:
    return BUILD_DIR / f"benchmark{EXE_SUFFIX}"


def find_compiler() -> str | None:
    env_cxx = os.environ.get("CXX")
    if env_cxx and (Path(env_cxx).exists() or shutil.which(env_cxx)):
        return env_cxx

    for name in ("g++", "clang++"):
        found = shutil.which(name)
        if found:
            return found

    bundled = PROJECT_ROOT / "tools" / "w64devkit" / "bin" / f"g++{EXE_SUFFIX}"
    if bundled.exists():
        return str(bundled)
    return None


def _compile(
    source: Path,
    output: Path,
    *,
    force: bool,
    extra_flags: list[str] | None = None,
    capture_report: Path | None = None,
) -> Path:
    if not source.exists():
        raise FileNotFoundError(f"Missing C++ source: {source}")

    if (
        output.exists()
        and not force
        and output.stat().st_mtime >= source.stat().st_mtime
    ):
        return output

    compiler = find_compiler()
    if compiler is None:
        raise RuntimeError(
            "No C++ compiler found. Set CXX, add g++ to PATH, or place a "
            "portable compiler at tools/w64devkit/bin/g++.exe"
        )

    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    command = [compiler, *BASE_FLAGS, str(source), "-o", str(output)]
    if extra_flags:
        command[1:1] = extra_flags

    result = subprocess.run(command, capture_output=True, text=True)
    if capture_report is not None:
        capture_report.write_text(result.stderr, encoding="utf-8")
    if result.returncode != 0:
        raise RuntimeError(
            "C++ compilation failed:\n"
            f"command: {' '.join(command)}\n"
            f"stdout:\n{result.stdout}\n"
            f"stderr:\n{result.stderr}"
        )
    return output


def build_engine(force: bool = False, vec_report: bool = False) -> Path:
    """Compile ``recommend.cpp``; optionally save a vectorization report."""
    extra: list[str] = []
    report_path = BUILD_DIR / "vec_report.txt" if vec_report else None
    if vec_report:
        extra.append("-fopt-info-vec-optimized")
    return _compile(
        CPP_DIR / "recommend.cpp",
        default_output(),
        force=force,
        extra_flags=extra,
        capture_report=report_path,
    )


def build_benchmark(force: bool = False) -> Path:
    return _compile(
        CPP_DIR / "benchmark.cpp",
        benchmark_output(),
        force=force,
    )


def build_all(force: bool = False, vec_report: bool = False) -> dict[str, Path]:
    return {
        "recommend": build_engine(force=force, vec_report=vec_report),
        "benchmark": build_benchmark(force=force),
    }


def main() -> None:
    force = "--force" in sys.argv[1:]
    vec_report = "--vec-report" in sys.argv[1:]
    compiler = find_compiler()
    print(f"compiler: {compiler or 'NOT FOUND'}")
    outputs = build_all(force=force, vec_report=vec_report)
    for name, path in outputs.items():
        print(f"built {name}: {path}")
    if vec_report:
        report = BUILD_DIR / "vec_report.txt"
        vectorized = sum(
            1
            for line in report.read_text(encoding="utf-8", errors="ignore").splitlines()
            if "vectorized" in line.lower()
            and ("engine_core.hpp" in line or "recommend.cpp" in line)
        )
        print(f"vectorization report: {report} ({vectorized} vectorized lines)")
    if compiler:
        version = subprocess.run(
            [compiler, "--version"], capture_output=True, text=True
        )
        if version.returncode == 0:
            print(version.stdout.splitlines()[0])


if __name__ == "__main__":
    main()
