## 1. Discovery flow

- [x] 1.1 Add `"zeroconf": ["_eversolo._tcp.local."]` to `manifest.json` and assert it in the manifest test
- [x] 1.2 Tests: discovery + confirm creates the entry; missing `net_mac` → `no_mac`; IPv6 only → `no_ipv4`; already configured → `already_configured` with host updated
- [x] 1.3 Tests: confirm with connection error → `cannot_connect`, response error → `invalid_response`, MAC mismatch → `unique_id_mismatch`
- [x] 1.4 Test: manual user step succeeds while a discovery flow for the same device is open
- [x] 1.5 Implement `async_step_zeroconf` / `async_step_zeroconf_confirm` with a shared entry-creation helper; user step uses `raise_on_progress=False`
- [x] 1.6 Add `flow_title`, `zeroconf_confirm` and the `no_ipv4` / `cannot_connect` / `invalid_response` abort strings to `strings.json` and `translations/en.json`

## 2. Docs and checks

- [x] 2.1 README: mention discovery in setup
- [x] 2.2 Run ruff, mypy, pytest and `openspec validate --strict`
- [ ] 2.3 On the device: with the A6 on, the discovery card appears in Home Assistant and adding it works
