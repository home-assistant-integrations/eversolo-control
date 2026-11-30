## Context

The repository is an empty uv project (`src/eversolo_control/__init__.py` prints "hello"). The
device API is wrapped by `eversolo-api` 0.1.0 (same author): an async, typed `aiohttp` client
(`EversoloClient(host, port=9529, session=…)`) with immutable models and three exception types
(`EversoloConnectionError`, `EversoloTimeoutError`, `EversoloResponseError`, base
`EversoloError`). Facts that shape this design, verified on a DMP-A6 (firmware v1.6.40):

- Power options are `poweroff`, `reboot`, `screen`, `timeshutdown`. There is no `standby`.
- `ableRemoteBoot` is `false`. While off the device does not answer HTTP, and the
  first-generation A6 does not wake on WoL. **Infrared is the only way to switch it on.**
- There is no absolute volume endpoint. Volume is changed with keys; `getState` reports
  current/min/max and mute.
- Loop mode is one enum (list loop, single loop, shuffle, sequential).
- `eversolo-api` is not on PyPI. It is installed from its git repository.

## Goals / Non-Goals

**Goals:**
- A HACS-installable custom integration that works well when the A6 is off most of the day.
- Turn-on that works through whatever IR transmitter the user already has.
- Thin entities over a single coordinator; all device quirks stay in `eversolo-api`.
- Tests with `pytest-homeassistant-custom-component`, no hardware needed.

**Non-Goals:**
- See the proposal: model-specific behavior, WoL, absolute volume, video, media browsing, discovery,
  core submission.

## Decisions

### D1: Domain `eversolo_control`, repo layout for HACS
`custom_components/eversolo_control/` at the repo root plus `hacs.json`. Tests live in
`tests/`. The `src/` stub is removed. `pyproject.toml` stays as a non-packaged dev project
(`[tool.uv] package = false`) holding dev dependencies and ruff/mypy/pytest config.
- *Why not `eversolo`?* Other community integrations already use that domain. A clash would
  break whichever one is installed second.
- *Why not keep `src/` packaging?* HA loads custom integrations from `custom_components/`. A
  wheel adds nothing.

### D2: Turn-on through a user-configured action (ActionSelector in options)
The options flow stores an action sequence. `turn_on` runs it with
`homeassistant.helpers.script.Script` and passes `entity_id` as a variable. Users pick
`remote.send_command` (Broadlink, ESPHome, …), `script.turn_on`, or anything else.
- *Alternative: device trigger "turn on requested" (LG webOS / Samsung pattern).* That is the
  core pattern, but it makes the user write a separate automation, and it is hard to discover.
  The options field covers the same cases in one place. A device trigger can be added later
  without breaking this.
- *Alternative: select a `remote` entity + command name.* Too narrow: it excludes IR blasters
  exposed as `button`/`script`, and multi-step sequences.
- *Alternative: WoL.* Does not work on first-gen hardware. Offering it would only cause
  confusion.

### D3: Unreachable = `off`, not unavailable
The coordinator catches connection and timeout errors and returns
`EversoloData(is_on=False, …)` instead of raising `UpdateFailed`. Only `EversoloResponseError`
raises `UpdateFailed`. The media player stays available with state `off`. `select`, `button`
and `sensor` entities report `available = coordinator.data.is_on`, since they cannot act on an
off device.
- *Trade-off:* a device that left the network, or a wrong IP, also shows as `off`. That is
  acceptable. The same is true of the physical device, and a wrong IP is fixed with the
  reconfigure flow.

### D4: Setup never waits for the device
Entry data stores MAC, model and name from the config flow, so the device registry entry and all
entities exist while the A6 is off. The first refresh uses `async_refresh()` (not
`async_config_entry_first_refresh()`) so an off device does not raise `ConfigEntryNotReady`.
Firmware (`sw_version`) is fetched with `get_device_info()` on the first successful poll and
written via `device_registry.async_update_device`.

### D5: Adaptive polling
One coordinator fetches `get_music_state()` and `get_audio_io()` concurrently
(`asyncio.gather`). `update_interval` is set at the end of each update: 10 s when on, 30 s when
off, and 5 s during a boot window of up to 120 s after `turn_on`. After `turn_off` the
coordinator sets `is_on=False` through `async_set_updated_data`. This updates the UI at once
without waiting for the device to drop off the network.
- *Alternative: a fixed 10 s interval.* That means 8,640 failing requests a day against an off
  device, and slow feedback after IR turn-on.

### D6: Typed runtime data
`type EversoloConfigEntry = ConfigEntry[EversoloRuntimeData]` holds the client and the
coordinator. Entities share an `EversoloEntity(CoordinatorEntity)` base that sets
`has_entity_name`, `device_info` and the unique-ID prefix (MAC), and wraps commands in a helper
that refuses to act while off and turns `EversoloError` into `HomeAssistantError`.

### D7: Volume and loop-mode mapping in the entity layer
`volume_level` is derived from current/min/max and is read-only (`VOLUME_SET` is not advertised,
so HA shows step buttons instead of a slider). The single `LoopMode` enum is mapped onto HA's
repeat and shuffle as defined in the media-player spec. Setting either one replaces the whole
loop mode, which is how the device behaves.

### D8: Dependency pinning
`eversolo-api` is used from its git repository. `pyproject.toml` (uv git source) and
`manifest.json`
(`eversolo-api@git+https://github.com/home-assistant-integrations/eversolo-api@<commit>`) pin
the same full commit SHA. Home Assistant's pip install accepts this PEP 508 direct reference.
It is written without spaces around `@`, because hassfest rejects requirements that contain a
space. A commit (not a branch) keeps installs reproducible. To update, bump the SHA in both
files and run `uv lock`.
- *Alternative: publish to PyPI and pin `==0.1.0`.* Cleaner, but not needed for a HACS custom
  integration. It can be switched later without a user-visible change.

### D9: Toolchain follows Home Assistant 2026.10
Home Assistant 2026.10 requires Python ≥ 3.14.2, so the dev project targets 3.14. HA now builds
config-flow schemas and `cv.*` validators on `probatio` (voluptuous-compatible), so the
integration imports `probatio`, not `voluptuous`. This matters for errors too:
`cv.SCRIPT_SCHEMA` raises `probatio.Invalid`. mypy uses `implicit_reexport` for
`homeassistant.*`, as core does.

## Risks / Trade-offs

- [IR command not received, e.g. wrong code or line of sight] → The boot window ends after
  120 s and the state stays `off`. A debug log line records that the action ran but the device
  never answered.
- [`poweroff` behaves as standby on some firmware and keeps the API answering] → Power
  detection relies only on reachability. If the device still answers, it is shown as on, which
  is accurate. The spec scenario covers the shutdown case seen on v1.6.40.
- [Input/output names are localized (device language `de`)] → `source_list` and the select
  options use device names as shown. Commands use tags internally, so localized names are fine.
  Renaming on the device changes the option strings, which affects automations that use names.
- [`AudioOutput.enabled` semantics unverified] → List all outputs. Decided on 2026-11-30 to keep
  it that way (see Open Questions).
- [Upstream API alpha (0.x) changes] → Pin exact version. The test fixtures come from the API
  repo, so upstream payload changes show up in tests.
- [Many polling errors logged while off] → The coordinator logs the on→off transition once at
  debug level, not every failed poll.

## Migration Plan

New integration, so there are no user migrations. Repo migration: delete the `src/` stub, update
`pyproject.toml`, and add `custom_components/`, `tests/` and `hacs.json`. Rollback: remove the
integration from HACS. No stored state outside the config entry.

## Open Questions

- Does the A6 report artwork (a URL or `trackArtworkRevision` + an image endpoint)? If yes, add
  `entity_picture` in a follow-up change.
  **Resolved (2026-11-30):** yes, the device shows artwork for what is playing. Exposing it as
  `entity_picture` is out of scope for this change and for the dashboard remote; a later change
  can add it.
- Should outputs with `enabled == false` be hidden from the select?
  **Resolved (2026-11-30):** no. The select keeps offering every output the device lists.
- Is `screen` a toggle or "screen on" only (the German label is "Bildschirm ein")? To be checked
  on the device. It may become a switch if state can be read.
  **Resolved (2026-11-30, firmware v1.6.40):** it toggles; each press switches the front display
  on or off. It stays a button: no endpoint known to `eversolo-api` reports the display
  state (`getPowerOption` only lists static names and tags), so a switch could not show it.
- Does `poweroff` while playing need a `stop` first? To be checked on the device.
  **Resolved (2026-11-30, firmware v1.6.40):** no. `poweroff` while playing shuts the device down
  and the state goes straight from `playing` to `off`.
