"""Compatibility entry point. Prefer python -m training.check_data."""

if __name__ == "__main__":
    from runpy import run_module

    run_module("training.check_data", run_name="__main__", alter_sys=True)
