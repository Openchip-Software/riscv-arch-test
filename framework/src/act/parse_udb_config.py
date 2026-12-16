##################################
# parse_udb_config.py
#
# jcarlin@hmc.edu 6 Sept 2025
# SPDX-License-Identifier: Apache-2.0
#
# Parse UDB configuration file
##################################

from __future__ import annotations

import importlib.metadata
import json
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING

import riscv_udb
from rich import print as rprint
from rich.console import Console
from riscv_udb.generators import generate_config_header
from riscv_udb.resources import package_data_root
from ruamel.yaml import YAML

from act.build import build
from act.build_cache import BuildCache
from act.build_types import BuildTask, PythonAction

if TYPE_CHECKING:
    from act.config import Config


# Databases by overlay directory. The database without an overlay is shared by riscv_udb itself.
_overlay_databases: dict[Path, riscv_udb.Database] = {}


def udb_database(overlay: Path | None, workers: int = 1) -> riscv_udb.Database:
    """Return the bundled UDB database, with `overlay` applied if it is not None."""
    if overlay is None:
        return riscv_udb.Database.bundled(workers=workers)
    if overlay not in _overlay_databases:
        _overlay_databases[overlay] = riscv_udb.Database.bundled(overlays=[overlay], workers=workers)
    return _overlay_databases[overlay]


def udb_version() -> str:
    """Return the riscv-udb version, followed by its source URL if it was not installed from an index."""
    dist = importlib.metadata.distribution("riscv-udb")
    direct_url = dist.read_text("direct_url.json")
    if direct_url is None:
        return dist.version
    return f"{dist.version} {json.loads(direct_url)['url']}"


def arch_overlay_dir(udb_config_file: Path) -> Path | None:
    """Return the overlay directory that the config's `arch_overlay` names, or None if it names none.

    The name is a directory relative to the config file, or an overlay that riscv-udb bundles
    under spec/custom/isa.
    """
    overlay = YAML(typ="safe", pure=True).load(udb_config_file.read_text()).get("arch_overlay")
    if overlay is None:
        return None
    local = udb_config_file.parent / str(overlay)
    if local.is_dir():
        return local.resolve()
    bundled = Path(str(package_data_root())) / "spec" / "custom" / "isa" / str(overlay)
    if bundled.is_dir():
        return bundled
    raise FileNotFoundError(f"{udb_config_file}: arch_overlay {overlay!r} is not a directory or a bundled overlay")


def overlay_files(overlay: Path | None) -> tuple[Path, ...]:
    """Return the files of an overlay directory, so that a change to the overlay makes the UDB outputs stale."""
    if overlay is None:
        return ()
    return tuple(sorted(p for p in overlay.rglob("*") if p.is_file() and "__pycache__" not in p.parts))


def write_udb_outputs(udb_config_file: Path, env_dir: Path, udb_version: str, overlay: Path | None = None) -> None:
    """Configure UDB for one config and write its C header, SystemVerilog header and extension list.

    udb_version is only in the args so that a new UDB version makes the outputs stale.
    overlay is the config's arch_overlay directory, or None.
    """
    arch = udb_database(overlay).configure(udb_config_file)
    # generate_config_header runs arch.check() and fails if the config is not valid.
    (env_dir / "rvtest_config.h").write_text(generate_config_header(arch, "c"))
    (env_dir / "rvtest_config.svh").write_text(generate_config_header(arch, "sv"))
    (env_dir / "extensions.txt").write_text("".join(f"{ext.name}\n" for ext in arch.possible_extensions))


def prepare_dut_outputs(configs: list[Config], workdir: Path, jobs: int, verbose: bool) -> None:
    """Generate every UDB-derived file (extensions.txt, rvtest_config.{h,svh})
    for every config, using the same `build()` DAG executor as the main
    pipeline. Each config has one BuildTask for its three UDB-derived files.
    """
    if not configs:
        return

    tasks: list[BuildTask] = []
    overlays: dict[Path, Path | None] = {}
    version = udb_version()
    for cfg in configs:
        env_dir = workdir / cfg.name / "env"
        overlay = arch_overlay_dir(cfg.udb_config)
        args = (cfg.udb_config, env_dir, version) if overlay is None else (cfg.udb_config, env_dir, version, overlay)
        task = BuildTask(
            outputs=(env_dir / "rvtest_config.h", env_dir / "rvtest_config.svh", env_dir / "extensions.txt"),
            action=PythonAction(write_udb_outputs, args),
            extra_inputs=(cfg.udb_config, *overlay_files(overlay)),
            label=f"UDB outputs ({cfg.name})",
        )
        tasks.append(task)
        overlays[task.key] = overlay

    start = time.monotonic()
    # Load each database that an out-of-date task needs. Load it before build() starts its
    # threads, because the parallel load starts worker processes.
    needed = BuildCache(workdir, {task.key: task for task in tasks}).needed_tasks()
    for overlay in dict.fromkeys(overlays[key] for key in needed):
        label = "UDB" if overlay is None else f"UDB with overlay {overlay.name}"
        with Console(stderr=True).status(f"[cyan]Loading {label}..."):
            udb_database(overlay, workers=max(jobs, 1))
    # The UDB tasks are CPU-bound Python, so threads only compete for the GIL. Run them one at a time.
    result = build(tasks, jobs=1, cache_root=workdir, verbose=verbose, phase_label="Preparing DUT configs")
    elapsed = time.monotonic() - start

    if result.errors:
        rprint(f"[bold red]✗ DUT prep failed:[/] {result.failed} task(s)", file=sys.stderr)
        sys.exit(1)

    n = len(configs)
    suffix = "all up to date" if result.succeeded == 0 else f"in {elapsed:.1f}s"
    rprint(f"[bold green]✓ DUT configs prepared:[/] {n} config{'s' if n != 1 else ''} {suffix}")


def get_config_params(udb_config_file: Path) -> dict[str, int | bool | str | list[int | str | bool]]:
    yaml = YAML(typ="safe", pure=True)
    udb_config = yaml.load(udb_config_file.read_text())
    config_params = udb_config["params"]
    return config_params


def get_implemented_extensions(extension_list_file: Path) -> frozenset[str]:
    return frozenset(extension_list_file.read_text().splitlines())


# TODO: Generate Sail config file from UDB
