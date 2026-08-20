"""Binary Sensor platform for JVC Projector integration."""

from __future__ import annotations

from jvcprojector import command as cmd

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import JVCConfigEntry, JvcProjectorDataUpdateCoordinator
from .entity import JvcProjectorEntity

ON_STATUS = (cmd.Power.ON, cmd.Power.WARMING)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: JVCConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the JVC Projector platform from a config entry."""
    coordinator = entry.runtime_data

    entities: list[BinarySensorEntity] = [JvcBinarySensor(coordinator)]
    if coordinator.supports(cmd.InstallationMode):
        entities.append(JvcLensMovingBinarySensor(coordinator))

    async_add_entities(entities)


class JvcBinarySensor(JvcProjectorEntity, BinarySensorEntity):
    """The entity class for JVC Projector Binary Sensor."""

    _attr_translation_key = "power"

    def __init__(
        self,
        coordinator: JvcProjectorDataUpdateCoordinator,
    ) -> None:
        """Initialize the JVC Projector sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.unique_id}_power"

    @property
    def is_on(self) -> bool:
        """Return true if the JVC Projector is on."""
        return self.coordinator.data[cmd.Power.name] in ON_STATUS


class JvcLensMovingBinarySensor(JvcProjectorEntity, BinarySensorEntity):
    """Reports when a lens memory (installation mode) change is in progress."""

    _attr_translation_key = "lens_moving"
    _attr_device_class = BinarySensorDeviceClass.MOVING

    def __init__(
        self,
        coordinator: JvcProjectorDataUpdateCoordinator,
    ) -> None:
        """Initialize the JVC Projector sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.unique_id}_lens_moving"

    @property
    def is_on(self) -> bool:
        """Return true if the lens is moving."""
        return self.coordinator.lens_moving
