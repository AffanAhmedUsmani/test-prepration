"""Backward-compatible launcher.

This file is intentionally tiny so existing run commands continue working while
the actual implementation lives in modular package files.
"""

from main import main


if __name__ == "__main__":
    raise SystemExit(main())
