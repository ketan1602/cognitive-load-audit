"""Feature arms: one sub-package per harness feature, each with an `arm.py` that defines
`ARM_NAME` and `run(scenario, family, provider, log, **kw) -> ArmOutput`, and optionally
`EXTRA_ARMS` (more named conditions of the same feature). They are discovered
here so adding a feature never edits a shared file."""

from __future__ import annotations

import importlib
import pkgutil


def discover() -> dict:
    found = {}
    for info in pkgutil.iter_modules(__path__):
        if not info.ispkg:
            continue
        try:
            module = importlib.import_module(f"{__name__}.{info.name}.arm")
        except ModuleNotFoundError as exc:  # the feature is not built or its extra is not installed
            if exc.name and exc.name.startswith(f"{__name__}.{info.name}"):
                continue
            raise
        found[module.ARM_NAME] = module.run
        found.update(getattr(module, "EXTRA_ARMS", {}))  # one feature, several named conditions
    return found
