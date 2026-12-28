#!/usr/bin/env python3
"""Static protocol compatibility checks between Blood and the Chromium adapter.

This test prevents wire-type and capability drift without starting a browser.
Runtime behavior (including real Chromium and unknown-command handling) is
covered by chromium_adapter_smoke.py and stabilization_chromium_smoke.py.
"""

import json
import os
import re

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

    print(f"protocol compatibility smoke test: ok ({len(protocol_types)} payload types, {len(cap_fields)} capabilities)")


if __name__ == "__main__":
    main()
