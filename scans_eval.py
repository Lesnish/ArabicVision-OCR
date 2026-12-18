"""Compatibility entry point. Prefer python -m experiments.scans_eval."""

if __name__ == "__main__":
    from runpy import run_module

    run_module("experiments.scans_eval", run_name="__main__", alter_sys=True)
