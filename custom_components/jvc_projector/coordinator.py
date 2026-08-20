"""Data update coordinator for the jvc_projector integration."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
from typing import TYPE_CHECKING, Any

from jvcprojector import (
    JvcProjector,
    JvcProjectorError,
    JvcProjectorTimeoutError,
    command as cmd,
)

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .commands import INSTALLATION_MODE_NAME_COMMANDS
from .const import NAME

if TYPE_CHECKING:
    from jvcprojector import Command


_LOGGER = logging.getLogger(__name__)

INTERVAL_SLOW = timedelta(seconds=10)
INTERVAL_FAST = timedelta(seconds=5)

CORE_COMMANDS: tuple[type[Command], ...] = (
    cmd.Power,
    cmd.Signal,
    cmd.Input,
    cmd.LightTime,
)

# Commands whose state is meaningful without an active video signal and should
# be polled whenever the projector is on
SIGNAL_INDEPENDENT_COMMANDS: tuple[type[Command], ...] = (cmd.InstallationMode,)

TRANSLATIONS = str.maketrans({"+": "p", "%": "p", ":": "x"})

TIMEOUT_RETRIES = 12
TIMEOUT_SLEEP = 1

type JVCConfigEntry = ConfigEntry[JvcProjectorDataUpdateCoordinator]


class JvcProjectorDataUpdateCoordinator(DataUpdateCoordinator[dict[str, str]]):
    """Data update coordinator for the JVC Projector integration."""

    config_entry: JVCConfigEntry

    def __init__(
        self, hass: HomeAssistant, config_entry: JVCConfigEntry, device: JvcProjector
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass=hass,
            logger=_LOGGER,
            config_entry=config_entry,
            name=NAME,
            update_interval=INTERVAL_SLOW,
        )

        self.device: JvcProjector = device

        if TYPE_CHECKING:
            assert config_entry.unique_id is not None
        self.unique_id = config_entry.unique_id

        self.capabilities = self.device.capabilities()

        self.state: dict[type[Command], str] = {}

        self.lens_moving: bool = False

        self.lens_memory_names: dict[str, str] = {}
        self._names_fetched = False

    def set_lens_moving(self, moving: bool) -> None:
        """Set the lens moving state and notify entities."""
        if self.lens_moving != moving:
            self.lens_moving = moving
            self.async_update_listeners()

    async def _async_update_data(self) -> dict[str, Any]:
        """Update state with the current value of a command."""
        commands: set[type[Command]] = set(self.async_contexts())
        commands = commands.difference(CORE_COMMANDS)

        last_timeout: JvcProjectorTimeoutError | None = None

        for _ in range(TIMEOUT_RETRIES):
            try:
                new_state = await self._get_device_state(commands)
                break
            except JvcProjectorTimeoutError as err:
                # Timeouts are expected when the projector loses signal and ignores commands for a brief time.
                last_timeout = err
                await asyncio.sleep(TIMEOUT_SLEEP)
        else:
            raise UpdateFailed(str(last_timeout)) from last_timeout

        # Clear state on signal loss
        if (
            new_state.get(cmd.Signal) == cmd.Signal.NONE
            and self.state.get(cmd.Signal) != cmd.Signal.NONE
        ):
            self.state = {k: v for k, v in self.state.items() if k in CORE_COMMANDS}

        # Update state with new values
        for k, v in new_state.items():
            self.state[k] = v

        if self.state[cmd.Power] != cmd.Power.STANDBY:
            self.update_interval = INTERVAL_FAST
        else:
            self.update_interval = INTERVAL_SLOW

        return {k.name: v for k, v in self.state.items()}

    async def _get_device_state(
        self, commands: set[type[Command]]
    ) -> dict[type[Command], str]:
        """Get the current state of the device."""
        new_state: dict[type[Command], str] = {}
        deferred_commands: list[type[Command]] = []

        power = await self._update_command_state(cmd.Power, new_state)

        if power == cmd.Power.ON:
            # Fetch lens memory names on the first update after power on so
            # renames made on the projector are picked up each session
            if not self._names_fetched or self.state.get(cmd.Power) != cmd.Power.ON:
                await self._update_lens_memory_names()

            signal = await self._update_command_state(cmd.Signal, new_state)
            await self._update_command_state(cmd.Input, new_state)
            await self._update_command_state(cmd.LightTime, new_state)

            if signal == cmd.Signal.SIGNAL:
                for command in commands:
                    if command.depends:
                        # Command has dependencies so defer until below
                        deferred_commands.append(command)
                    else:
                        await self._update_command_state(command, new_state)

                # Deferred commands should have had dependencies met above
                for command in deferred_commands:
                    depend_command, depend_values = next(iter(command.depends.items()))
                    value: str | None = None
                    if depend_command in new_state:
                        value = new_state[depend_command]
                    elif depend_command in self.state:
                        value = self.state[depend_command]
                    if value and value in depend_values:
                        await self._update_command_state(command, new_state)
            else:
                for command in commands:
                    if command in SIGNAL_INDEPENDENT_COMMANDS:
                        try:
                            await self._update_command_state(command, new_state)
                        except JvcProjectorError as err:
                            _LOGGER.debug(
                                "Failed to poll %s without signal: %s",
                                command.name,
                                err,
                            )

        elif self.state.get(cmd.Signal) != cmd.Signal.NONE:
            new_state[cmd.Signal] = cmd.Signal.NONE

        return new_state

    async def _update_lens_memory_names(self) -> None:
        """Fetch the user-defined lens memory (installation mode) names."""
        if not self.supports(cmd.InstallationMode):
            self._names_fetched = True
            return

        # Only fetch names for memories the model supports
        memories = self.get_options_map(cmd.InstallationMode.name)

        names: dict[str, str] = {}
        for memory, command in INSTALLATION_MODE_NAME_COMMANDS.items():
            if memory not in memories:
                continue
            try:
                name = await self.device.get(command)
            except JvcProjectorTimeoutError:
                raise
            except JvcProjectorError as err:
                # Give up until the next power on rather than retrying (and
                # warning) on every update
                _LOGGER.warning("Failed to get lens memory names: %s", err)
                self._names_fetched = True
                return
            if name:
                names[memory] = name

        self.lens_memory_names = names
        self._names_fetched = True

    async def _update_command_state(
        self, command: type[Command], new_state: dict[type[Command], str]
    ) -> str | None:
        """Update state with the current value of a command."""
        value = await self.device.get(command)

        if value != self.state.get(command):
            new_state[command] = value

        return value

    def get_options_map(
        self, command: str, *, snake_case: bool = False
    ) -> dict[str, str]:
        """Get the available options for a command."""
        capabilities = self.capabilities.get(command, {})

        if TYPE_CHECKING:
            assert isinstance(capabilities, dict)
            assert isinstance(capabilities.get("parameter", {}), dict)
            assert isinstance(capabilities.get("parameter", {}).get("read", {}), dict)

        values = list(capabilities.get("parameter", {}).get("read", {}).values())

        options = {v: v.translate(TRANSLATIONS) for v in values}
        if snake_case:
            return {k: v.replace("-", "_") for k, v in options.items()}
        return options

    def supports(self, command: type[Command]) -> bool:
        """Check if the device supports a command."""
        return self.device.supports(command)
