"""Compatibility entry point. Prefer python -m experiments.pages_eval."""

if __name__ == "__main__":
    from runpy import run_module

    run_module("experiments.pages_eval", run_name="__main__", alter_sys=True)
