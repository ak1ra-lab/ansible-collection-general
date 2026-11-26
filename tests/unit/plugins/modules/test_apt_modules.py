# Copyright: (c) 2026, ak1ra <ak1ra.komj@gmail.com>
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)

"""Unit tests for the APT configuration and keyring modules."""

from __future__ import annotations

import base64
import shutil
from pathlib import Path
from typing import Any, NoReturn

import pytest
from ansible_collections.ak1ra_lab.general.plugins.module_utils import apt
from ansible_collections.ak1ra_lab.general.plugins.modules import (
    apt_conf,
    apt_keyring,
    apt_preference,
    apt_unattended_upgrades,
)


class _ExitJson(Exception):
    def __init__(self, kwargs: dict[str, Any]) -> None:
        super().__init__(str(kwargs))
        self.kwargs = kwargs


class _FailJson(Exception):
    def __init__(self, msg: str, kwargs: dict[str, Any]) -> None:
        super().__init__(msg)
        self.msg = msg
        self.kwargs = kwargs


class _StubAnsibleModule:
    def __init__(
        self,
        tmp_path: Path,
        params: dict[str, Any],
        *,
        check_mode: bool = False,
    ) -> None:
        self.tmpdir = str(tmp_path)
        self.params = params
        self.check_mode = check_mode

    def exit_json(self, **kwargs: Any) -> NoReturn:
        raise _ExitJson(kwargs)

    def fail_json(self, msg: str, **kwargs: Any) -> NoReturn:
        raise _FailJson(msg, kwargs)

    def get_bin_path(self, arg: str, required: bool = False) -> str:
        return f"/usr/bin/{arg}"

    def run_command(self, args: list[str]) -> tuple[int, str, str]:
        return 0, "", ""

    def load_file_common_arguments(self, params: dict[str, Any]) -> dict[str, Any]:
        return dict(params)

    def set_directory_attributes_if_different(self, file_args: dict[str, Any], changed: bool) -> bool:
        return changed

    def set_fs_attributes_if_different(self, file_args: dict[str, Any], changed: bool) -> bool:
        return changed

    def atomic_move(self, src: str, dest: str) -> None:
        shutil.move(src, dest)


def _patch_module(
    monkeypatch: pytest.MonkeyPatch,
    target_module: Any,
    tmp_path: Path,
    params: dict[str, Any],
    *,
    check_mode: bool = False,
) -> None:
    def _factory(**_kwargs: Any) -> _StubAnsibleModule:
        return _StubAnsibleModule(tmp_path, params, check_mode=check_mode)

    monkeypatch.setattr(target_module, "AnsibleModule", _factory)


def _keyring_params(dest: Path, **overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "dest": str(dest),
        "state": "present",
        "url": "",
        "content": "",
        "content_base64": "",
        "deb": "",
        "member": "",
        "checksum": "",
        "force": False,
        "mode": "0644",
        "owner": "root",
        "group": "root",
        "validate_certs": True,
        "timeout": 30,
    }
    base.update(overrides)
    return base


def test_apt_keyring_inline_content_updates_existing_file(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    dest = tmp_path / "vendor.asc"
    dest.write_text("-----BEGIN PGP PUBLIC KEY BLOCK-----\nold\n", encoding="utf-8")
    new_key = "-----BEGIN PGP PUBLIC KEY BLOCK-----\nnew\n"

    _patch_module(monkeypatch, apt_keyring, tmp_path, _keyring_params(dest, content=new_key, force=False))
    with pytest.raises(_ExitJson) as exc:
        apt_keyring.main()

    assert exc.value.kwargs["changed"] is True
    assert exc.value.kwargs["format"] == "armored"
    assert dest.read_text(encoding="utf-8") == new_key

    # Second run with the same inline content is idempotent.
    _patch_module(monkeypatch, apt_keyring, tmp_path, _keyring_params(dest, content=new_key, force=False))
    with pytest.raises(_ExitJson) as exc2:
        apt_keyring.main()
    assert exc2.value.kwargs["changed"] is False


def test_apt_keyring_inline_base64_updates_existing_file(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    dest = tmp_path / "vendor.gpg"
    dest.write_bytes(b"\x99old")
    new_bytes = b"\x99new"
    encoded = base64.b64encode(new_bytes).decode("ascii")

    _patch_module(monkeypatch, apt_keyring, tmp_path, _keyring_params(dest, content_base64=encoded))
    with pytest.raises(_ExitJson) as exc:
        apt_keyring.main()

    assert exc.value.kwargs["changed"] is True
    assert exc.value.kwargs["format"] == "binary"
    assert dest.read_bytes() == new_bytes


def test_apt_keyring_url_checksum_match_skips_download_even_when_force_true(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    dest = tmp_path / "vendor.asc"
    key_bytes = b"-----BEGIN PGP PUBLIC KEY BLOCK-----\nstable\n"
    dest.write_bytes(key_bytes)
    checksum = f"sha256:{apt.data_checksum(key_bytes)}"

    def _fail_if_called(*_args: Any, **_kwargs: Any) -> NoReturn:
        raise AssertionError("download_bytes should not be called when checksum matches")

    monkeypatch.setattr(apt_keyring, "download_bytes", _fail_if_called)
    _patch_module(
        monkeypatch,
        apt_keyring,
        tmp_path,
        _keyring_params(dest, url="https://example.invalid/key.asc", checksum=checksum, force=True),
    )
    with pytest.raises(_ExitJson) as exc:
        apt_keyring.main()
    assert exc.value.kwargs["changed"] is False


def test_apt_keyring_invalid_checksum_rejected_even_when_dest_exists(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    dest = tmp_path / "vendor.asc"
    dest.write_bytes(b"existing")
    _patch_module(
        monkeypatch,
        apt_keyring,
        tmp_path,
        _keyring_params(
            dest,
            deb="https://example.invalid/pkg.deb",
            member="usr/share/keyrings/vendor.gpg",
            checksum="sha256:not-hex",
        ),
    )
    with pytest.raises(_FailJson, match="invalid checksum"):
        apt_keyring.main()


def test_apt_unattended_upgrades_fails_cleanly_on_invalid_mail(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    target = tmp_path / "90unattended-upgrades-test"
    params: dict[str, Any] = {
        "name": None,
        "path": str(target),
        "state": "present",
        "origins_patterns": [],
        "package_blacklist": [],
        "package_whitelist": [],
        "package_whitelist_strict": None,
        "automatic_reboot": None,
        "automatic_reboot_with_users": None,
        "automatic_reboot_time": "",
        "mail": 'ops"bad@example.invalid',
        "mail_report": None,
        "remove_unused_dependencies": None,
        "remove_new_unused_dependencies": None,
        "remove_unused_kernel_packages": None,
        "minimal_steps": None,
        "install_on_shutdown": None,
        "auto_fix_interrupted_dpkg": None,
        "syslog_enable": None,
        "verbose": None,
        "periodic": {},
        "validate": False,
        "mode": "0644",
        "owner": "root",
        "group": "root",
    }
    _patch_module(monkeypatch, apt_unattended_upgrades, tmp_path, params)
    with pytest.raises(_FailJson, match="double quote"):
        apt_unattended_upgrades.main()


def test_apt_conf_and_preference_present_and_absent(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    conf_path = tmp_path / "90test-conf"
    conf_params = {
        "name": None,
        "path": str(conf_path),
        "state": "present",
        "options": {"Acquire::ForceIPv4": True},
        "validate": False,
        "mode": "0644",
        "owner": "root",
        "group": "root",
    }
    _patch_module(monkeypatch, apt_conf, tmp_path, conf_params)
    with pytest.raises(_ExitJson) as exc:
        apt_conf.main()
    assert exc.value.kwargs["changed"] is True
    assert 'Acquire::ForceIPv4 "true";\n' in conf_path.read_text(encoding="utf-8")

    pref_path = tmp_path / "90test-pref"
    pref_params = {
        "name": None,
        "path": str(pref_path),
        "state": "present",
        "entries": [{"packages": "*", "pin": {"release": "trixie-backports"}, "priority": 100}],
        "mode": "0644",
        "owner": "root",
        "group": "root",
    }
    _patch_module(monkeypatch, apt_preference, tmp_path, pref_params)
    with pytest.raises(_ExitJson) as exc2:
        apt_preference.main()
    assert exc2.value.kwargs["changed"] is True
    assert "Pin: release trixie-backports\n" in pref_path.read_text(encoding="utf-8")
