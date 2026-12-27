"""Finds the app folders and turns their manifests into steps (Module IV).

At start-up every sub-folder of app/services/connectors/ that has a
manifest.py is loaded. Folders and files starting with "_" are helpers, not
apps. For each app the registry checks that every action, trigger and picker
that is switched on has its function in actions.py, so a typo fails at
start-up (and in the tests), not in the middle of a user's run.
"""

import importlib
import pkgutil
from collections.abc import Callable
from functools import cache
from types import ModuleType
from typing import Any

from app.models.node_types import FieldDef, NodeTypeDef
from app.services.connectors.manifest import AppManifest

PACKAGE = "app.services.connectors"


class ManifestError(RuntimeError):
    """An app folder doesn't match its manifest. Raised at start-up."""


@cache
def _load() -> dict[str, tuple[AppManifest, ModuleType]]:
    package = importlib.import_module(PACKAGE)
    found: dict[str, tuple[AppManifest, ModuleType]] = {}
    for info in pkgutil.iter_modules(package.__path__):
        if not info.ispkg or info.name.startswith("_"):
            continue
        manifest = getattr(importlib.import_module(f"{PACKAGE}.{info.name}.manifest"), "MANIFEST", None)
        if not isinstance(manifest, AppManifest):
            raise ManifestError(f"{info.name}/manifest.py must define MANIFEST = AppManifest(...)")
        if manifest.id != info.name:
            raise ManifestError(f"{info.name}/manifest.py says id={manifest.id!r}; it must match the folder name")
        code = importlib.import_module(f"{PACKAGE}.{info.name}.actions")
        _check(manifest, code)
        found[manifest.id] = (manifest, code)
    return dict(sorted(found.items(), key=lambda kv: kv[1][0].name.lower()))


def _check(manifest: AppManifest, code: ModuleType) -> None:
    missing = [a.name for a in manifest.actions if a.available and not callable(getattr(code, a.name, None))]
    # Event triggers are started by the app calling Droplet (Ifra's engine), so only poll triggers need code here.
    polls = [t for t in manifest.triggers if t.available and t.kind == "poll"]
    missing += [f"check_{t.name}" for t in polls if not callable(getattr(code, f"check_{t.name}", None))]
    missing += [f"list_{p.name}" for p in manifest.pickers if _picker_used(manifest, p.name) and not callable(getattr(code, f"list_{p.name}", None))]
    if missing:
        raise ManifestError(f"{manifest.id}/actions.py is missing: {', '.join(missing)}")


def _picker_used(manifest: AppManifest, picker: str) -> bool:
    """A picker needs its code only when a step that is switched on uses it."""
    source = f"{manifest.id}.{picker}"
    steps = [*manifest.actions, *manifest.triggers]
    return any(s.available and any(f.options_source == source for f in s.fields) for s in steps)


# ---- what the rest of the backend reads ------------------------------------------


def apps() -> dict[str, AppManifest]:
    """Every app, by id, sorted by name."""
    return {app_id: manifest for app_id, (manifest, _) in _load().items()}


def get_app(app_id: str) -> AppManifest | None:
    entry = _load().get(app_id)
    return entry[0] if entry else None


def function(app_id: str, name: str) -> Callable[..., Any] | None:
    entry = _load().get(app_id)
    return getattr(entry[1], name, None) if entry else None


def is_live(manifest: AppManifest) -> bool:
    """True when at least one of the app's steps is switched on."""
    return any(s.available for s in (*manifest.actions, *manifest.triggers))


def connection_field(app_name: str) -> FieldDef:
    return FieldDef(
        key="connection_id",
        label=f"{app_name} account",
        kind="connection",
        help=f"Leave as default to use your default {app_name} account.",
    )


def node_types(retry_fields: list[FieldDef]) -> tuple[list[NodeTypeDef], list[NodeTypeDef]]:
    """(triggers, actions) for the step catalogue, built from every manifest."""
    triggers: list[NodeTypeDef] = []
    actions: list[NodeTypeDef] = []
    for manifest in apps().values():
        account = connection_field(manifest.name)
        for t in manifest.triggers:
            triggers.append(
                NodeTypeDef(
                    type_id=f"trigger.{manifest.id}.{t.name}",
                    node_type="trigger",
                    label=t.label,
                    description=t.description,
                    provider=manifest.id,
                    action_name=t.name,
                    group="Start",
                    available=t.available,
                    fields=[account, *t.fields],
                    outputs=t.outputs,
                )
            )
        for a in manifest.actions:
            actions.append(
                NodeTypeDef(
                    type_id=f"action.{manifest.id}.{a.name}",
                    node_type="action",
                    label=a.label,
                    description=a.description,
                    provider=manifest.id,
                    action_name=a.name,
                    group=manifest.name,
                    available=a.available,
                    fields=[account, *a.fields, *retry_fields],
                    outputs=a.outputs,
                    supports_retry=True,
                )
            )
    return triggers, actions