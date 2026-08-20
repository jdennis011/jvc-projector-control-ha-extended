"""Additional JVC projector commands not implemented by pyjvcprojector.

Defining a jvcprojector Command subclass registers it with the library's
command registry, making it usable with device.get()/set().
"""

from __future__ import annotations

from typing import Final

from jvcprojector.command.base import Command, Parameter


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
