#!/usr/bin/env python3
"""Release/install/package tooling tests (CI-safe, no browser required).

Exercises native-host install/check/uninstall/upgrade safety in isolated
temporary directories, deterministic unsigned extension packaging, release
bundle reproducibility in a temporary fixture (never modifying repository
LICENSE), shell syntax, manifest metadata and local documentation links.
"""

import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO = SCRIPT_DIR.parents[1]
SCRIPTS = REPO / "scripts"
PLACEHOLDER = "[COPYRIGHT HOLDER — MAINTAINER CONFIRMATION REQUIRED]"


def fail(message):
    raise AssertionError(message)


def run(args, *, env=None, cwd=None, expect=0):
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
            f"command failed (expected {expect}, got {result.returncode}): {args}\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    return result


def clean_env(home):
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(home),
        "LC_ALL": "C",
    }
    if "TMPDIR" in os.environ:
        env["TMPDIR"] = os.environ["TMPDIR"]
    return env


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_text_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def make_fake_host(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    path.chmod(0o755)
    return path


def test_shell_and_metadata():
    # CI must keep Blood's bootstrap script out of the checkout root, where it
    # would overwrite BloodyTabs' own install.sh before this suite runs.
    workflows = [REPO / ".github/workflows/ci.yml", REPO / ".github/workflows/release.yml"]
    for workflow_path in workflows:
        if not workflow_path.exists():
            continue
        workflow = workflow_path.read_text(encoding="utf-8")
        if "tools/install/install.sh" in workflow:
            assert 'installer="$RUNNER_TEMP/blood-install.sh"' in workflow, workflow_path
            assert ' -o "$installer"' in workflow, workflow_path
            assert 'sh "$installer" --version "$BLOOD_VERSION"' in workflow, workflow_path
            assert "curl -fsSLO https://github.com/anomalyco/blood/raw/HEAD/tools/install/install.sh" not in workflow, workflow_path

    scripts = sorted(SCRIPTS.glob("*.sh")) + sorted((SCRIPTS / "lib").glob("*.sh"))
    assert scripts, "no shell scripts found"
    for script in scripts:
        run(["sh", "-n", script], expect=0)
    for name in (
        "install.sh",
        "check-installation.sh",
        "install-chromium-host.sh",
        "install-firefox-host.sh",
        "install-zen-host.sh",
        "package-extensions.sh",
        "package-release.sh",
    ):
        path = (REPO / name) if name == "install.sh" else (SCRIPTS / name)
        assert path.exists(), path
        assert os.access(path, os.X_OK), f"script not executable: {path}"
    assert os.access(REPO / "bootstrap.sh", os.X_OK), "bootstrap.sh is not executable"
    run(["sh", "-n", REPO / "bootstrap.sh"], expect=0)

    package = (REPO / "package.blood").read_text(encoding="utf-8")
    app_version = re.search(r'^\s*version: "([^"]+)"', package, re.M).group(1)
    toolchain = re.search(r'^\s*toolchain: "([^"]+)"', package, re.M).group(1)
    protocol = (REPO / "protocol" / "protocol.blood").read_text(encoding="utf-8")
    protocol_version = re.search(r"pub const PROTOCOL_VERSION: u16 = (\d+)u16", protocol).group(1)

    chromium_manifest = read_text_json(REPO / "adapters/chromium/manifest.json")
    gecko_manifest = read_text_json(REPO / "adapters/firefox/manifest.json")
    expected_permissions = [
        "tabs",
        "tabGroups",
        "nativeMessaging",
        "storage",
        "alarms",
        "sessions",
    ]
    for label, manifest in (("Chromium", chromium_manifest), ("Firefox/Zen", gecko_manifest)):
        assert manifest["manifest_version"] == 3, label
        assert manifest["permissions"] == expected_permissions, (label, manifest["permissions"])
        assert "host_permissions" not in manifest, label
        assert "content_scripts" not in manifest, label
        assert "optional_permissions" not in manifest, label
        assert re.fullmatch(r"\d+\.\d+\.\d+", manifest["version"]), label
    assert chromium_manifest["background"] == {"service_worker": "background.js"}
    assert len(chromium_manifest.get("key", "")) > 100
    assert gecko_manifest["background"] == {"scripts": ["background.js"]}
    assert "service_worker" not in gecko_manifest["background"]
    assert gecko_manifest["browser_specific_settings"]["gecko"]["id"] == "bloodytabs@bloodytabs.dev"
    for folder in ("chromium", "firefox"):
        background = (REPO / "adapters" / folder / "background.js").read_text(encoding="utf-8")
        manifest = read_text_json(REPO / "adapters" / folder / "manifest.json")
        extension_version = re.search(r"const EXTENSION_VERSION = '([^']+)';", background).group(1)
        assert extension_version == manifest["version"], folder
    assert protocol_version == "1"
    run([REPO / "scripts/check-version.sh", "--toolchain", toolchain], expect=0)

    node = shutil.which("node")
    if node:
        for js in (
            REPO / "adapters/chromium/background.js",
            REPO / "adapters/firefox/background.js",
            REPO / "tests/integration/adapter_reliability_mock_smoke.js",
            REPO / "tests/integration/zen_adapter_mock_smoke.js",
        ):
            run([node, "--check", js], expect=0)
    return {
        "app": app_version,
        "chromium": chromium_manifest["version"],
        "gecko": gecko_manifest["version"],
        "protocol": protocol_version,
        "toolchain": toolchain,
    }


def test_release_tags(app_version):
    validator = SCRIPTS / "validate-release-tag.py"
    assert validator.exists(), validator
    with tempfile.TemporaryDirectory(prefix="bloodytabs-release-tag-") as temporary:
        package = Path(temporary) / "package.blood"
        package.write_text(
            f'Package {{\n    version: "{app_version}"\n}}\n', encoding="utf-8"
        )
        for tag in (f"v{app_version}",):
            run([sys.executable, validator, tag, "--package", package], expect=0)
        for tag in (
            app_version,
            f"v{app_version}-rc.1",
            "v01.2.3",
            "v1.2.3-01",
            "v1.2.3-",
            "v1.2.3+build.1",
        ):
            result = run(
                [sys.executable, validator, tag, "--package", package], expect=None
            )
            assert result.returncode != 0, f"invalid release tag accepted: {tag}"

        prerelease_package = Path(temporary) / "prerelease.package.blood"
        prerelease_package.write_text(
            'Package {\n    version: "1.2.3-rc.1"\n}\n', encoding="utf-8"
        )
        run(
            [sys.executable, validator, "v1.2.3-rc.1", "--package", prerelease_package],
            expect=0,
        )


def test_release_workflow():
    workflow = (REPO / ".github/workflows/release.yml").read_text(encoding="utf-8")
    assert 'TMPDIR: ${{ runner.temp }}' not in workflow
    assert 'temp_dir="$RUNNER_TEMP/bloodytabs-tmp"' in workflow
    assert 'echo "TMPDIR=$temp_dir" >> "$GITHUB_ENV"' in workflow
    assert "actions/checkout@" in workflow
    assert "actions/upload-artifact@" in workflow
    assert "actions/download-artifact@" in workflow
    assert "softprops/action-gh-release@" in workflow
    for action in (
        "actions/checkout@",
        "actions/upload-artifact@",
        "actions/download-artifact@",
        "softprops/action-gh-release@",
    ):
        reference = re.search(re.escape(action) + r"([0-9a-f]+)", workflow)
        assert reference and len(reference.group(1)) == 40, f"action not pinned to full SHA: {action}"
    assert "github.event_name == 'workflow_dispatch'" in workflow
    assert "github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')" in workflow
    assert "draft: true" in workflow
    assert "generate_release_notes: true" in workflow
    assert "overwrite_files: false" in workflow
    assert "chrome://extensions" in workflow
    assert "Load unpacked" in workflow
    assert "contents: write" in workflow
    assert "blood build bloodytabs.host.main -o bloodytabs-host" in workflow
    assert "git merge-base --is-ancestor \"$GITHUB_SHA\" origin/main" in workflow


def exercise_installer(script, wrapper_script, manifest_path, env, work, allowed_key, allowed_value, host_name):
    created = manifest_path.parent / "unrelated-user-file.txt"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    created.write_text("keep me\n", encoding="utf-8")

    run([script, "--help"], env=env, cwd=work, expect=0)
    if wrapper_script is not None:
        run([wrapper_script, "--help"], env=env, cwd=work, expect=0)

    missing_host = work / "does-not-exist-host"
    result = run([script, missing_host], env=env, cwd=work, expect=None)
    assert result.returncode != 0
    assert "not found" in result.stderr
    assert not manifest_path.exists()

    host1 = make_fake_host(work / host_name / 'host "quoted" with space')
    host2 = make_fake_host(work / host_name / "host-two")
    result = run([script, host1], env=env, cwd=work, expect=0)
    assert "Registered BloodyTabs native host" in result.stdout
    assert manifest_path.is_file() and not manifest_path.is_symlink()
    assert stat.S_IMODE(manifest_path.stat().st_mode) == 0o644
    manifest = read_text_json(manifest_path)
    assert manifest["name"] == "com.bloodytabs.host"
    assert manifest["type"] == "stdio"
    assert manifest["path"] == str(host1.resolve())
    assert manifest[allowed_key] == [allowed_value]

    result = run([script, host1], env=env, cwd=work, expect=0)
    assert "already up to date" in result.stdout
    assert read_text_json(manifest_path)["path"] == str(host1.resolve())
    run([script, "--check"], env=env, cwd=work, expect=0)
    if wrapper_script is not None:
        run([wrapper_script, "--check"], env=env, cwd=work, expect=0)

    result = run([script, "--host", host2], env=env, cwd=work, expect=0)
    assert "Registered BloodyTabs native host" in result.stdout
    assert read_text_json(manifest_path)["path"] == str(host2.resolve())
    assert created.read_text(encoding="utf-8") == "keep me\n"

    host2.chmod(0o644)
    result = run([script, "--check"], env=env, cwd=work, expect=None)
    assert result.returncode != 0
    assert "not executable" in result.stderr
    host2.chmod(0o755)

    manifest_path.chmod(0o666)
    result = run([script, "--check"], env=env, cwd=work, expect=None)
    assert result.returncode != 0
    assert "group/world writable" in result.stderr
    manifest_path.chmod(0o644)

    # Invalid JSON must never be reported as a valid registration.
    manifest_path.write_text(
        "{\n"
        '  "name": "com.bloodytabs.host",\n'
        '  "description": "truncated",\n'
        f'  "path": "{host2.resolve()}",\n'
        '  "type": "stdio",\n'
        f'  "{allowed_key}": [\n'
        f'    "{allowed_value}"\n',
        encoding="utf-8",
    )
    malformed_bytes = manifest_path.read_bytes()
    result = run([script, "--check"], env=env, cwd=work, expect=None)
    assert result.returncode != 0
    assert "not valid JSON" in result.stderr
    assert manifest_path.read_bytes() == malformed_bytes
    result = run([script, host1], env=env, cwd=work, expect=None)
    assert result.returncode != 0
    assert "not a recognized BloodyTabs" in result.stderr
    assert manifest_path.read_bytes() == malformed_bytes
    result = run([script, "--uninstall"], env=env, cwd=work, expect=None)
    assert result.returncode != 0
    assert "not a recognized BloodyTabs" in result.stderr
    assert manifest_path.read_bytes() == malformed_bytes

    # Never overwrite an unrelated existing file.
    manifest_path.write_text('{"name": "someone-else"}\n', encoding="utf-8")
    unrelated_bytes = manifest_path.read_bytes()
    result = run([script, host1], env=env, cwd=work, expect=None)
    assert result.returncode != 0
    assert "not a recognized BloodyTabs" in result.stderr
    assert manifest_path.read_bytes() == unrelated_bytes
    result = run([script, "--uninstall"], env=env, cwd=work, expect=None)
    assert result.returncode != 0
    assert "not a recognized BloodyTabs" in result.stderr
    assert manifest_path.read_bytes() == unrelated_bytes
    result = run([script, "--check"], env=env, cwd=work, expect=None)
    assert result.returncode != 0
    assert "not a recognized BloodyTabs" in result.stderr

    # Never follow or remove a symlink at the manifest path.
    outside = work / "outside-sentinel.json"
    outside.write_text("DO NOT TOUCH\n", encoding="utf-8")
    manifest_path.unlink()
    manifest_path.symlink_to(outside)
    result = run([script, host1], env=env, cwd=work, expect=None)
    assert result.returncode != 0
    assert "symlink" in result.stderr
    assert manifest_path.is_symlink()
    assert outside.read_text(encoding="utf-8") == "DO NOT TOUCH\n"
    result = run([script, "--uninstall"], env=env, cwd=work, expect=None)
    assert result.returncode != 0
    assert "symlink" in result.stderr
    assert manifest_path.is_symlink()
    assert outside.read_text(encoding="utf-8") == "DO NOT TOUCH\n"
    result = run([script, "--check"], env=env, cwd=work, expect=None)
    assert result.returncode != 0
    assert "symlink" in result.stderr
    manifest_path.unlink()

    # Reinstall, uninstall, and verify idempotent missing-file uninstall.
    run([script, host1], env=env, cwd=work, expect=0)
    result = run([script, "--uninstall"], env=env, cwd=work, expect=0)
    assert "Removed BloodyTabs native host manifest" in result.stdout
    assert not manifest_path.exists()
    assert created.read_text(encoding="utf-8") == "keep me\n"
    assert host1.exists()
    result = run([script, "--uninstall"], env=env, cwd=work, expect=0)
    assert "nothing to remove" in result.stdout

    # Invalid combinations/options fail clearly without writing.
    run([script, "--unknown-option"], env=env, cwd=work, expect=2)
    run([script, "--uninstall", host1], env=env, cwd=work, expect=1)
    run([script, "--host"], env=env, cwd=work, expect=2)


def test_bootstrap():
    with tempfile.TemporaryDirectory(prefix="bootstrap-smoke-") as temp:
        work = Path(temp)
        fake_bin = work / "bin"
        fake_bin.mkdir()
        payload = work / "payload"
        payload.mkdir()
        archive_name = "bloodytabs-1.2.3-beta.1-linux-x86_64.tar.gz"
        bundle_name = archive_name.removesuffix(".tar.gz")
        bundle = work / bundle_name
        bundle.mkdir()
        installer = bundle / "install.sh"
        installer.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$BOOTSTRAP_ARGS"\n', encoding="utf-8")
        installer.chmod(0o755)
        archive = payload / archive_name
        with tarfile.open(archive, "w:gz") as output:
            output.add(bundle, arcname=bundle_name)
        digest = sha256(archive)
        (payload / "SHA256SUMS").write_text(f"{digest}  {archive_name}\n", encoding="ascii")
        release = {
            "tag_name": "v1.2.3-beta.1",
            "prerelease": True,
            "assets": [
                {"name": archive_name, "browser_download_url": f"https://github.com/test/releases/{archive_name}"},
                {"name": "SHA256SUMS", "browser_download_url": "https://github.com/test/releases/SHA256SUMS"},
            ],
        }
        (payload / "release.json").write_text(json.dumps(release), encoding="utf-8")
        fake_curl = fake_bin / "curl"
        fake_curl.write_text(
            "#!/bin/sh\n"
            "out= url=\n"
            "while [ $# -gt 0 ]; do\n"
            "  case $1 in -o) out=$2; shift 2 ;; -*) shift ;; *) url=$1; shift ;; esac\n"
            "done\n"
            "[ \"${BOOTSTRAP_FAILURE:-}\" != unavailable ] || exit 22\n"
            "case $url in */releases/tags/v1.2.3-beta.1) source=$BOOTSTRAP_FIXTURE/release.json ;; */SHA256SUMS) source=$BOOTSTRAP_FIXTURE/SHA256SUMS ;; */*.tar.gz) source=$BOOTSTRAP_FIXTURE/$(basename \"$url\") ;; *) exit 2 ;; esac\n"
            "cp \"$source\" \"$out\"\n",
            encoding="utf-8",
        )
        fake_curl.chmod(0o755)
        fake_id = fake_bin / "id"
        fake_id.write_text("#!/bin/sh\nprintf '1000\\n'\n", encoding="utf-8")
        fake_id.chmod(0o755)
        args_file = work / "args"
        env = clean_env(work / "home")
        env.update(
            {
                "PATH": f"{fake_bin}:{env['PATH']}",
                "BOOTSTRAP_FIXTURE": str(payload),
                "BOOTSTRAP_ARGS": str(args_file),
            }
        )
        run([REPO / "bootstrap.sh", "--version", "1.2.3-beta.1", "--all", "--dry-run"], env=env)
        assert args_file.read_text(encoding="utf-8").splitlines() == ["--all", "--dry-run"]

        (payload / "SHA256SUMS").write_text(f"{'0' * 64}  {archive_name}\n", encoding="ascii")
        result = run([REPO / "bootstrap.sh", "--version", "1.2.3-beta.1", "--all"], env=env, expect=None)
        assert result.returncode != 0 and "SHA-256 verification failed" in result.stderr

        env["BOOTSTRAP_FAILURE"] = "unavailable"
        result = run([REPO / "bootstrap.sh", "--version", "1.2.3-beta.1", "--all"], env=env, expect=None)
        assert result.returncode != 0 and "could not fetch" in result.stderr, result.stderr


def test_installers():
    with tempfile.TemporaryDirectory(prefix="m18-install-tests-") as temp:
        work = Path(temp)
        home = work / "home"
        home.mkdir()
        env = clean_env(home)
        profile = work / "custom chromium profile"
        env["BLOODTABS_CHROMIUM_PROFILE"] = str(profile)
        chromium_manifest = profile / "NativeMessagingHosts" / "com.bloodytabs.host.json"
        exercise_installer(
            SCRIPTS / "install-chromium-host.sh",
            None,
            chromium_manifest,
            env,
            work,
            "allowed_origins",
            "chrome-extension://hbifdeolpkkkidgfmiolfhppbjnjjbeb/",
            "chromium-host",
        )
        env["BLOODTABS_FIREFOX_HOME"] = str(home)
        gecko_manifest = home / ".mozilla" / "native-messaging-hosts" / "com.bloodytabs.host.json"
        exercise_installer(
            SCRIPTS / "install-firefox-host.sh",
            SCRIPTS / "install-zen-host.sh",
            gecko_manifest,
            env,
            work,
            "allowed_extensions",
            "bloodytabs@bloodytabs.dev",
            "gecko-host",
        )

        # Check both registrations through the aggregate diagnostics command.
        host = make_fake_host(work / "shared-host")
        run([SCRIPTS / "install-chromium-host.sh", host], env=env, cwd=work, expect=0)
        run([SCRIPTS / "install-firefox-host.sh", host], env=env, cwd=work, expect=0)
        result = run(
            [SCRIPTS / "check-installation.sh", "--chromium"],
            env=env,
            cwd=work,
            expect=0,
        )
        assert "installation check ok" in result.stdout
        result = run(
            [SCRIPTS / "check-installation.sh", "--all"],
            env=env,
            cwd=work,
            expect=0,
        )
        assert "Chromium" in result.stdout and "Firefox/Zen" in result.stdout

        # Relative configured paths resolve from the caller's working directory.
        relative_env = clean_env(home)
        relative_env["BLOODTABS_CHROMIUM_PROFILE"] = "relative-profile"
        host_rel = make_fake_host(work / "relative-host")
        run([SCRIPTS / "install-chromium-host.sh", host_rel], env=relative_env, cwd=work, expect=0)
        assert (work / "relative-profile" / "NativeMessagingHosts" / "com.bloodytabs.host.json").is_file()

        # Unified entry point uses only an explicit isolated prefix and supports
        # fresh install, idempotent upgrade, check, and safe uninstall.
        unified_prefix = work / "unified-prefix"
        unified_repo = work / "unified-source"
        unified_repo.mkdir()
        shutil.copy2(REPO / "install.sh", unified_repo / "install.sh")
        shutil.copytree(SCRIPTS, unified_repo / "scripts")
        shutil.copytree(REPO / "adapters", unified_repo / "adapters")
        make_fake_host(unified_repo / "bloodytabs")
        make_fake_host(unified_repo / "bloodytabs-host")
        unified = unified_repo / "install.sh"
        run([unified, "--chromium", "--firefox", "--prefix", unified_prefix], cwd=work, expect=0)
        chromium_path = unified_prefix / ".config/chromium/NativeMessagingHosts/com.bloodytabs.host.json"
        gecko_path = unified_prefix / ".mozilla/native-messaging-hosts/com.bloodytabs.host.json"
        btb_path = unified_prefix / ".local/bin/btb"
        assert chromium_path.is_file() and gecko_path.is_file()
        assert read_text_json(chromium_path)["path"] == str((unified_prefix / ".local/bin/bloodytabs-host").resolve())
        assert (unified_prefix / ".local/bin/bloodytabs").is_file()
        assert btb_path.is_symlink() and os.readlink(btb_path) == "bloodytabs"
        assert btb_path.resolve() == (unified_prefix / ".local/bin/bloodytabs").resolve()
        assert (unified_prefix / ".local/bin/bloodytabs-install").is_file()
        app_target = unified_prefix / ".local/bin/bloodytabs"
        original_app = app_target.read_bytes()
        app_target.write_text("user-modified\n", encoding="utf-8")
        changed = run([unified, "--chromium", "--firefox", "--prefix", unified_prefix],
                      cwd=work, expect=None)
        assert changed.returncode != 0 and "was changed" in changed.stderr
        assert app_target.read_text(encoding="utf-8") == "user-modified\n"
        app_target.write_bytes(original_app)
        run([unified, "--chromium", "--firefox", "--prefix", unified_prefix], cwd=work, expect=0)
        assert btb_path.is_symlink() and os.readlink(btb_path) == "bloodytabs"
        installed_env = clean_env(unified_prefix)
        installed_env["XDG_CONFIG_HOME"] = str(unified_prefix / ".config")
        installed_cli = unified_prefix / ".local/bin/bloodytabs-install"
        run([installed_cli, "--chromium", "--firefox", "--check"], env=installed_env, cwd=work, expect=0)
        run([installed_cli, "--chromium", "--firefox", "--uninstall"], env=installed_env, cwd=work, expect=0)
        assert not chromium_path.exists() and not gecko_path.exists()
        assert not btb_path.exists() and not btb_path.is_symlink()
        assert not (unified_prefix / ".local/bin/bloodytabs").exists()
        assert not (unified_prefix / ".local/bin/bloodytabs-host").exists()
        assert not (unified_prefix / ".local/bin/bloodytabs-install").exists()

        # A normal install derives bin/config paths from HOME and creates the
        # same shortcut without changing any shell profile.
        normal_home = work / "normal-home"
        normal_home.mkdir()
        normal_env = clean_env(normal_home)
        run([unified, "--chromium"], env=normal_env, cwd=work, expect=0)
        normal_btb = normal_home / ".local/bin/btb"
        assert normal_btb.is_symlink() and os.readlink(normal_btb) == "bloodytabs"
        run([unified, "--chromium"], env=normal_env, cwd=work, expect=0)
        assert normal_btb.is_symlink() and os.readlink(normal_btb) == "bloodytabs"
        run([unified, "--chromium", "--check"], env=normal_env, cwd=work, expect=0)
        run([unified, "--chromium", "--uninstall"], env=normal_env, cwd=work, expect=0)
        assert not normal_btb.exists() and not normal_btb.is_symlink()

        # Existing user-owned btb files and symlinks are never claimed or
        # removed during install, upgrade, check, or uninstall.
        for collision in ("file", "symlink"):
            collision_prefix = work / f"btb-collision-{collision}"
            collision_bin = collision_prefix / ".local/bin"
            collision_bin.mkdir(parents=True)
            collision_btb = collision_bin / "btb"
            collision_target = work / f"btb-sentinel-{collision}"
            collision_target.write_text("keep this user command\n", encoding="utf-8")
            if collision == "file":
                collision_btb.write_text("keep this user command\n", encoding="utf-8")
            else:
                collision_btb.symlink_to(collision_target)
            original_link = os.readlink(collision_btb) if collision_btb.is_symlink() else None
            for flags in (
                ["--chromium", "--prefix", collision_prefix],
                ["--chromium", "--prefix", collision_prefix],
                ["--chromium", "--prefix", collision_prefix, "--check"],
            ):
                run([unified, *flags], cwd=work, expect=0)
            run([unified, "--chromium", "--prefix", collision_prefix, "--uninstall"], cwd=work, expect=0)
            if collision == "file":
                assert collision_btb.is_file() and not collision_btb.is_symlink()
                assert collision_btb.read_text(encoding="utf-8") == "keep this user command\n"
            else:
                assert collision_btb.is_symlink() and os.readlink(collision_btb) == original_link
                assert collision_target.read_text(encoding="utf-8") == "keep this user command\n"

        unsafe_prefix = work / "unsafe-prefix"
        unsafe_bin = unsafe_prefix / ".local/bin"
        unsafe_bin.mkdir(parents=True)
        sentinel = work / "unrelated-binary"
        sentinel.write_text("keep this\n", encoding="utf-8")
        (unsafe_bin / "bloodytabs").symlink_to(sentinel)
        unsafe = run([unified, "--chromium", "--prefix", unsafe_prefix], cwd=work, expect=None)
        assert unsafe.returncode != 0 and "unrecognized file" in unsafe.stderr
        assert (unsafe_bin / "bloodytabs").is_symlink()
        assert sentinel.read_text(encoding="utf-8") == "keep this\n"
        dry_prefix = work / "dry-prefix"
        dry_output = run([unified, "--chromium", "--prefix", dry_prefix,
                          "--dry-run"], cwd=work, expect=0).stdout
        assert "install-chromium-host.sh" in dry_output
        assert not dry_prefix.exists()


def test_packaging(versions):
    with tempfile.TemporaryDirectory(prefix="m18-package-tests-") as temp:
        work = Path(temp)
        out1 = work / "pkg-a"
        out2 = work / "pkg-b"
        run([SCRIPTS / "package-extensions.sh", "--out", out1], cwd=work, expect=0)
        run([SCRIPTS / "package-extensions.sh", "--out", out2], cwd=work, expect=0)
        chromium_zip = f"bloodytabs-chromium-extension-{versions['chromium']}.zip"
        gecko_zip = f"bloodytabs-firefox-zen-extension-{versions['gecko']}.zip"
        assert sorted(p.name for p in out1.iterdir()) == sorted([chromium_zip, gecko_zip])
        for name in (chromium_zip, gecko_zip):
            a = out1 / name
            b = out2 / name
            assert a.read_bytes() == b.read_bytes(), f"non-deterministic package: {name}"
            assert sha256(a) == sha256(b)
            with zipfile.ZipFile(a) as archive:
                icons = {str(n): f"icon-{n}.png" for n in (16, 32, 48, 64, 96, 128)}
                assert json.loads(archive.read("manifest.json"))["icons"] == icons
                assert archive.namelist() == ["background.js", "manifest.json", *icons.values()]
                for info in archive.infolist():
                    assert info.date_time == (1980, 1, 1, 0, 0, 0)
                    assert info.compress_type == zipfile.ZIP_STORED
                    assert (info.external_attr >> 16) == 0o100644
                    source_folder = "chromium" if "chromium" in name else "firefox"
                    assert archive.read(info.filename) == (
                        REPO / "adapters" / source_folder / info.filename
                    ).read_bytes()
                assert archive.comment == b""

        # Validate the finalized project license and third-party notice file.
        license_text = (REPO / "LICENSE").read_text(encoding="utf-8")
        assert PLACEHOLDER not in license_text
        assert "MIT License" in license_text
        assert "Copyright (c) 2026 Hamzah Shahbaz Khan" in license_text
        license_flat = " ".join(license_text.split())
        for phrase in (
            "Permission is hereby granted, free of charge",
            "The above copyright notice and this permission notice shall be included",
            'THE SOFTWARE IS PROVIDED "AS IS"',
            "IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE",
        ):
            assert phrase in license_flat, phrase
        notice_text = (REPO / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
        notice_flat = " ".join(notice_text.split())
        for phrase in (
            "Copyright (c) 2026 Anomaly",
            "UNICODE LICENSE V3",
            "Copyright © 1991-2026 Unicode, Inc.",
            "notcurses",
            "Copyright (c) Nick Black and notcurses contributors",
            "Apache License",
            "Version 2.0, January 2004",
            "END OF TERMS AND CONDITIONS",
            "Ghostty v1.3.1",
            "Copyright (c) Mitchell Hashimoto and Ghostty contributors",
        ):
            assert phrase in notice_flat, phrase

        # Build isolated fixture copies for packaging gate tests; never alter
        # the repository or generate a real release artifact.
        fixture = work / "fixture-repo"
        (fixture / "adapters").mkdir(parents=True)
        shutil.copytree(SCRIPTS, fixture / "scripts")
        shutil.copy2(REPO / "install.sh", fixture / "install.sh")
        shutil.copy2(REPO / "package.blood", fixture / "package.blood")
        shutil.copytree(REPO / "adapters" / "chromium", fixture / "adapters" / "chromium")
        shutil.copytree(REPO / "adapters" / "firefox", fixture / "adapters" / "firefox")
        shutil.copytree(REPO / "branding", fixture / "branding")
        shutil.copytree(REPO / "docs", fixture / "docs")
        for name in (
            "LICENSE",
            "THIRD_PARTY_NOTICES.md",
            "README.md",
            "CHANGELOG.md",
            "SECURITY.md",
        ):
            shutil.copy2(REPO / name, fixture / name)

        # The finalized repository LICENSE and THIRD_PARTY_NOTICES.md must pass
        # the packaging gate checks up to the expected missing-binary refusal,
        # without producing an artifact.
        missing_binary_out = work / "missing-binary-release"
        result = run(
            [fixture / "scripts/package-release.sh", "--out", missing_binary_out],
            cwd=work,
            expect=None,
        )
        assert result.returncode != 0
        assert "built executable missing or not executable" in result.stderr
        assert not missing_binary_out.exists()

        make_fake_host(fixture / "bloodytabs")
        make_fake_host(fixture / "bloodytabs-host")

        # Placeholder refusal remains enforced even when notices/binaries exist.
        (fixture / "LICENSE").write_text(
            license_text.replace("Hamzah Shahbaz Khan", PLACEHOLDER),
            encoding="utf-8",
        )
        blocked_out = work / "blocked-release"
        result = run(
            [fixture / "scripts/package-release.sh", "--out", blocked_out],
            cwd=work,
            expect=None,
        )
        assert result.returncode != 0
        assert "placeholder" in result.stderr
        assert not blocked_out.exists()
        (fixture / "LICENSE").write_text(
            license_text.replace("Hamzah Shahbaz Khan", "M18 Packaging Test Fixture"),
            encoding="utf-8",
        )

        # A finalized LICENSE alone is insufficient: missing or empty notice
        # files must both refuse before creating output.
        missing_notice_out = work / "missing-notice-release"
        (fixture / "THIRD_PARTY_NOTICES.md").unlink()
        result = run(
            [fixture / "scripts/package-release.sh", "--out", missing_notice_out],
            cwd=work,
            expect=None,
        )
        assert result.returncode != 0
        assert "THIRD_PARTY_NOTICES.md" in result.stderr
        assert not missing_notice_out.exists()
        empty_notice_out = work / "empty-notice-release"
        (fixture / "THIRD_PARTY_NOTICES.md").write_text("", encoding="utf-8")
        result = run(
            [fixture / "scripts/package-release.sh", "--out", empty_notice_out],
            cwd=work,
            expect=None,
        )
        assert result.returncode != 0
        assert "THIRD_PARTY_NOTICES.md" in result.stderr
        assert not empty_notice_out.exists()
        fixture_notice = "M18 packaging test fixture notice bundle (not a real release notice).\n"
        (fixture / "THIRD_PARTY_NOTICES.md").write_text(fixture_notice, encoding="utf-8")

        rel1 = work / "release-a"
        rel2 = work / "release-b"
        run([fixture / "scripts/package-release.sh", "--out", rel1], cwd=work, expect=0)
        run([fixture / "scripts/package-release.sh", "--out", rel2], cwd=work, expect=0)
        arch = os.uname().machine
        tar_name = f"bloodytabs-{versions['app']}-linux-{arch}.tar.gz"
        expected_names = sorted(["SHA256SUMS", tar_name, chromium_zip, gecko_zip])
        assert sorted(p.name for p in rel1.iterdir()) == expected_names
        for name in expected_names:
            assert (rel1 / name).read_bytes() == (rel2 / name).read_bytes(), f"non-deterministic artifact: {name}"

        checksum_lines = (rel1 / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
        assert len(checksum_lines) == 3
        for line in checksum_lines:
            digest, name = line.split("  ", 1)
            assert digest == sha256(rel1 / name), line

        bundle_root = f"bloodytabs-{versions['app']}-linux-{arch}"
        with tarfile.open(rel1 / tar_name, "r:gz") as archive:
            members = archive.getmembers()
            names = [m.name for m in members]
            assert names[0] == bundle_root
            for member in members:
                assert not member.name.startswith("/")
                assert ".." not in Path(member.name).parts
                assert member.mtime == 0
                assert member.uid == 0 and member.gid == 0
                assert member.uname == "" and member.gname == ""
                assert "bugs.md" not in member.name
                assert ".gitattributes" not in member.name
                assert "DEEPSEEK_UI_REDESIGN.md" not in member.name
                assert "/examples/" not in member.name
                assert ".git/" not in member.name
                assert "/tests/" not in member.name
                assert "__pycache__" not in member.name
                assert not member.name.endswith(".pyc")
            notice_members = [
                name for name in names
                if name == f"{bundle_root}/THIRD_PARTY_NOTICES.md"
                or name.endswith("/THIRD_PARTY_NOTICES.md")
            ]
            assert notice_members == [f"{bundle_root}/THIRD_PARTY_NOTICES.md"], notice_members
            for retired_doc in ("ROADMAP.md", "BUGS.md", "ROADMAP_RECONCILIATION.md"):
                assert not any(name.endswith("/" + retired_doc) for name in names), retired_doc
            for required in (
                f"{bundle_root}/bloodytabs",
                f"{bundle_root}/bloodytabs-host",
                f"{bundle_root}/LICENSE",
                f"{bundle_root}/THIRD_PARTY_NOTICES.md",
                f"{bundle_root}/README.md",
                f"{bundle_root}/branding/wordmark.svg",
                f"{bundle_root}/install.sh",
                f"{bundle_root}/CHANGELOG.md",
                f"{bundle_root}/SECURITY.md",
                f"{bundle_root}/docs/TROUBLESHOOTING.md",
                f"{bundle_root}/docs/PERFORMANCE.md",
                f"{bundle_root}/adapters/chromium/manifest.json",
                f"{bundle_root}/adapters/firefox/manifest.json",
                f"{bundle_root}/scripts/install-chromium-host.sh",
                f"{bundle_root}/scripts/lib/host-install-common.sh",
                f"{bundle_root}/extensions/{chromium_zip}",
                f"{bundle_root}/extensions/{gecko_zip}",
            ):
                assert required in names, f"missing from release tar: {required}"
            archive.extractall(work / "extracted")
        extracted_bundle = work / "extracted" / bundle_root
        assert (extracted_bundle / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8") == fixture_notice
        assert os.access(extracted_bundle / "scripts/install-chromium-host.sh", os.X_OK)
        assert os.access(extracted_bundle / "install.sh", os.X_OK)
        run([extracted_bundle / "install.sh", "--help"], expect=0)
        run([extracted_bundle / "scripts/install-chromium-host.sh", "--help"], expect=0)
        extracted_prefix = work / "extracted-prefix"
        run([extracted_bundle / "install.sh", "--all", "--prefix", extracted_prefix], cwd=work, expect=0)
        for browser in ("chromium", "firefox"):
            installed = extracted_prefix / ".local/share/bloodytabs/adapters" / browser
            for filename in icons.values():
                assert (installed / filename).read_bytes() == (REPO / "adapters" / browser / filename).read_bytes()
        persistent_manifest = extracted_prefix / ".config/chromium/NativeMessagingHosts/com.bloodytabs.host.json"
        assert read_text_json(persistent_manifest)["path"] == str((extracted_prefix / ".local/bin/bloodytabs-host").resolve())
        assert (extracted_prefix / ".local/bin/bloodytabs").is_file()
        persistent_env = clean_env(extracted_prefix)
        persistent_env["XDG_CONFIG_HOME"] = str(extracted_prefix / ".config")
        persistent_cli = extracted_prefix / ".local/bin/bloodytabs-install"
        shutil.rmtree(extracted_bundle)
        run([persistent_cli, "--all", "--check"], env=persistent_env, cwd=work, expect=0)
        # A later extracted version can upgrade the persistent install, after
        # which check and uninstall still work when that extraction is deleted.
        extracted_bundle2 = work / "extracted-again" / bundle_root
        extracted_bundle2.parent.mkdir(parents=True)
        with tarfile.open(rel1 / tar_name, "r:gz") as archive:
            archive.extractall(extracted_bundle2.parent)
        # Pre-branding receipts lack icons. Preserve files the user added.
        data = extracted_prefix / ".local/share/bloodytabs"
        receipt = data / "installed.sha256"
        receipt.write_text("".join(line for line in receipt.read_text().splitlines(True) if "/icon-" not in line))
        for icon in data.glob("adapters/*/icon-*.png"):
            icon.unlink()
        collision = data / "adapters/chromium/icon-16.png"
        collision.write_bytes(b"user file")
        upgrade = [extracted_bundle2 / "install.sh", "--all", "--prefix", extracted_prefix]
        assert run(upgrade, cwd=work, expect=None).returncode != 0
        assert collision.read_bytes() == b"user file"
        collision.unlink()
        run(upgrade, cwd=work, expect=0)
        assert collision.read_bytes() == (REPO / "adapters/chromium/icon-16.png").read_bytes()
        shutil.rmtree(extracted_bundle2)
        run([persistent_cli, "--all", "--check"], env=persistent_env, cwd=work, expect=0)
        run([persistent_cli, "--all", "--uninstall"], env=persistent_env, cwd=work, expect=0)
        assert not (extracted_prefix / ".local/bin/bloodytabs").exists()
        assert not (extracted_prefix / ".local/bin/bloodytabs-host").exists()
        assert not (extracted_prefix / ".local/bin/bloodytabs-install").exists()


def iter_local_links(text):
    for match in re.finditer(r"!?\[[^\]]*\]\(([^)]+)\)", text):
        target = match.group(1).strip().split("#", 1)[0]
        if not target or target.startswith(("http://", "https://", "mailto:")):
            continue
        yield target


def test_docs(versions):
    markdown_files = [
        REPO / "README.md",
        REPO / "CONTRIBUTING.md",
        REPO / "CHANGELOG.md",
        REPO / "SECURITY.md",
        *sorted((REPO / "docs").glob("*.md")),
    ]
    for path in markdown_files:
        text = path.read_text(encoding="utf-8")
        for target in iter_local_links(text):
            if not ((REPO / target).exists() or (path.parent / target).exists()):
                fail(f"broken local Markdown link in {path}: {target}")

    versioning = (REPO / "docs/VERSIONING.md").read_text(encoding="utf-8")
    security = (REPO / "SECURITY.md").read_text(encoding="utf-8")
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    for value in (
        versions["app"],
        versions["chromium"],
        versions["gecko"],
        versions["toolchain"],
    ):
        assert value in versioning, f"version {value} missing from docs/VERSIONING.md"
    assert f"Chromium extension:** `{versions['chromium']}`" in versioning
    assert f"Firefox/Zen adapter:** `{versions['gecko']}`" in versioning
    assert versions["chromium"] in security
    assert versions["gecko"] in security
    assert "extension 0.4.1" not in security
    assert "Planned in Milestone 13" not in readme
    assert "docs/TROUBLESHOOTING.md" in readme


def main():
    versions = test_shell_and_metadata()
    test_release_tags(versions["app"])
    test_release_workflow()
    test_installers()
    test_bootstrap()
    test_packaging(versions)
    test_docs(versions)
    print(
        "release tooling smoke test: ok "
        f"(app {versions['app']}, Chromium {versions['chromium']}, "
        f"Firefox/Zen {versions['gecko']}, protocol {versions['protocol']}, "
        f"Blood {versions['toolchain']})"
    )


if __name__ == "__main__":
    main()
