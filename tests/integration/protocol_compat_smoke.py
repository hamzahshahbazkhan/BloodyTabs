#!/usr/bin/env python3
"""Static protocol compatibility checks between Blood and the Chromium adapter.

This test prevents wire-type and capability drift without starting a browser.
Runtime behavior (including real Chromium and unknown-command handling) is
covered by chromium_adapter_smoke.py and stabilization_chromium_smoke.py.
"""

import json
import os
import re
import shutil
import subprocess

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def camel_to_snake(name):
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def main():
    protocol = open(os.path.join(REPO, "protocol/protocol.blood"), encoding="utf-8").read()
    tab = open(os.path.join(REPO, "domain/tab.blood"), encoding="utf-8").read()
    background_path = os.path.join(REPO, "adapters", "chromium", "background.js")
    background = open(background_path, encoding="utf-8").read()
    manifest = json.load(open(os.path.join(REPO, "adapters", "chromium", "manifest.json"), encoding="utf-8"))

    enum_body = re.search(r"pub enum MessagePayload \{(.*?)\n\}", protocol, re.S).group(1)
    protocol_types = {
        camel_to_snake(match.group(1))
        for match in re.finditer(r"^\s{4}([A-Z][A-Za-z0-9]+)", enum_body, re.M)
    }
    assert len(protocol_types) == 29, sorted(protocol_types)

    accepts_match = re.search(r"const APP_MESSAGE_TYPES = new Set\(\[(.*?)\]\);", background, re.S)
    accepts = set(re.findall(r"'([a-z_]+)'", accepts_match.group(1)))
    emits = set(re.findall(r"type:\s*'([a-z_]+)'", background))
    assert accepts <= protocol_types, sorted(accepts - protocol_types)
    assert emits <= protocol_types, sorted(emits - protocol_types)
    unused = protocol_types - (accepts | emits)
    assert unused == {"disconnected", "metrics_updated", "metrics_snapshot"}, sorted(unused)

    cap_body = re.search(r"pub struct Capabilities \{(.*?)\n\}", tab, re.S).group(1)
    cap_fields = {
        match.group(1)
        for match in re.finditer(r"^\s{4}pub\s+([a-z_]+):", cap_body, re.M)
    }
    caps_fn = re.search(r"function capabilities\(\) \{(.*?)\n\}", background, re.S).group(1)
    adapter_caps = {
        match.group(1)
        for match in re.finditer(r"^\s{4}([a-z_]+):", caps_fn, re.M)
    }
    assert adapter_caps == cap_fields, (sorted(cap_fields - adapter_caps), sorted(adapter_caps - cap_fields))

    version = re.search(r"const EXTENSION_VERSION = '([^']+)';", background).group(1)
    assert manifest["version"] == version, (manifest["version"], version)
    assert "sessions" in manifest["permissions"], manifest["permissions"]
    assert "const ADAPTER_NAME = `bloodytabs-chromium-extension/${EXTENSION_VERSION}`;" in background
    assert "browser_family: 'chromium'" in background

    # Shared Firefox/Zen Gecko adapter: same v1 payloads/capabilities, MV3
    # background.scripts (Gecko rejects service_worker), stable Gecko ID.
    geo_background = open(os.path.join(REPO, "adapters", "firefox", "background.js"), encoding="utf-8").read()
    geo_manifest = json.load(open(os.path.join(REPO, "adapters", "firefox", "manifest.json"), encoding="utf-8"))
    geo_accepts_match = re.search(r"const APP_MESSAGE_TYPES = new Set\(\[(.*?)\]\);", geo_background, re.S)
    geo_accepts = set(re.findall(r"'([a-z_]+)'", geo_accepts_match.group(1)))
    geo_emits = set(re.findall(r"type:\s*'([a-z_]+)'", geo_background))
    assert geo_accepts <= protocol_types, sorted(geo_accepts - protocol_types)
    assert geo_emits <= protocol_types, sorted(geo_emits - protocol_types)
    assert geo_emits >= {"browser_connected", "tab_snapshot", "tab_created", "tab_updated", "tab_pinned"}
    geo_caps_fn = re.search(r"function capabilities\(\) \{(.*?)\n\}", geo_background, re.S).group(1)
    geo_adapter_caps = {
        match.group(1)
        for match in re.finditer(r"^\s{4}([a-z_]+):", geo_caps_fn, re.M)
    }
    assert geo_adapter_caps == cap_fields, (sorted(cap_fields - geo_adapter_caps), sorted(geo_adapter_caps - cap_fields))
    geo_version = re.search(r"const EXTENSION_VERSION = '([^']+)';", geo_background).group(1)
    assert geo_manifest["version"] == geo_version, (geo_manifest["version"], geo_version)
    assert geo_manifest.get("manifest_version") == 3
    assert "service_worker" not in geo_manifest.get("background", {})
    assert "background.js" in geo_manifest.get("background", {}).get("scripts", [])
    gecko = geo_manifest.get("browser_specific_settings", {}).get("gecko", {})
    assert gecko.get("id") == "bloodytabs@bloodytabs.dev", gecko
    assert "nativeMessaging" in geo_manifest.get("permissions", []), geo_manifest
    assert "sessions" in geo_manifest.get("permissions", []), geo_manifest
    assert "const ADAPTER_NAME = `bloodytabs-firefox-adapter/${EXTENSION_VERSION}`;" in geo_background
    assert "browser_family: family" in geo_background

    # Both extension validators must reject the same envelope/payload/protocol
    # error shapes that the Blood decoder rejects (BUG-055).
    error_body = re.search(r"pub enum ErrorCode \{(.*?)\n\}", protocol, re.S).group(1)
    error_codes = {
        camel_to_snake(match.group(1))
        for match in re.finditer(r"^\s{4}([A-Z][A-Za-z0-9]+)", error_body, re.M)
    }
    node = shutil.which("node")
    node_script = r"""
const fs = require('fs');
const path = process.argv[1];
const src = fs.readFileSync(path, 'utf8');
const prefix = src.slice(0, src.indexOf('function chromeErrorMessage'));
const validateIncoming = new Function(prefix + '\nreturn validateIncoming;')();
const valid = [
  {version: 1, request_id: 1, payload: {type: 'request_snapshot'}},
  {version: 1, payload: {type: 'client_hello', client_name: 'tui', client_version: '0.1'}},
  {version: 1, sequence: 2, payload: {type: 'error', error: {code: 'stale_tab_id', message: 'gone', tab_id: 't'}}},
  {version: 1, payload: {type: 'error', error: {code: 'command_failed', message: 'fail', field: 'x'}}},
];
const invalid = [
  {version: 1, extra: true, request_id: 1, payload: {type: 'request_snapshot'}},
  {version: 1, request_id: 1, payload: {type: 'request_snapshot', extra: true}},
  {version: 1, request_id: 1, payload: {type: 'close_tab', tab_id: 't', extra: true}},
  {version: 1, payload: {type: 'error', error: {code: 'made_up', message: 'x'}}},
  {version: 1, payload: {type: 'error', error: {code: 'command_failed', message: 'x', extra: 1}}},
  {version: 1, request_id: 1, sequence: -1, payload: {type: 'request_snapshot'}},
  {version: 1, request_id: 1, error: {code: 'made_up', message: 'x'}, payload: {type: 'request_snapshot'}},
];
for (const message of valid) {
  const result = validateIncoming(message);
  if (!result.ok) throw new Error(path + ' rejected valid ' + JSON.stringify(message) + ': ' + JSON.stringify(result));
}
for (const message of invalid) {
  const result = validateIncoming(message);
  if (result.ok) throw new Error(path + ' accepted invalid ' + JSON.stringify(message));
}
"""
    for label, path, source in (
        ("Chromium", background_path, background),
        ("Firefox/Zen", os.path.join(REPO, "adapters", "firefox", "background.js"), geo_background),
    ):
        codes_match = re.search(r"const ERROR_CODES = new Set\(\[(.*?)\]\);", source, re.S)
        assert codes_match, label
        adapter_error_codes = set(re.findall(r"'([a-z_]+)'", codes_match.group(1)))
        assert adapter_error_codes == error_codes, (label, sorted(error_codes - adapter_error_codes), sorted(adapter_error_codes - error_codes))
        assert "ALLOWED_PAYLOAD_FIELDS = new Map" in source, label
        assert "rejectUnknownFields(message, ENVELOPE_FIELDS" in source, label
        assert "rejectUnknownFields(payload, ALLOWED_PAYLOAD_FIELDS.get(type)" in source, label
        if node:
            subprocess.run([node, "-e", node_script, path], check=True)

    print(f"protocol compatibility smoke test: ok ({len(protocol_types)} payload types, {len(cap_fields)} capabilities, Chromium + Firefox/Zen, strict validators)")


if __name__ == "__main__":
    main()
