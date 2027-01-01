# BloodyTabs browser extension privacy

Last reviewed: 2027-01-02

The BloodyTabs browser extension lets the BloodyTabs desktop application show
and manage browser tabs. It reads tab information needed for that feature,
including page URLs and titles, tab and window identifiers, and tab state. When
the extension is running, it sends this information and tab change events to
the BloodyTabs native messaging host installed on the same computer. The
desktop application uses the information to display tabs and carry out actions
requested by the user. The extension also uses the browser's session API when
the user requests a closed-tab restore.

This data flow is local between the browser extension and the native host. The
extension contains no remote service integration and does not send tab data to
BloodyTabs-operated servers or other third parties. The extension does not
read page contents or inject code into websites. Its session storage holds a
random browser-instance token for the current browser session; it does not
store tab URLs or titles there. Tab state held by the desktop application is
processed locally.

The extension needs browser tab access to list, observe, and operate on tabs;
native messaging to communicate with the installed desktop host; tab group
access for group features; alarms to reconnect after background suspension;
session access for the user's closed-tab restore command; and session storage
for a browser-instance token. The Chromium and Firefox/Zen builds declare
these permissions in their manifests.

Removing the extension stops this extension's data flow. The desktop
application and browser retain their own local settings and session data under
their respective behavior. This policy describes the browser extension and
its local native-messaging integration.

For Chrome Web Store publication, use this policy as the privacy policy URL
after it is hosted at a stable public HTTPS address. The listing must also
prominently disclose that tab URLs, titles, identifiers, and state are sent to
the local BloodyTabs desktop application for tab management, and that no
remote service receives that data.
