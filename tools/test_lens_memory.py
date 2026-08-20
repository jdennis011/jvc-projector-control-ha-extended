"""Test lens memory (installation mode) behavior against a real projector.

Usage:
    python tools/test_lens_memory.py <ip> [--password PASS] [--load N] [--names]

Without --load, prints the model and current lens memory. With --load N
(1-10), loads that lens memory, times how long the projector takes to ack,
then polls until the projector reports the new memory as active. With
--names, also reads the user-defined name of each lens memory (INM1-INMA).

Requires: pip install pyjvcprojector==2.0.3
"""

from __future__ import annotations

import argparse
import asyncio
import importlib.util
from pathlib import Path
import sys
from time import monotonic

from jvcprojector import (
    JvcProjector,
    JvcProjectorError,
    JvcProjectorTimeoutError,
    command as cmd,
)


def _load_commands_module():
    """Load the integration's extra commands without polluting sys.path.

    (Adding the integration directory to sys.path would shadow the stdlib
    `select` module with the integration's select.py.)
    """
    path = (
        Path(__file__).resolve().parents[1]
        / "custom_components"
        / "jvc_projector"
        / "commands.py"
    )
    spec = importlib.util.spec_from_file_location("jvc_projector_commands", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


INSTALLATION_MODE_NAME_COMMANDS = _load_commands_module().INSTALLATION_MODE_NAME_COMMANDS

# Cover the full worst-case lens move
cmd.InstallationMode.operation_timeout = 90.0

CONFIRM_TIMEOUT = 120.0
CONFIRM_INTERVAL = 2.0


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ip", help="Projector IP address")
    parser.add_argument("--password", default=None, help="Network password if set")
    parser.add_argument(
        "--load", type=int, choices=range(1, 11), metavar="N",
        help="Load lens memory N (1-10)",
    )
    parser.add_argument(
        "--names", action="store_true",
        help="Read the user-defined name of each lens memory",
    )
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging")
    args = parser.parse_args()

    if args.verbose:
        import logging

        logging.basicConfig(level=logging.DEBUG)

    projector = JvcProjector(args.ip, password=args.password)

    print(f"Connecting to {args.ip} ...")
    await projector.connect()
    print(f"Model: {projector.model} (spec {projector.spec})")

    power = await projector.get(cmd.Power)
    print(f"Power: {power}")
    if power != cmd.Power.ON:
        print("Projector must be fully on to control the lens; aborting.")
        await projector.disconnect()
        return 1

    current = await projector.get(cmd.InstallationMode)
    print(f"Current lens memory: {current}")

    if args.names:
        print("Lens memory names:")
        for memory, name_command in INSTALLATION_MODE_NAME_COMMANDS.items():
            try:
                name = await projector.get(name_command)
                print(f"  {memory}: {name!r}")
            except JvcProjectorError as err:
                print(f"  {memory}: error ({err})")

    if args.load is None:
        await projector.disconnect()
        return 0

    target = f"memory-{args.load}"
    if current == target:
        print(f"Already in {target}; nothing to do.")
        await projector.disconnect()
        return 0

    print(f"Loading {target} ... (this can take up to a minute)")
    start = monotonic()
    try:
        await projector.set(cmd.InstallationMode, target)
        print(f"Ack received after {monotonic() - start:.1f}s")
    except JvcProjectorTimeoutError:
        print(f"Ack timed out after {monotonic() - start:.1f}s; confirming by read-back")

    deadline = monotonic() + CONFIRM_TIMEOUT
    while True:
        try:
            current = await projector.get(cmd.InstallationMode)
            print(f"  [{monotonic() - start:5.1f}s] reports {current}")
            if current == target:
                break
        except JvcProjectorError as err:
            print(f"  [{monotonic() - start:5.1f}s] busy ({err})")
        if monotonic() >= deadline:
            print("Timed out waiting for confirmation")
            await projector.disconnect()
            return 1
        await asyncio.sleep(CONFIRM_INTERVAL)

    print(f"Lens memory change confirmed complete in {monotonic() - start:.1f}s")
    await projector.disconnect()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
