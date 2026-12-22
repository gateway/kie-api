# Copyright 2026 Gateway. Noncommercial use. See repository LICENSE.
"""Market models sharing frame and reference fields."""

HAPPYWAN = frozenset({"happywan", "happywan-prime"})
SEEDANCE_ASSETS = frozenset({"seedance-2.5", "seedance-2.6"})
REFERENCE_TASK_MODELS = HAPPYWAN | {"seedance-2.6"}
FRAME_REFERENCE_MODELS = HAPPYWAN | SEEDANCE_ASSETS | {
    "seedance-2.0", "seedance-2.0-fast", "seedance-2.0-mini",
}
