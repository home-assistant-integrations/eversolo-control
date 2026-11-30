## 1. Dependency release

- [x] 1.1 Pin `eversolo-api` from its git repository to a commit (design D8) — *pinned to `6fefe80`*
- [x] 1.2 Check that the git URL installs in a clean venv

## 2. Repository layout

- [x] 2.1 Delete `src/eversolo_control/` and the `[project.scripts]` / `[build-system]` entries from `pyproject.toml`; set `[tool.uv] package = false`
- [x] 2.2 Add dev dependencies: `homeassistant`, `pytest-homeassistant-custom-component`, `eversolo-api` (git source), `ruff`, `mypy`; run `uv sync`
- [x] 2.3 Add ruff, mypy (strict) and pytest (`asyncio_mode = auto`) config to `pyproject.toml`
- [x] 2.4 Add `hacs.json` and a `.gitignore` entry for `.venv`/caches; update `README.md` with install and IR setup notes

## 3. Integration skeleton

- [x] 3.1 Create `custom_components/eversolo_control/manifest.json` (domain, name, `config_flow`, `iot_class: local_polling`, `integration_type: device`, requirements, version, codeowners, documentation/issue URLs)
- [x] 3.2 Create `const.py` (DOMAIN, DEFAULT_PORT, `CONF_TURN_ON_ACTION`, intervals 10/30/5 s, boot window 120 s, manufacturer)
- [x] 3.3 Create `strings.json` and `translations/en.json` with config, options, error, abort, exception and entity strings
- [x] 3.4 Add `tests/conftest.py` with `enable_custom_integrations`, a mocked `EversoloClient` fixture and DMP-A6 payload fixtures copied from `eversolo-api/tests/fixtures/`

## 4. Config flow — user step

- [x] 4.1 Test: successful user step creates the entry with unique ID = formatted MAC and stores host/port/mac/model/name
- [x] 4.2 Test: connection error → `cannot_connect`; response error → `invalid_response`; missing MAC → abort `no_mac`
- [x] 4.3 Implement `config_flow.py` user step with the shared aiohttp session until 4.1 and 4.2 pass

## 5. Config flow — duplicates and reconfigure

- [x] 5.1 Test: same MAC with new host aborts `already_configured` and updates the host
- [x] 5.2 Test: reconfigure to a new host for the same device updates the entry; a different MAC aborts `unique_id_mismatch`
- [x] 5.3 Implement `_abort_if_unique_id_configured(updates=…)` and `async_step_reconfigure`

## 6. Options flow

- [x] 6.1 Test: saving a `turn_on_action` stores it; saving empty clears it; saving reloads the entry
- [x] 6.2 Implement the options flow with `ActionSelector` and an update listener that reloads the entry

## 7. Coordinator — data and power state

- [x] 7.1 Define the `EversoloData` dataclass (`is_on`, `music`, `audio_io`, `input_names`, `output_names`) and the `EversoloRuntimeData` / `EversoloConfigEntry` types
- [x] 7.2 Test: success → `is_on` true with data; connection/timeout error → `is_on` false, no `UpdateFailed`; response error → `UpdateFailed`
- [x] 7.3 Test: last known input/output names kept while off
- [x] 7.4 Implement `coordinator.py` `_async_update_data` with `asyncio.gather` until 7.2 and 7.3 pass

## 8. Coordinator — adaptive polling

- [x] 8.1 Test: interval 10 s when on, 30 s when off; `start_boot_window()` gives 5 s until the device answers or 120 s pass
- [x] 8.2 Test: `mark_off()` sets `is_on` false immediately via `async_set_updated_data`
- [x] 8.3 Implement interval switching, boot window and `mark_off()`; log on↔off transitions once

## 9. Entry setup and device registry

- [x] 9.1 Test: setup succeeds while the device is unreachable and the device registry has manufacturer, model, name and MAC connection
- [x] 9.2 Test: first successful poll sets `sw_version` from `get_device_info()`
- [x] 9.3 Implement `__init__.py` (`async_setup_entry` with `async_refresh`, platform forwarding, unload) and the firmware update hook
- [x] 9.4 Implement `entity.py` `EversoloEntity` base (device info, unique ID prefix, `_async_command` helper: refuse while off, map `EversoloError` → `HomeAssistantError`, refresh afterwards)

## 10. Media player — state and metadata

- [x] 10.1 Test: state mapping playing/paused/idle/off, including an unknown state code → idle
- [x] 10.2 Test: title/artist/album, position/duration in seconds, `media_position_updated_at`; all `None` while off
- [x] 10.3 Implement the `media_player.py` entity properties until 10.1 and 10.2 pass

## 11. Media player — transport

- [x] 11.1 Test: play/pause idempotence, play_pause, stop (`Key.MEDIA_STOP`), next, previous, seek (s → ms)
- [x] 11.2 Test: any command while off raises `HomeAssistantError` and sends nothing; a client error maps to `HomeAssistantError`
- [x] 11.3 Implement the transport methods and supported features

## 12. Media player — volume, repeat, shuffle

- [x] 12.1 Test: `volume_level` from current/min/max (incl. `None` cases); `VOLUME_SET` not advertised; volume up/down
- [x] 12.2 Test: `mute_volume` toggles only on change
- [x] 12.3 Test: loop-mode ↔ repeat/shuffle mapping in both directions
- [x] 12.4 Implement volume, mute, repeat and shuffle

## 13. Media player — sources

- [x] 13.1 Test: `source_list` from inputs (last known while off), `source` from `input_index`, `select_source` sends the tag, unknown name → `ServiceValidationError`
- [x] 13.2 Implement source handling

## 14. Media player — power

- [x] 14.1 Test: `TURN_ON` advertised only with a configured action; `turn_on` runs the action once with the `entity_id` variable and starts the boot window; action failure → `HomeAssistantError`
- [x] 14.2 Test: `turn_off` calls `power_off()` and the state is `off` at once; `turn_off` while off sends nothing
- [x] 14.3 Implement `turn_on` (script helper) and `turn_off`

## 15. Select, buttons, sensors

- [x] 15.1 Test and implement the `select.py` audio output entity (options, current option, `set_output` by tag, unavailable while off)
- [x] 15.2 Test and implement the `button.py` reboot (`restart` class) and screen buttons (config category, unavailable while off, error mapping)
- [x] 15.3 Test and implement the `sensor.py` decoder, sample rate and bit depth diagnostic sensors (disabled by default, `0` → `None`)
- [x] 15.4 Test and implement the `select.py` audio input entity (options, current option, `set_input` by tag, unknown option rejected, unavailable while off), sharing one description-driven select class with the output entity

## 16. Diagnostics

- [x] 16.1 Test: diagnostics contain entry data, options, coordinator data and device info with MAC/IP/host redacted
- [x] 16.2 Implement `diagnostics.py` with `async_redact_data`

## 17. Quality gates

- [x] 17.1 Run `uv run ruff check . && uv run ruff format --check .` and fix the findings
- [x] 17.2 Run `uv run mypy custom_components` (strict) and fix the findings
- [x] 17.3 Run `uv run pytest --cov=custom_components.eversolo_control` and check that every spec scenario has a test
- [x] 17.4 Add a GitHub Actions workflow running ruff, mypy, pytest, `hassfest` and HACS validation — *runs on first push; not run locally*

## 18. Manual verification on a DMP-A6 (gen 1)

- [x] 18.1 Install into a dev HA instance; set up with the device on; check entities and device page (2026-11-30, via HACS on the production instance: entry set up through zeroconf while playing; device page shows Eversolo DMP-A6, firmware v1.6.40, MAC; all entities present, diagnostic sensors disabled by default)
- [x] 18.2 Restart HA with the A6 off → setup succeeds, state `off` (2026-11-30 20:05 restart with the A6 off: entry loaded, media player `off`, selects unavailable; state followed to `playing` when the A6 was switched on at 20:09)
- [ ] 18.3 Configure a Broadlink/ESPHome IR `remote.send_command` as the turn-on action → turn on works, state follows within about 5 s of boot
- [x] 18.4 Turn off from HA → state `off` at once and the device shuts down (2026-11-30 20:29, turned off from HA while playing: `playing` → `off`, device shut down)
- [x] 18.5 Resolve the open questions in design.md (artwork, `enabled` outputs, `screen` behavior, poweroff while playing) and record the results (2026-11-30: artwork available but out of scope; all outputs stay listed; `screen` toggles; `poweroff` needs no `stop`)
