## Why

The Eversolo DMP-A6 (first generation) streamer has a local HTTP control API, wrapped by the
async [`eversolo-api`](https://github.com/home-assistant-integrations/eversolo-api) package, but
there is no Home Assistant integration in this project that exposes it. Users want to see what
the A6 plays and control it from dashboards and automations. The first-generation A6 cannot be
powered on over the network (no Wake-on-LAN, no API while off), only by its infrared remote, so
the integration must delegate "turn on" to an IR transmitter that the user already has in Home
Assistant.

## What Changes

- New custom integration `eversolo_control` under `custom_components/eversolo_control/`,
  installable via HACS, depending on `eversolo-api`.
- UI config flow: the user enters the host. The flow validates the connection with
  `get_device_info()` and uses the wired MAC as the unique ID.
- Options flow: the user picks a **turn-on action** (any Home Assistant action, e.g.
  `remote.send_command` on a Broadlink, or a script). It sends the IR power code.
- Polling coordinator for music state and audio I/O. An unreachable device is reported as
  **off**, not as unavailable, because "off" is the normal state of a first-gen A6 between uses.
- `media_player` entity: state, track metadata, position, play/pause/next/previous/seek,
  repeat/shuffle, volume up/down and mute, volume level (read-only), input source selection,
  turn on (configured action), turn off (`power_off()` over the network).
- `select` entities for the audio input source and the audio output port, `button` entities for reboot and screen toggle,
  and diagnostic sensors (output decoder, sample rate, bit depth). Firmware is shown on the
  device page.
- Diagnostics download with the MAC and IP redacted.
- The existing `src/eversolo_control` "hello world" stub and its console script are removed.
  `pyproject.toml` becomes a development project (pytest, ruff, mypy, Home Assistant test
  harness).

## Capabilities

### New Capabilities
- `integration-setup`: config flow, options flow, unique ID, coordinator polling, off/available
  semantics, reload/unload, diagnostics.
- `power-control`: IR-delegated turn-on, network turn-off, power-state detection, and boot
  transition handling for the first-generation A6.
- `media-player`: the `media_player` entity (playback, metadata, volume, source selection).
- `device-controls`: input and output `select` entities, `button` entities (reboot, screen), diagnostic sensors.

### Modified Capabilities
_None. `openspec/specs/` is empty._

## Non-goals

- Model-specific behavior for other DMP-Ax models. They use the same API and are expected to
  work; the integration is named generically ("Eversolo DMP-Ax") and does not filter by model.
- Turning the device on via Wake-on-LAN, or sending IR codes directly. The integration only
  calls the user-configured action.
- Absolute volume setting (the device API has none).
- Video playback controls, subtitles and media browsing of the device library or play queue.
- Auto-discovery (zeroconf/DHCP). It may follow in a later change.
- Submission to Home Assistant core.

## Impact

- **New code:** `custom_components/eversolo_control/` (≈10 modules), `tests/`, `hacs.json`.
- **Removed:** `src/eversolo_control/__init__.py` and the `eversolo-control` script entry.
- **Dependencies:** runtime `eversolo-api` (pinned in `manifest.json`). Development:
  `homeassistant`, `pytest-homeassistant-custom-component`, `ruff`, `mypy`.
- **External:** `eversolo-api` is installed from its git repository, pinned to a commit
  (see design D8). No PyPI release is needed.
- **User setup:** an IR transmitter integration (Broadlink, ESPHome IR, …) with the A6 power
  code learned, for turn-on support. Without it, everything except turn-on works.
