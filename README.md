# Eversolo DMP-Ax for Home Assistant

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=home-assistant-integrations&repository=eversolo-control&category=integration)
[![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=eversolo_control)

Custom integration for **Eversolo DMP-Ax** network streamers. It uses the device's local
HTTP API through [`eversolo-api`](https://github.com/home-assistant-integrations/eversolo-api).
No cloud, no account.

> **Status:** alpha. Developed and tested with a first-generation DMP-A6 (firmware v1.6.40).
> Other DMP-Ax models use the same API and are expected to work.

## What you get

| Entity | What it does |
| --- | --- |
| `media_player` | State, track title/artist/album, position, play/pause/stop/next/previous/seek, repeat & shuffle, volume up/down and mute, input source, turn on (IR, see below) and turn off |
| `select` Audio input | Switch the input source (internal player, USB, optical, coaxial, …); same choice as the media player source |
| `select` Audio output | Switch the output port (XLR, RCA, …) |
| `button` Reboot / Screen | Reboot the device; switch the front display |
| `sensor` Output decoder / sample rate / bit depth | Diagnostic, disabled by default |

The volume level is shown but read-only: the device API can only step the volume.

## Turning the device on (infrared)

Some models, such as the first-generation DMP-A6, **cannot be switched on over the network**:
they do not answer while off and ignore Wake-on-LAN. Only the infrared remote can wake them.

To turn it on from Home Assistant, you need an IR transmitter that Home Assistant can control
(Broadlink, ESPHome with an IR LED, …) with the streamer's power code learned. Then:

1. Go to **Settings → Devices & services → Eversolo DMP-Ax → Configure**.
2. Choose a **turn-on action**, for example:

   ```yaml
   action: remote.send_command
   target:
     entity_id: remote.living_room_ir
   data:
     command: eversolo_power
   ```

When an action is configured, the media player offers **Turn on**. Home Assistant runs the
action, polls every 5 seconds for up to 2 minutes, and shows the device as on as soon as it
answers. The action is not sent while the device is already on, because IR power codes often
toggle. The variable `entity_id` (the media player) is available in the action.

Without an action, everything else works. The device shows as **off** whenever it does not
answer. If you switch it on with the physical remote, it shows as on within 30 seconds.

Turning **off** uses the network API and needs no IR.

## Installation

### HACS

1. Click **Open in HACS** to open this repository in your Home Assistant's HACS (it is added
   as a custom repository if needed):

   [![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=home-assistant-integrations&repository=eversolo-control&category=integration)

   Without My Home Assistant: HACS → ⋮ → **Custom repositories** → add
   `https://github.com/home-assistant-integrations/eversolo-control`, type *Integration*.
2. Click **Download** and restart Home Assistant.
3. Add the integration:

   [![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=eversolo_control)

### Updating

HACS shows new versions under **Settings → Updates**. To update by hand, open the repository
in HACS with the button below, then ⋮ → **Redownload**, and restart Home Assistant.

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=home-assistant-integrations&repository=eversolo-control&category=integration)

### Manual

Copy `custom_components/eversolo_control/` into your Home Assistant `config/custom_components/`
folder and restart.

### Setup

**Discovery:** while the streamer is switched on, it announces itself on the network (zeroconf,
`_eversolo._tcp`). Home Assistant then shows it under **Settings → Devices & services →
Discovered**; click **Add**. When a configured streamer shows up with a new IP address, the integration
updates the address automatically.

**Manually:** enter the IP address or hostname of the streamer. **The device must be switched
on during setup**, because the integration reads its MAC address to identify it. Afterwards, Home
Assistant can start while the streamer is off. To change the address later, use **Reconfigure** on the
integration entry.

## Development

Requires [uv](https://docs.astral.sh/uv/). Home Assistant 2026.10 needs Python 3.14.2+.

```bash
uv sync
uv run pytest --cov=custom_components.eversolo_control
uv run ruff check . && uv run ruff format --check .
uv run mypy custom_components
```

Tests use `pytest-homeassistant-custom-component` and recorded DMP-A6 payloads in `tests/fixtures/`;
no hardware needed. Behavior is specified in `openspec/`.

`eversolo-api` is installed from its git repository. `pyproject.toml` and `manifest.json` pin
the same commit; to update, change the SHA in both and run `uv lock`.

## License

Apache License 2.0, see [LICENSE](LICENSE).

## Disclaimer

Independent project, not affiliated with or endorsed by Eversolo or Zidoo. "Eversolo" and
product names are trademarks of their owners.
