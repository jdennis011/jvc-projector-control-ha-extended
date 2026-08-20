"""Test powering the projector on (or off) and monitor until it settles.

Usage:
    python tools/test_power.py <ip> [--password PASS] [--off]

Turns the projector on and polls the power state until it reports fully on
(warming can take 30-60s). With --off, powers it off and waits through
cooling until it reports standby.

Requires: pip install pyjvcprojector==2.0.3
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from time import monotonic

from jvcprojector import (
    JvcProjector,
    JvcProjectorError,
    command as cmd,
)

SETTLE_TIMEOUT = 180.0
POLL_INTERVAL = 3.0


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ip", help="Projector IP address")
    parser.add_argument("--password", default=None, help="Network password if set")
    parser.add_argument(
        "--off", action="store_true", help="Power off instead of on"
    )
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging")
    args = parser.parse_args()

    if args.verbose:
        import logging

        logging.basicConfig(level=logging.DEBUG)

    target = cmd.Power.STANDBY if args.off else cmd.Power.ON
    request = cmd.Power.OFF if args.off else cmd.Power.ON

    projector = JvcProjector(args.ip, password=args.password)

    print(f"Connecting to {args.ip} ...")
    await projector.connect()
    print(f"Model: {projector.model} (spec {projector.spec})")

    power = await projector.get(cmd.Power)
    print(f"Power: {power}")

    if power == target:
        print(f"Projector is already {target}; nothing to do.")
        await projector.disconnect()
        return 0

    print(f"Sending power {'off' if args.off else 'on'} ...")
    start = monotonic()
    await projector.set(cmd.Power, request)

    deadline = monotonic() + SETTLE_TIMEOUT
    while True:
        try:
            power = await projector.get(cmd.Power)
            print(f"  [{monotonic() - start:5.1f}s] power: {power}")
            if power == target:
                break
            if power == cmd.Power.ERROR:
                print("Projector reported an error state")
                await projector.disconnect()
                return 1
        except JvcProjectorError as err:
            print(f"  [{monotonic() - start:5.1f}s] busy ({err})")
        if monotonic() >= deadline:
            print(f"Timed out waiting for projector to reach {target}")
            await projector.disconnect()
            return 1
        await asyncio.sleep(POLL_INTERVAL)

    print(f"Projector is {target} after {monotonic() - start:.1f}s")
    await projector.disconnect()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
