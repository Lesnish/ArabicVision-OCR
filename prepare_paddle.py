"""Compatibility entry point. Prefer python -m training.prepare_paddle."""

if __name__ == "__main__":
    from runpy import run_module

    run_module("training.prepare_paddle", run_name="__main__", alter_sys=True)
