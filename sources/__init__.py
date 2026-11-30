"""Registry of source adapters, keyed by each module's SYSTEM."""

import importlib
from types import ModuleType

ADAPTER_NAMES = ("greenhouse", "lever", "ashby", "workday", "saramin", "feed")


def load_systems(names=ADAPTER_NAMES) -> dict[str, ModuleType]:
    """Import each adapter that exists. Only a missing adapter is skipped;
    any other import failure propagates so a broken adapter is never hidden."""
    systems: dict[str, ModuleType] = {}
    for name in names:
        full = f"{__name__}.{name}"
        try:
            module = importlib.import_module(full)
        except ModuleNotFoundError as exc:
            if exc.name == full:
                continue
            raise
        systems[module.SYSTEM] = module
    return systems


SYSTEMS: dict[str, ModuleType] = load_systems()
