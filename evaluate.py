"""Compatibility entry point. Prefer python -m experiments.evaluate."""

if __name__ == "__main__":
    from runpy import run_module

    run_module("experiments.evaluate", run_name="__main__", alter_sys=True)
