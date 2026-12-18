"""Compatibility entry point. Prefer python -m experiments.bench_search."""

if __name__ == "__main__":
    from runpy import run_module

    run_module("experiments.bench_search", run_name="__main__", alter_sys=True)
