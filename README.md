# HomeAssistant JVC Projector Integration (Extended)

An extended [HACS](https://www.hacs.xyz/) version of the official [JVC Projector](https://www.home-assistant.io/integrations/jvc_projector/) integration, based on [SteveEasley/homeassistant_jvc_projector](https://github.com/SteveEasley/homeassistant_jvc_projector). Adds lens memory (installation mode) control with move-completion tracking, lens memory name retrieval, and additional status sensors. Developed and tested against a JVC DLA-NZ7.

## Installation

1. You must remove the official JVC Projector integration if you have it installed currently. You can reinstall it after testing and removing this HACS version.
2. Install HACS into HomeAssistant if you don't already have it. See https://www.hacs.xyz/docs/use/download/download/.
3. Let HACS know about this custom integration by adding the repo https://github.com/jdennis011/jvc-projector-control-ha-extended as a custom repository. See https://hacs.xyz/docs/faq/custom_repositories.
4. Restart HomeAssistant.
5. In HomeAssistant go back to HACS and download the JVC Projector integration locally by searching for it and clicking Download.
6. And finally add the integration to HomeAssistant by going to Settings | Devices and Services and searching for it.

## Lens Memory (Installation Mode)

The `select.jvc_projector_installation_mode` entity controls the lens memory
(JVC "Installation Mode", `INML` command). Selecting a memory starts the lens
move and **does not return until the projector confirms the move is complete**
(up to 2 minutes). The integration first waits for the projector's delayed
operation ack (90s allowance), then reads the state back until the projector
reports the requested memory as active. This means service calls in a script
run strictly in sequence, so you can safely chain actions after a lens change.

Example script — return the lens to Memory 1 before powering off:

```yaml
script:
  projector_power_off_safely:
    alias: "Projector: lens to Memory 1, then power off"
    sequence:
      - action: select.select_option
        target:
          entity_id: select.jvc_projector_installation_mode
        data:
          option: memory-1
      - action: remote.turn_off
        target:
          entity_id: remote.jvc_projector
```

If the lens move fails to confirm within the timeout, the select action raises
an error and the script stops, so the power off step will not run with the
lens in the wrong position.

Notes:

- The lens memory state is polled whenever the projector is on (it does not
  require an active video signal, unlike the picture settings).
- Timeouts are set in `custom_components/jvc_projector/const.py`
  (`LENS_OPERATION_TIMEOUT`, `CONFIRM_TIMEOUT`).

### Lens memory names

The names you assign to lens memories on the projector (`INM1`-`INMA`
commands) are read once each time the projector powers on and exposed as
attributes on both the Installation Mode select and sensor:

```yaml
memory_1_name: "16:9"
memory_2_name: "SCOPE 2.39"
...
```

The option/state values stay as `memory-1`..`memory-10` so automations remain
stable if you rename a memory. Use the attributes for display or lookups in
templates, e.g. the name of the currently active memory:

```yaml
{{ state_attr('select.jvc_projector_installation_mode',
              states('select.jvc_projector_installation_mode')
              | replace('-', '_') ~ '_name') }}
```

Renames made on the projector are picked up the next time it powers on (or
after reloading the integration).

## Sensors

In addition to the select (control) entities, the following read-only sensors
are enabled by default:

| Entity | Description |
| --- | --- |
| `sensor.jvc_projector_status` | Projector status (standby / warming / on / cooling / error) |
| `sensor.jvc_projector_installation_mode` | Currently active lens memory (Memory 1–10) |
| `sensor.jvc_projector_signal` | Whether an active video signal is present |
| `binary_sensor.jvc_projector_lens_moving` | On while a lens memory change is in progress |
| `sensor.jvc_projector_light_time` | Laser/lamp hours |

The lens moving binary sensor turns on when a lens memory change is started
from Home Assistant and turns off once the projector confirms the move is
complete, so automations can wait on it or use it as a condition:

```yaml
# Example: block an action while the lens is moving
condition:
  - condition: state
    entity_id: binary_sensor.jvc_projector_lens_moving
    state: "off"
```

### Testing outside Home Assistant

`tools/test_lens_memory.py` exercises the lens memory commands directly
against the projector and reports how long the projector takes to ack and
complete a move:

```
pip install pyjvcprojector==2.0.3
python tools/test_lens_memory.py 192.168.1.x            # show current memory
python tools/test_lens_memory.py 192.168.1.x --load 2   # load memory 2, timed
```
