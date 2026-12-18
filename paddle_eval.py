"""Compatibility entry point. Prefer python -m experiments.paddle_eval."""

if __name__ == "__main__":
    from runpy import run_module

    run_module("experiments.paddle_eval", run_name="__main__", alter_sys=True)
