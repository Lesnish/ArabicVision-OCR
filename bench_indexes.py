"""Compatibility entry point. Prefer python -m experiments.bench_indexes."""

if __name__ == "__main__":
    from runpy import run_module

    run_module("experiments.bench_indexes", run_name="__main__", alter_sys=True)
