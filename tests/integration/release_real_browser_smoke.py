#!/usr/bin/env python3
"""M18 real-browser release-installation verification.

Uses isolated temporary HOME/profile directories only. For each available real
browser this verifies:
  fresh installer-generated registration -> browser launch -> native host ->
  actual BloodyTabs TUI snapshot; idempotent reinstall while running; host-path
  upgrade and relaunch; safe uninstall preserving unrelated files/profile data;
  recovery from a missing executable; refusal to overwrite unrelated manifests.

Firefox/Zen use supported temporary developer extension installation through
Marionette. Signature requirements are left at browser defaults; no unsigned
extension is installed persistently and no personal profile is touched.
"""

import fcntl
import json
import os
import pty
import re
import select
import shutil
import signal
import stat
import struct
import subprocess
import sys
import tempfile
import termios
import time
import urllib.parse
import urllib.request
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO = SCRIPT_DIR.parents[1]
TUI_BIN = REPO / "bloodytabs"
HOST_BIN = REPO / "bloodytabs-host"
INSTALL_CHROME = REPO / "scripts/install-chromium-host.sh"
INSTALL_FIREFOX = REPO / "scripts/install-firefox-host.sh"
INSTALL_ZEN = REPO / "scripts/install-zen-host.sh"
CHECK_INSTALL = REPO / "scripts/check-installation.sh"
CHROME_EXT = REPO / "adapters/chromium"
GECKO_EXT = REPO / "adapters/firefox"
CHROME_EXT_ID = "hbifdeolpkkkidgfmiolfhppbjnjjbeb"
GECKO_EXT_ID = "bloodytabs@bloodytabs.dev"

sys.path.insert(0, str(SCRIPT_DIR))
from tui_mock_pty_smoke import TerminalScreen  # noqa: E402
import gecko_adapter_smoke as gecko  # noqa: E402


def fail(message):
    raise AssertionError(message)


def run_cmd(args, *, env=None, cwd=None, expect=0):
    result = subprocess.run(
        [str(a) for a in args],
        cwd=str(cwd or REPO),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if expect is not None and result.returncode != expect:
        fail(
            f"command failed (expected exit {expect}, got {result.returncode}): {args}\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    return result


def read_manifest(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        fail(f"invalid manifest JSON at {path}: {exc}")
    return None


class PtyTui:
    def __init__(self, root, home, socket_path, name):
        self.root = root
        self.socket_path = socket_path
        self.name = name
        self.rows = 34
        self.cols = 150
        self.output = b""
        self.screen = TerminalScreen(self.rows, self.cols)
        self.closed = False
        env = os.environ.copy()
        env.update({
            "TERM": "xterm-256color",
            "COLORTERM": "truecolor",
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(Path(home) / ".config"),
            "XDG_CACHE_HOME": str(Path(home) / ".cache"),
            "BLOODYTABS_SOCKET": str(socket_path),
        })
        env.pop("BLOODYTABS_ADAPTER", None)
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            os.execve(str(TUI_BIN), ["bloodytabs", "--multi"], env)
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", self.rows, self.cols, 0, 0))
        deadline = time.time() + 8.0
        while not Path(socket_path).exists():
            if time.time() >= deadline:
                raise AssertionError(f"{name}: TUI socket did not appear: {socket_path}")
            time.sleep(0.05)

    def drain(self, seconds=0.1):
        end = time.time() + seconds
        while time.time() < end:
            ready, _, _ = select.select([self.fd], [], [], 0.03)
            if not ready:
                continue
            try:
                chunk = os.read(self.fd, 65536)
            except OSError:
                break
            if not chunk:
                break
            self.output += chunk
            self.screen.feed(chunk)

    def wait_for(self, needle, seconds=20.0):
        end = time.time() + seconds
        while time.time() < end:
            if needle in self.screen.text():
                return
            self.drain(0.1)
        raise AssertionError(
            f"{self.name}: timed out waiting for {needle!r}; screen:\n{self.screen.text()}"
        )

    def wait_browser_connected(self, browser_name, seconds=20.0):
        # The header now identifies a live browser with a solid connection dot
        # and its name (for example, "● Chromium"). A cached/offline instance
        # uses the hollow dot, so accepting the browser name alone could make
        # this startup smoke pass before the native host is connected.
        connected = re.compile(rf"(?:●|\*)\s+{re.escape(browser_name)}(?:\s|$)")
        end = time.time() + seconds
        while time.time() < end:
            if any(connected.search(line) for line in self.screen.text().splitlines()):
                return
            self.drain(0.1)
        raise AssertionError(
            f"{self.name}: timed out waiting for live {browser_name} connection; "
            f"screen:\n{self.screen.text()}"
        )

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            os.write(self.fd, b"q")
        except OSError:
            pass
        self.drain(0.5)
        waited, status = os.waitpid(self.pid, os.WNOHANG)
        if waited == 0:
            time.sleep(0.5)
            waited, status = os.waitpid(self.pid, os.WNOHANG)
        if waited != self.pid:
            try:
                os.kill(self.pid, signal.SIGKILL)
                os.waitpid(self.pid, 0)
            except OSError:
                pass
            raise AssertionError(f"{self.name}: TUI did not exit cleanly on q")
        code = os.waitstatus_to_exitcode(status)
        if code != 0:
            raise AssertionError(f"{self.name}: TUI exited with {code}")
        if b"\x1b[?1049l" not in self.output or b"\x1b[?25h" not in self.output:
            raise AssertionError(f"{self.name}: TUI did not restore terminal screen/cursor")
        try:
            os.close(self.fd)
        except OSError:
            pass

    def force_close(self):
        if self.closed:
            return
        self.closed = True
        try:
            os.kill(self.pid, signal.SIGKILL)
            os.waitpid(self.pid, 0)
        except OSError:
            pass
        try:
            os.close(self.fd)
        except OSError:
            pass


class ChromiumSession:
    def __init__(self, root, home, profile, socket_path):
        self.root = Path(root)
        self.home = Path(home)
        self.profile = Path(profile)
        self.socket_path = socket_path
        self.port = gecko.free_port()
        self.proc = None
        self.log = None

    def start(self):
        env = os.environ.copy()
        env.update({
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.home / ".config"),
            "XDG_CACHE_HOME": str(self.home / ".cache"),
            "BLOODYTABS_SOCKET": str(self.socket_path),
        })
        env.pop("BLOODYTABS_ADAPTER", None)
        chromium_bin = os.environ.get("CHROMIUM_BIN") or shutil.which("chromium") or "/usr/bin/chromium"
        self.log = open(self.root / "chromium.log", "w", encoding="utf-8")
        self.proc = subprocess.Popen(
            [
                chromium_bin,
                "--headless=new",
                "--no-sandbox",
                "--disable-gpu",
                "--no-first-run",
                "--no-default-browser-check",
                f"--user-data-dir={self.profile}",
                f"--disable-extensions-except={CHROME_EXT}",
                f"--load-extension={CHROME_EXT}",
                f"--remote-debugging-port={self.port}",
                "--remote-allow-origins=*",
                "about:blank",
            ],
            env=env,
            stdout=self.log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        deadline = time.time() + 12.0
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise AssertionError(f"chromium exited early with {self.proc.returncode}")
            try:
                urllib.request.urlopen(
                    f"http://127.0.0.1:{self.port}/json/version", timeout=1
                ).read()
                return
            except Exception:
                time.sleep(0.1)
        raise AssertionError("chromium DevTools endpoint did not become ready")

    def add_marker_tab(self, title):
        url = "data:text/html," + urllib.parse.quote(f"<title>{title}</title>{title}")
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/json/new?" + urllib.parse.quote(url, safe=""),
            method="PUT",
        )
        urllib.request.urlopen(req, timeout=5).read()

    def stop(self):
        if self.proc is not None and self.proc.poll() is None:
            try:
                os.killpg(os.getpgid(self.proc.pid), signal.SIGTERM)
                self.proc.wait(timeout=5)
            except Exception:
                try:
                    os.killpg(os.getpgid(self.proc.pid), signal.SIGKILL)
                    self.proc.wait(timeout=3)
                except Exception:
                    pass
        if self.log is not None:
            self.log.close()
            self.log = None


class GeckoSession:
    def __init__(self, root, home, profile, socket_path, browser_bin, label):
        self.root = Path(root)
        self.home = Path(home)
        self.profile = Path(profile)
        self.socket_path = socket_path
        self.browser_bin = str(browser_bin)
        self.label = label
        self.port = gecko.free_port()
        self.proc = None
        self.log = None
        self.raw = None
        self.mn = None

    def start(self):
        self.profile.mkdir(parents=True, exist_ok=True)
        (self.profile / "user.js").write_text(
            f'user_pref("marionette.port", {self.port});\n'
            'user_pref("browser.startup.page", 0);\n'
            'user_pref("browser.shell.checkDefaultBrowser", false);\n'
            'user_pref("browser.aboutwelcome.enabled", false);\n'
            'user_pref("datareporting.policy.dataSubmissionEnabled", false);\n'
            'user_pref("toolkit.telemetry.enabled", false);\n',
            encoding="utf-8",
        )
        env = os.environ.copy()
        env.update({
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.home / ".config"),
            "XDG_CACHE_HOME": str(self.home / ".cache"),
            "MOZ_HEADLESS": "1",
            "MOZ_CRASHREPORTER_DISABLE": "1",
            "MOZ_DISABLE_AUTO_SAFE_MODE": "1",
            "MOZ_REMOTE_ALLOW_SYSTEM_ACCESS": "1",
            "BLOODYTABS_SOCKET": str(self.socket_path),
        })
        env.pop("BLOODYTABS_ADAPTER", None)
        self.log = open(self.root / f"browser-{self.label}.log", "wb")
        self.proc = subprocess.Popen(
            [
                self.browser_bin,
                "--headless",
                "--no-remote",
                "--profile",
                str(self.profile),
                "--marionette",
            ],
            env=env,
            stdout=self.log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        self.raw = gecko.connect_marionette(self.port, self.proc)
        self.mn = gecko.Marionette(self.raw)
        greeting = self.mn.recv_packet()
        assert greeting.get("applicationType") == "gecko", greeting
        self.mn.command("WebDriver:NewSession", {"capabilities": {}})
        self.mn.command("Marionette:SetContext", {"value": "chrome"})
        self.mn.command("Addon:Install", {"path": str(GECKO_EXT), "temporary": True})

    def add_marker_tab(self, title):
        url = "data:text/html," + urllib.parse.quote(f"<title>{title}</title>{title}")
        script = (
            "const tab = gBrowser.addTab(" + json.dumps(url) + ", "
            "{ triggeringPrincipal: Services.scriptSecurityManager.getSystemPrincipal() }); "
            "return true;"
        )
        self.mn.command("WebDriver:ExecuteScript", {"script": script, "args": []})

    def stop(self):
        if self.mn is not None:
            try:
                self.mn.command("Marionette:Quit", {"flags": []})
            except Exception:
                pass
        if self.raw is not None:
            try:
                self.raw.close()
            except OSError:
                pass
        if self.proc is not None and self.proc.poll() is None:
            try:
                os.killpg(os.getpgid(self.proc.pid), signal.SIGTERM)
                self.proc.wait(timeout=8)
            except Exception:
                try:
                    os.killpg(os.getpgid(self.proc.pid), signal.SIGKILL)
                except Exception:
                    pass
        if self.log is not None:
            self.log.close()
            self.log = None
        self.mn = None
        self.raw = None


class Flow:
    def __init__(self, name, kind, browser_bin=None):
        self.name = name
        self.kind = kind  # chromium | firefox | zen
        self.browser_bin = browser_bin
        self.root = Path(tempfile.mkdtemp(prefix=f"bt-m18-{name}-"))
        self.home = self.root / "home"
        self.profile = self.root / "profile"
        self.home.mkdir()
        self.profile.mkdir()
        self.installer = {
            "chromium": INSTALL_CHROME,
            "firefox": INSTALL_FIREFOX,
            "zen": INSTALL_ZEN,
        }[kind]
        self.check_flag = {
            "chromium": "--chromium",
            "firefox": "--firefox",
            "zen": "--zen",
        }[kind]
        if kind == "chromium":
            self.manifest = self.profile / "NativeMessagingHosts" / "com.bloodytabs.host.json"
            self.manifest_dir = self.manifest.parent
        else:
            self.manifest = self.home / ".mozilla" / "native-messaging-hosts" / "com.bloodytabs.host.json"
            self.manifest_dir = self.manifest.parent
        self.manifest_dir.mkdir(parents=True, exist_ok=True)
        self.unrelated_manifest = self.manifest_dir / "com.example.unrelated.json"
        self.unrelated_manifest.write_text(
            json.dumps({"name": "com.example.unrelated", "type": "stdio", "path": "/nonexistent"}) + "\n",
            encoding="utf-8",
        )
        self.unrelated_file = self.manifest_dir / "user-keep.txt"
        self.unrelated_file.write_text("unrelated config must survive\n", encoding="utf-8")
        self.profile_sentinel = self.profile / "profile-sentinel.txt"
        self.profile_sentinel.write_text("browser profile data must survive\n", encoding="utf-8")
        self.env = os.environ.copy()
        self.env.update({
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.home / ".config"),
            "XDG_CACHE_HOME": str(self.home / ".cache"),
            "LC_ALL": "C",
        })
        self.env.pop("BLOODYTABS_ADAPTER", None)
        if kind == "chromium":
            self.env["BLOODTABS_CHROMIUM_PROFILE"] = str(self.profile)
            self.env.pop("BLOODTABS_FIREFOX_HOME", None)
        else:
            self.env["BLOODTABS_FIREFOX_HOME"] = str(self.home)
            self.env.pop("BLOODTABS_CHROMIUM_PROFILE", None)
        self.env["BLOODYTABS_SOCKET"] = str(self.root / "bridge.sock")
        self.unrelated_manifest_bytes = self.unrelated_manifest.read_bytes()
        self.steps = []

    def run_installer(self, args, expect=0):
        return run_cmd(
            [self.installer] + list(args),
            env=self.env,
            cwd=self.root,
            expect=expect,
        )

    def run_check(self, expect=0):
        return run_cmd(
            [CHECK_INSTALL, self.check_flag],
            env=self.env,
            cwd=self.root,
            expect=expect,
        )

    def assert_manifest_valid(self, expected_host):
        if not self.manifest.is_file() or self.manifest.is_symlink():
            fail(f"{self.name}: manifest missing or symlink: {self.manifest}")
        mode = stat.S_IMODE(self.manifest.stat().st_mode)
        assert mode == 0o644, f"{self.name}: unexpected manifest mode {oct(mode)}"
        assert self.manifest.stat().st_uid == os.geteuid(), f"{self.name}: unexpected owner"
        data = read_manifest(self.manifest)
        assert data["name"] == "com.bloodytabs.host", data
        assert data["type"] == "stdio", data
        assert data["path"] == str(Path(expected_host).resolve()), (data["path"], expected_host)
        assert Path(data["path"]).is_absolute(), data["path"]
        if self.kind == "chromium":
            assert data["allowed_origins"] == [f"chrome-extension://{CHROME_EXT_ID}/"], data
        else:
            assert data["allowed_extensions"] == [GECKO_EXT_ID], data
        assert self.unrelated_manifest.read_bytes() == self.unrelated_manifest_bytes
        assert self.unrelated_file.read_text(encoding="utf-8") == "unrelated config must survive\n"

    def new_browser_session(self, socket_path, label):
        if self.kind == "chromium":
            return ChromiumSession(self.root, self.home, self.profile, socket_path)
        return GeckoSession(
            self.root,
            self.home,
            self.profile,
            socket_path,
            self.browser_bin,
            label,
        )

    def verify_tui_snapshot(self, marker_title, label):
        tui = PtyTui(self.root, self.home, self.env["BLOODYTABS_SOCKET"], f"{self.name}-{label}")
        browser = self.new_browser_session(self.env["BLOODYTABS_SOCKET"], label)
        browser_name = {
            "chromium": "Chromium",
            "firefox": "Firefox",
            "zen": "Zen Browser",
        }[self.kind]
        try:
            browser.start()
            tui.wait_browser_connected(browser_name, 25.0)
            browser.add_marker_tab(marker_title)
            tui.wait_for(marker_title, 20.0)
            # The marker is opened after the connection indicator appears. Check
            # the indicator again after it is rendered so an offline cached tab
            # cannot satisfy the snapshot assertion.
            tui.wait_browser_connected(browser_name, 1.0)
            self.steps.append(f"{label}: browser connected and TUI received marker snapshot {marker_title!r}")
        finally:
            browser.stop()
            tui.close()
        # TUI exited cleanly and socket was cleaned up.
        deadline = time.time() + 5.0
        while Path(self.env["BLOODYTABS_SOCKET"]).exists() and time.time() < deadline:
            time.sleep(0.05)
        assert not Path(self.env["BLOODYTABS_SOCKET"]).exists(), f"{self.name}: TUI socket not cleaned up"

    def execute(self):
        if not TUI_BIN.is_file() or not os.access(TUI_BIN, os.X_OK):
            fail(f"missing executable TUI binary: {TUI_BIN}")
        if not HOST_BIN.is_file() or not os.access(HOST_BIN, os.X_OK):
            fail(f"missing executable host binary: {HOST_BIN}")

        # A. Fresh install via the actual user-facing installer.
        result = self.run_installer([str(HOST_BIN)])
        assert "Registered BloodyTabs native host" in result.stdout
        self.assert_manifest_valid(HOST_BIN)
        result = self.run_check()
        assert "installation check ok" in result.stdout
        self.steps.append("fresh installer manifest JSON/path/mode/owner/origin checks passed")

        # A continuation. Real browser + actual TUI snapshot.
        self.verify_tui_snapshot(f"M18 Fresh {self.name}", "fresh")

        # B. Idempotent reinstall while the existing browser/session state exists;
        # verify then a retained unrelated file and profile data remain intact.
        before = self.manifest.read_bytes()
        before_stat = self.manifest.stat()
        result = self.run_installer([str(HOST_BIN)])
        assert "already up to date" in result.stdout
        assert self.manifest.read_bytes() == before
        after_stat = self.manifest.stat()
        assert after_stat.st_ino == before_stat.st_ino, f"{self.name}: idempotent reinstall replaced manifest inode"
        assert after_stat.st_mtime_ns == before_stat.st_mtime_ns, f"{self.name}: idempotent reinstall rewrote manifest"
        self.assert_manifest_valid(HOST_BIN)
        self.run_check()
        assert self.profile_sentinel.read_text(encoding="utf-8") == "browser profile data must survive\n"
        self.steps.append("idempotent reinstall preserved manifest bytes/inode/mtime, unrelated files, and profile data")

        # Upgrade to a changed absolute executable path and prove the real
        # browser discovers/launches that path through the updated manifest.
        alt_host = self.root / "alternate-host" / "bloodytabs-host"
        alt_host.parent.mkdir(parents=True)
        shutil.copy2(HOST_BIN, alt_host)
        alt_host.chmod(0o755)
        result = self.run_installer([str(alt_host)])
        assert "Registered BloodyTabs native host" in result.stdout
        self.assert_manifest_valid(alt_host)
        self.run_check()
        self.verify_tui_snapshot(f"M18 Upgrade {self.name}", "upgrade")
        self.steps.append("host-path upgrade manifest verified and real browser/TUI snapshot received after relaunch")

        # C. Uninstall only the owned registration; retain unrelated files,
        # binaries, extension directories, and profile data.
        result = self.run_installer(["--uninstall"])
        assert "Removed BloodyTabs native host manifest" in result.stdout
        assert not self.manifest.exists() and not self.manifest.is_symlink()
        assert self.unrelated_manifest.read_bytes() == self.unrelated_manifest_bytes
        assert self.unrelated_file.read_text(encoding="utf-8") == "unrelated config must survive\n"
        assert HOST_BIN.is_file() and alt_host.is_file()
        assert CHROME_EXT.is_dir() and GECKO_EXT.is_dir()
        assert self.profile_sentinel.read_text(encoding="utf-8") == "browser profile data must survive\n"
        result = self.run_check(expect=None)
        assert result.returncode != 0
        assert "not registered" in result.stderr
        result = self.run_installer(["--uninstall"])
        assert "nothing to remove" in result.stdout
        self.steps.append("uninstall removed only owned manifest, retained unrelated files/profile/binaries/extensions, second uninstall no-op")

        # D. Recovery from intentionally incomplete installation: missing
        # manifest and recognized manifest pointing to a deleted executable.
        missing_host = self.root / "vanishing-host" / "bloodytabs-host"
        missing_host.parent.mkdir(parents=True)
        shutil.copy2(HOST_BIN, missing_host)
        missing_host.chmod(0o755)
        self.run_installer([str(missing_host)])
        missing_host.unlink()
        result = self.run_check(expect=None)
        assert result.returncode != 0
        assert "missing" in result.stderr
        self.run_installer([str(HOST_BIN)])
        self.run_check()
        self.assert_manifest_valid(HOST_BIN)
        self.steps.append("diagnostics detected missing registered executable; reinstall recovered safely")

        # Ambiguous/unrelated manifest at the owned filename must not be
        # overwritten or removed.
        unrelated_target = b'{"name": "some-other-tool", "type": "stdio"}\n'
        self.manifest.write_bytes(unrelated_target)
        result = self.run_installer([str(HOST_BIN)], expect=None)
        assert result.returncode != 0
        assert "not a recognized BloodyTabs" in result.stderr
        assert self.manifest.read_bytes() == unrelated_target
        result = self.run_installer(["--uninstall"], expect=None)
        assert result.returncode != 0
        assert "not a recognized BloodyTabs" in result.stderr
        assert self.manifest.read_bytes() == unrelated_target
        result = self.run_check(expect=None)
        assert result.returncode != 0
        assert "not a recognized BloodyTabs" in result.stderr
        self.steps.append("ambiguous/unrelated manifest refused by install/check/uninstall and left unchanged")

        for step in self.steps:
            print(f"{self.name}: {step}")
        print(f"{self.name}: M18 real-browser installation verification: ok")
        return self.steps

    def cleanup(self):
        shutil.rmtree(self.root, ignore_errors=True)


def available_binary(kind):
    if kind == "chromium":
        return os.environ.get("CHROMIUM_BIN") or shutil.which("chromium") or "/usr/bin/chromium"
    if kind == "firefox":
        return os.environ.get("FIREFOX_BIN") or shutil.which("firefox") or "/usr/bin/firefox"
    return os.environ.get("ZEN_BIN") or shutil.which("zen-browser") or "/usr/bin/zen-browser"


def browser_version(path):
    try:
        result = subprocess.run(
            [str(path), "--version"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=10,
        )
        return result.stdout.strip() or "unknown version"
    except Exception as exc:
        return f"unavailable ({exc})"


def main():
    selected = sys.argv[1:] or ["all"]
    kinds = ["chromium", "firefox", "zen"] if selected == ["all"] else selected
    if any(k not in ("chromium", "firefox", "zen") for k in kinds):
        print("usage: release_real_browser_smoke.py [chromium|firefox|zen|all]", file=sys.stderr)
        return 2

    tested = 0
    failed = 0
    skipped = []
    for kind in kinds:
        binary = available_binary(kind)
        if not Path(binary).is_file() or not os.access(binary, os.X_OK):
            line = f"{kind}: unavailable binary ({binary})"
            print(line)
            skipped.append(line)
            if selected != ["all"]:
                return 2
            continue
        version = browser_version(binary)
        print(f"{kind}: binary={binary} version={version}")
        if kind in ("firefox", "zen"):
            print(f"{kind}: developer/temporary extension install only (no signature pref changes)")
        flow = Flow(kind, kind, binary)
        try:
            flow.execute()
            tested += 1
        except Exception as exc:
            failed += 1
            print(f"{kind}: FAILED: {exc}", file=sys.stderr)
            if flow.steps:
                for step in flow.steps:
                    print(f"{kind}: completed-before-failure: {step}")
            # Keep failure visible and continue other browsers.
        finally:
            flow.cleanup()

    if failed:
        print(f"M18 real-browser verification: {failed} failed, {tested} passed, {len(skipped)} unavailable")
        return 1
    if tested == 0:
        print("M18 real-browser verification: no browsers tested")
        return 2
    print(f"M18 real-browser verification: {tested} passed, {len(skipped)} unavailable")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
