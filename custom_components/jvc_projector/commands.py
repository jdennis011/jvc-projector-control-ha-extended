"""Additional JVC projector commands not implemented by pyjvcprojector.

Defining a jvcprojector Command subclass registers it with the library's
command registry, making it usable with device.get()/set().
"""

from __future__ import annotations

import asyncio
from typing import Final

from jvcprojector.command.base import Command, Parameter
from jvcprojector.device import END, HEAD_ACK, HEAD_REF, Device
from jvcprojector.error import JvcProjectorError, JvcProjectorReadWriteTimeoutError


class NameParameter(Parameter):
    """A 10 byte space-padded ASCII name (PDF section 4.10.4 'Special10')."""

    size = 10

    def ref(self, cmd: Command, value: str) -> str:
        """Convert a native projector value to a human readable value."""
        return value.strip("\x00 ")

    def op(self, cmd: Command, value: str) -> str:
        """Convert a human readable value to a native projector value."""
        return value[: self.size].ljust(self.size)

    def describe(self) -> str:
        """Return a descriptive representation of the parameter."""
        return f"{self.size} character name"


class InstallationMode1Name(Command):
    """Name of Installation Mode (lens memory) 1."""

    code = "INM1"
    reference = True
    operation = True
    parameter = NameParameter()


class InstallationMode2Name(Command):
    """Name of Installation Mode (lens memory) 2."""

    code = "INM2"
    reference = True
    operation = True
    parameter = NameParameter()


class InstallationMode3Name(Command):
    """Name of Installation Mode (lens memory) 3."""

    code = "INM3"
    reference = True
    operation = True
    parameter = NameParameter()


class InstallationMode4Name(Command):
    """Name of Installation Mode (lens memory) 4."""

    code = "INM4"
    reference = True
    operation = True
    parameter = NameParameter()


class InstallationMode5Name(Command):
    """Name of Installation Mode (lens memory) 5."""

    code = "INM5"
    reference = True
    operation = True
    parameter = NameParameter()


class InstallationMode6Name(Command):
    """Name of Installation Mode (lens memory) 6."""

    code = "INM6"
    reference = True
    operation = True
    parameter = NameParameter()


class InstallationMode7Name(Command):
    """Name of Installation Mode (lens memory) 7."""

    code = "INM7"
    reference = True
    operation = True
    parameter = NameParameter()


class InstallationMode8Name(Command):
    """Name of Installation Mode (lens memory) 8."""

    code = "INM8"
    reference = True
    operation = True
    parameter = NameParameter()


class InstallationMode9Name(Command):
    """Name of Installation Mode (lens memory) 9."""

    code = "INM9"
    reference = True
    operation = True
    parameter = NameParameter()


class InstallationMode10Name(Command):
    """Name of Installation Mode (lens memory) 10."""

    code = "INMA"
    reference = True
    operation = True
    parameter = NameParameter()


# Name (INM*) reference queries respond with the ack followed by the raw
# name bytes only - no "@" response header and no newline terminator (verified
# on a DLA-NZ7/B5A3). The library's Device._send expects a framed, newline
# terminated response, so patch in a raw fixed-size read for name commands.
_original_send = Device._send


async def _send_with_raw_ref(self: Device, cmd: Command) -> None:
    """Send a command, handling headerless fixed-size name responses."""
    parameter = cmd._parameter  # noqa: SLF001
    if not cmd.is_ref or not isinstance(parameter, NameParameter):
        await _original_send(self, cmd)
        return

    if not self._conn.is_connected():  # noqa: SLF001
        await self._connect()  # noqa: SLF001

    code = cmd.code.encode()
    await self._conn.write(HEAD_REF + code + END)  # noqa: SLF001

    try:
        data = await self._conn.readline()  # noqa: SLF001
    except asyncio.TimeoutError as e:
        raise JvcProjectorReadWriteTimeoutError(
            f"Read timeout for command {cmd.name} ({cmd.code})"
        ) from e

    if not data.startswith(HEAD_ACK + code[0:2]):
        raise JvcProjectorError(
            f"Invalid ack '{data!r}' for command {cmd.name} ({cmd.code})"
        )

    value = b""
    while len(value) < parameter.size:
        try:
            chunk = await self._conn.read(parameter.size - len(value))  # noqa: SLF001
        except asyncio.TimeoutError as e:
            raise JvcProjectorReadWriteTimeoutError(
                f"Read timeout for command {cmd.name} ({cmd.code}) response"
            ) from e
        if not chunk:
            raise JvcProjectorError(
                f"Connection closed reading {cmd.name} ({cmd.code}) response"
            )
        value += chunk

    cmd.ref_value = value.decode(errors="replace")
    cmd.ack = True


Device._send = _send_with_raw_ref  # noqa: SLF001


# Maps InstallationMode values (e.g. "memory-1") to their name command
INSTALLATION_MODE_NAME_COMMANDS: Final[dict[str, type[Command]]] = {
    "memory-1": InstallationMode1Name,
    "memory-2": InstallationMode2Name,
    "memory-3": InstallationMode3Name,
    "memory-4": InstallationMode4Name,
    "memory-5": InstallationMode5Name,
    "memory-6": InstallationMode6Name,
    "memory-7": InstallationMode7Name,
    "memory-8": InstallationMode8Name,
    "memory-9": InstallationMode9Name,
    "memory-10": InstallationMode10Name,
}
