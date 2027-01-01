# Browser extension distribution preparation

This document records the store-facing facts established by the current
extension code. It is preparation material, not a store listing or release
approval. The AMO developer account is ready, but no listing identity, contact
information, or store URL is assumed here and nothing has been submitted.

## Data flow and listing disclosure

The Chromium and Firefox/Zen adapters read tab URLs, titles, identifiers,
window and tab state, and browser-native group metadata, then send snapshots
and events to the BloodyTabs native messaging host on the same computer. The
desktop app uses this information to display tabs and perform user-requested
tab operations. The adapters have no web host permissions, content scripts,
page-content reads, or remote telemetry/service calls. Session storage is used
for a random per-browser-session identity token. The browser session API is
used when the user requests restore of a recently closed tab.

Suggested concise store disclosure:

> BloodyTabs reads tab URLs, titles, identifiers, and state so its desktop app
> can display and manage your tabs. The extension sends this information to
> the BloodyTabs native app installed on your computer. It is not sent to a
> remote service.

For Chrome Web Store privacy fields, describe a single purpose of local browser
tab management, disclose browsing activity as data handled for that purpose,
and use the Chrome Web Store Limited Use affirmation only after the publisher
has verified the dashboard declaration and this policy against the submitted
package. The browser data is required for the extension's stated feature.

## Permission justifications

| Permission | User-facing reason |
| --- | --- |
| `tabs` | Read tab URLs, titles, identifiers, and state; observe tab changes; perform requested tab operations. |
| `tabGroups` | Read and manage native tab groups where the browser supports them. |
| `nativeMessaging` | Send tab snapshots/events to, and receive tab commands from, the local BloodyTabs desktop host. |
| `storage` | Keep a random browser-instance token in session storage so simultaneous browser instances remain distinct. |
| `alarms` | Retry the local native connection after the browser suspends or restarts the extension background. |
| `sessions` | Restore recently closed tabs when the user invokes BloodyTabs restore. |

## Firefox and Zen

Mozilla's data taxonomy treats tab URLs/titles and browsing-state information
as `browsingActivity`. The manifest declares it as required because the
extension's primary tab-management function cannot operate without sending
tab information to the native application. Firefox/Zen's built-in data
collection consent is enabled by declaring this data type. The declared
Firefox minimum is 140.0, the desktop version supporting that consent flow.
This raises the previous declared minimum from 128.0. Users on Firefox versions
128–139 can no longer install this release; the minimum should not be lowered
unless a compliant immediate custom consent experience is implemented for
those versions.

## Chromium native host identity

The public key currently embedded in `adapters/chromium/manifest.json`
derives Chromium extension ID
`hbifdeolpkkkidgfmiolfhppbjnjjbeb`. This matches the exact origin allowlisted
by `scripts/install-chromium-host.sh` and validated by
`scripts/lib/host-install-common.sh`.

Before a Chrome Web Store listing is published, the publisher must upload the
store-ready package to the developer dashboard, inspect the dashboard's Item
ID and public key, and compare the Item ID with the unpacked extension ID.
If the dashboard identity differs, do not publish or change the host allowlist
blindly: coordinate the final identity with the publisher and update the
manifest key, installer constant, validation, docs, and any installed host
manifests together. No Chrome Web Store item ID is asserted by this repository.

## Package and activation checklist

`scripts/package-extensions.sh` creates deterministic unsigned ZIP archives
containing only each manifest, background script and PNG icons. It does not create a
signed Firefox XPI or submit/publish anything.

Before an actual listing is activated, the maintainer still needs to:

1. Create the AMO listing using the prepared Mozilla developer account, then
   provide its listing identity, branding/artwork, and any requested contact
   details.
2. Host `docs/PRIVACY.md` at a stable public HTTPS address and add that URL to
   the applicable store dashboard.
3. Confirm the listing text, permission/data declarations, and archive contents
   against the exact upload artifact.
4. Verify the Chrome dashboard Item ID/public key against the pinned Chromium
   identity and native-host allowlist.
5. Build and sign the Firefox/Zen release artifact through the selected
   distribution channel and test the install/update consent prompts.
6. Complete AMO metadata and review steps in the publisher account. Chrome
   Web Store and AUR activation remain deferred until their accounts/listings
   are ready.

Official policy references checked 2027-01-02:

- [Mozilla Add-on Policies](https://extensionworkshop.com/documentation/publish/add-on-policies/)
- [Firefox built-in data collection consent](https://extensionworkshop.com/documentation/develop/firefox-builtin-data-consent/)
- [Firefox `browser_specific_settings` manifest reference](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/manifest.json/browser_specific_settings)
- [Chrome Web Store Program Policies](https://developer.chrome.com/docs/webstore/program-policies/policies)
- [Chrome Web Store privacy fields](https://developer.chrome.com/docs/webstore/cws-dashboard-privacy)
- [Chrome extension manifest `key`](https://developer.chrome.com/docs/extensions/reference/manifest/key)
