"""Compatibility entry point. Prefer python -m experiments.compare_adapt."""

if __name__ == "__main__":
    from runpy import run_module

    run_module("experiments.compare_adapt", run_name="__main__", alter_sys=True)
