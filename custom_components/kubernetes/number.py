"""Number platform for Kubernetes integration (replica count control)."""

from __future__ import annotations

import logging
from typing import Any, cast

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    ATTR_WORKLOAD_TYPE,
    DOMAIN,
    WORKLOAD_TYPE_DEPLOYMENT,
    WORKLOAD_TYPE_STATEFULSET,
)
from .coordinator import (
    KubernetesConfigEntry,
    KubernetesDataCoordinator,
    disabled_resources,
    discovery_keys,
    get_hpa_for,
    hpa_attributes,
)
from .device import get_namespace_device_info, get_or_create_namespace_device

_LOGGER = logging.getLogger(__name__)

# Data updates are centralized in the coordinator (quality scale: parallel-updates)
PARALLEL_UPDATES = 0

# workload type -> (coordinator bucket / disabled_resources key, client scale
# method, unique_id suffix shared with the switch and _build_expected_unique_ids)
_WORKLOADS = {
    WORKLOAD_TYPE_DEPLOYMENT: ("deployments", "scale_deployment", "deployment"),
    WORKLOAD_TYPE_STATEFULSET: ("statefulsets", "scale_statefulset", "statefulset"),
}


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: KubernetesConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Kubernetes replica number entities based on a config entry."""
    entry_data = config_entry.runtime_data
    coordinator = entry_data.coordinator
    entry_data.number_add_entities = async_add_entities

    # Built from the coordinator's first refresh — never from the client, whose
    # get_* methods raise and would fail the whole platform setup.
    await _async_add_new_entities(hass, config_entry, coordinator)

    known_keys = discovery_keys(coordinator.data)

    @callback
    def _on_coordinator_update() -> None:
        nonlocal known_keys
        keys = discovery_keys(coordinator.data)
        if keys == known_keys:
            return
        known_keys = keys
        hass.async_create_task(_async_add_new_entities(hass, config_entry, coordinator))

    config_entry.async_on_unload(coordinator.async_add_listener(_on_coordinator_update))


async def _async_add_new_entities(
    hass: HomeAssistant,
    config_entry: KubernetesConfigEntry,
    coordinator: KubernetesDataCoordinator,
) -> None:
    """Add number entities for workloads that do not have one yet."""
    entry_data = config_entry.runtime_data
    add_entities = entry_data.number_add_entities
    if not add_entities or not coordinator.data:
        return

    # Unique IDs handed to add_entities during *this* setup. Deliberately not
    # seeded from the entity registry: registry entries persist across
    # restarts, so treating them as "already added" means an entity created on
    # an earlier run is never provided again and shows as "no longer provided".
    # runtime_data is rebuilt on every setup, so this set starts empty.
    added = entry_data.number_pending_unique_ids
    current: set[str] = set()

    disabled = disabled_resources(config_entry)
    new_entities: list[KubernetesReplicaNumber] = []
    for workload_type, (bucket, _, _) in _WORKLOADS.items():
        if bucket in disabled:
            continue
        for workload in coordinator.data.get(bucket, {}).values():
            entity = KubernetesReplicaNumber(
                coordinator,
                config_entry,
                workload["name"],
                workload.get("namespace", "default"),
                workload_type,
            )
            # Always set in __init__; cast only narrows the str | None property
            unique_id = cast(str, entity.unique_id)
            current.add(unique_id)
            if unique_id in added:
                continue
            # Claim it before the await below so an overlapping run can't add
            # the same entity twice
            added.add(unique_id)
            await get_or_create_namespace_device(hass, config_entry, entity.namespace)
            new_entities.append(entity)

    # Forget workloads that are gone (the coordinator's orphan cleanup removes
    # their entities), so one recreated under the same name is added again
    added &= current
    if new_entities:
        add_entities(new_entities)


class KubernetesReplicaNumber(NumberEntity):
    """Replica count of a Deployment or StatefulSet."""

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_translation_key = "replicas"
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 0
    # Fixed max; add an option if anyone needs more than 100 replicas
    _attr_native_max_value = 100
    _attr_native_step = 1

    def __init__(
        self,
        coordinator: KubernetesDataCoordinator,
        config_entry: KubernetesConfigEntry,
        workload_name: str,
        namespace: str,
        workload_type: str,
    ) -> None:
        """Initialize the replica number entity."""
        self.coordinator = coordinator
        self.config_entry = config_entry
        self.workload_name = workload_name
        self.namespace = namespace
        self._workload_type = workload_type
        self._bucket, self._scale_method, id_suffix = _WORKLOADS[workload_type]
        self._attr_translation_placeholders = {"name": workload_name}
        # Same format as the matching switch, plus a "_replicas" suffix
        self._attr_unique_id = (
            f"{config_entry.entry_id}_{namespace}_{workload_name}_{id_suffix}_replicas"
        )

    def _workload_data(self) -> dict[str, Any] | None:
        """Return this workload's entry from coordinator data."""
        return cast(
            dict[str, Any] | None,
            (self.coordinator.data or {})
            .get(self._bucket, {})
            .get(f"{self.namespace}_{self.workload_name}"),
        )

    @property
    def device_info(self) -> DeviceInfo:
        """Return device information."""
        return get_namespace_device_info(self.hass, self.config_entry, self.namespace)

    @property
    def available(self) -> bool:
        """Return True if the coordinator's last refresh succeeded."""
        return bool(self.coordinator.last_update_success)

    @property
    def native_value(self) -> int | None:
        """Return the desired replica count."""
        data = self._workload_data()
        return data.get("replicas", 0) if data else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return entity specific state attributes."""
        data = self._workload_data() or {}
        return {
            "namespace": self.namespace,
            ATTR_WORKLOAD_TYPE: self._workload_type,
            "ready_replicas": data.get("ready_replicas", 0),
            "available_replicas": data.get("available_replicas", 0),
            **hpa_attributes(self._hpa()),
        }

    def _hpa(self) -> dict[str, Any] | None:
        """Return the HPA managing this workload, if any."""
        return get_hpa_for(
            self.coordinator.data,
            self._workload_type,
            self.namespace,
            self.workload_name,
        )

    async def async_added_to_hass(self) -> None:
        """Subscribe to coordinator updates."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self.coordinator.async_add_listener(self.async_write_ha_state)
        )

    async def async_set_native_value(self, value: float) -> None:
        """Scale the workload to the requested replica count."""
        replicas = int(value)
        # The HPA controller skips targets at 0 replicas, so only 0 sticks.
        if replicas and (hpa := self._hpa()):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="hpa_managed",
                translation_placeholders={
                    "workloads": f"{self.namespace}/{self.workload_name} "
                    f"(HPA {hpa['name']})"
                },
            )
        scale = getattr(self.coordinator.client, self._scale_method)
        if not await scale(self.workload_name, replicas, namespace=self.namespace):
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="scale_failed",
                translation_placeholders={
                    "workload_type": self._workload_type,
                    "workload": f"{self.namespace}/{self.workload_name}",
                    "replicas": str(replicas),
                },
            )
        # replicas is spec.replicas, which the API just accepted — show it
        # now instead of waiting for the refresh/watch event to confirm it.
        # Written without _data_lock: there is no await between the lookup
        # and the write, so no poll or watch event can interleave.
        if data := self._workload_data():
            data["replicas"] = replicas
        self.async_write_ha_state()
        await self.coordinator.async_request_refresh()
