"""Select platform for the jvc_projector integration."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import logging
from time import monotonic
from typing import Final

from jvcprojector import Command, JvcProjectorTimeoutError, command as cmd

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONFIRM_INTERVAL, CONFIRM_TIMEOUT
from .coordinator import JVCConfigEntry, JvcProjectorDataUpdateCoordinator
from .entity import JvcProjectorEntity

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class JvcProjectorSelectDescription(SelectEntityDescription):
    """Describes JVC Projector select entities."""

    command: type[Command]
    snake_case_states: bool = False
    confirm: bool = False


SELECTS: Final[tuple[JvcProjectorSelectDescription, ...]] = (
    JvcProjectorSelectDescription(key="input", command=cmd.Input),
    JvcProjectorSelectDescription(
        key="installation_mode",
        command=cmd.InstallationMode,
        confirm=True,
    ),
    JvcProjectorSelectDescription(
        key="light_power",
        command=cmd.LightPower,
        entity_registry_enabled_default=False,
    ),
    JvcProjectorSelectDescription(
        key="dynamic_control",
        command=cmd.DynamicControl,
        entity_registry_enabled_default=False,
    ),
    JvcProjectorSelectDescription(
        key="clear_motion_drive",
        command=cmd.ClearMotionDrive,
        entity_registry_enabled_default=False,
    ),
    JvcProjectorSelectDescription(
        key="anamorphic",
        command=cmd.Anamorphic,
        entity_registry_enabled_default=False,
    ),
    JvcProjectorSelectDescription(
        key="hdr_processing",
        command=cmd.HdrProcessing,
        entity_registry_enabled_default=False,
        snake_case_states=True,
    ),
    JvcProjectorSelectDescription(
        key="picture_mode",
        command=cmd.PictureMode,
        entity_registry_enabled_default=False,
        snake_case_states=True,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: JVCConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the JVC Projector platform from a config entry."""
    coordinator = entry.runtime_data

    async_add_entities(
        JvcProjectorSelectEntity(coordinator, description)
        for description in SELECTS
        if coordinator.supports(description.command)
    )


class JvcProjectorSelectEntity(JvcProjectorEntity, SelectEntity):
    """Representation of a JVC Projector select entity."""

    def __init__(
        self,
        coordinator: JvcProjectorDataUpdateCoordinator,
        description: JvcProjectorSelectDescription,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator, description.command)
        self.command: type[Command] = description.command

        self.entity_description = description
        self._attr_translation_key = description.key
        self._attr_unique_id = f"{self._attr_unique_id}_{description.key}"

        self._options_map: dict[str, str] = coordinator.get_options_map(
            self.command.name,
            snake_case=description.snake_case_states,
        )

    @property
    def options(self) -> list[str]:
        """Return a list of selectable options."""
        return list(self._options_map.values())

    @property
    def current_option(self) -> str | None:
        """Return the selected entity option to represent the entity state."""
        if value := self.coordinator.data.get(self.command.name):
            return self._options_map.get(value)
        return None

    @property
    def extra_state_attributes(self) -> dict[str, str] | None:
        """Return the user-defined lens memory names."""
        if self.command is not cmd.InstallationMode:
            return None
        return {
            f"{memory.replace('-', '_')}_name": name
            for memory, name in self.coordinator.lens_memory_names.items()
        }

    async def async_select_option(self, option: str) -> None:
        """Change the selected option."""
        value = next((k for k, v in self._options_map.items() if v == option), None)

        if not self.entity_description.confirm:
            await self.coordinator.device.set(self.command, value)
            return

        self.coordinator.set_lens_moving(True)
        try:
            try:
                await self.coordinator.device.set(self.command, value)
            except JvcProjectorTimeoutError:
                # The projector delays the ack on long operations (e.g. lens
                # memory loads) and may exceed the ack timeout; fall through
                # and confirm completion by reading the state back.
                _LOGGER.debug(
                    "Ack timeout for %s=%s; confirming by read-back",
                    self.command.name,
                    value,
                )

            await self._async_confirm_value(value)
        finally:
            self.coordinator.set_lens_moving(False)

        await self.coordinator.async_refresh()

    async def _async_confirm_value(self, value: str | None) -> None:
        """Wait until the projector reports the requested value."""
        deadline = monotonic() + CONFIRM_TIMEOUT

        while True:
            try:
                if await self.coordinator.device.get(self.command) == value:
                    return
            except JvcProjectorTimeoutError:
                # The projector ignores commands while the operation is in
                # progress; keep polling until the deadline.
                pass

            if monotonic() >= deadline:
                raise HomeAssistantError(
                    f"Timed out waiting for {self.command.name} to become {value}"
                )

            await asyncio.sleep(CONFIRM_INTERVAL)
