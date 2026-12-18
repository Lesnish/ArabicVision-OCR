"""Compatibility entry point. Prefer python -m training.train."""

if __name__ == "__main__":
    from runpy import run_module

    run_module("training.train", run_name="__main__", alter_sys=True)
