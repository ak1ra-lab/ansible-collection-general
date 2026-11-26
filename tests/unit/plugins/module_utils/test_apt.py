# Copyright: (c) 2026, ak1ra <ak1ra.komj@gmail.com>
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)

"""Unit tests for the APT configuration helpers."""

from __future__ import annotations

import base64
import os
import shutil
from pathlib import Path
from typing import Any, NoReturn

import pytest
from ansible_collections.ak1ra_lab.general.plugins.module_utils import apt


class _ModuleFailed(Exception):
    def __init__(self, msg: str, **kwargs: Any) -> None:
        super().__init__(msg)
        self.msg = msg
        self.kwargs = kwargs


class _FakeModule:
    def __init__(
        self,
        tmp_path: Path,
        *,
        params: dict[str, Any] | None = None,
        check_mode: bool = False,
        run_command_fn: Any = None,
    ) -> None:
        self.tmpdir = str(tmp_path)
        self.params = params or {}
        self.check_mode = check_mode
        self._run_command_fn = run_command_fn

    def fail_json(self, msg: str, **kwargs: Any) -> NoReturn:
        raise _ModuleFailed(msg, **kwargs)

    def get_bin_path(self, arg: str, required: bool = False) -> str:
        return f"/usr/bin/{arg}"

    def run_command(self, args: list[str]) -> tuple[int, str, str]:
        if self._run_command_fn is not None:
            return self._run_command_fn(args)
        return 0, "", ""

    def load_file_common_arguments(self, params: dict[str, Any]) -> dict[str, Any]:
        return dict(params)

    def set_directory_attributes_if_different(self, file_args: dict[str, Any], changed: bool) -> bool:
        return changed

    def set_fs_attributes_if_different(self, file_args: dict[str, Any], changed: bool) -> bool:
        return changed

    def atomic_move(self, src: str, dest: str) -> None:
        shutil.move(src, dest)


def test_validate_filename_accepts_debian_style_names() -> None:
    apt.validate_filename("90tailscale", extension=".pref")
    apt.validate_filename("90tailscale.pref", extension=".pref")
    apt.validate_filename("90unattended-upgrades-tailscale", extension=".conf")
    apt.validate_filename("90unattended-upgrades-tailscale.conf", extension=".conf")


@pytest.mark.parametrize("name", ["", ".", "..", "foo/bar", "foo bar", "foo.pref.bak"])
def test_validate_filename_rejects_invalid_names(name: str) -> None:
    with pytest.raises(ValueError):
        apt.validate_filename(name, extension=".pref")


def test_validate_filename_rejects_wrong_extension() -> None:
    with pytest.raises(ValueError, match="no extension or end with '.pref'"):
        apt.validate_filename("90tailscale.conf", extension=".pref")


def test_parse_checksum_with_algorithm_and_bare_digest() -> None:
    assert apt.parse_checksum("sha256:" + "a" * 64) == ("sha256", "a" * 64)
    assert apt.parse_checksum("b" * 64) == ("sha256", "b" * 64)
    assert apt.parse_checksum("") == ("", "")


def test_parse_checksum_rejects_invalid_values() -> None:
    with pytest.raises(ValueError):
        apt.parse_checksum("sha256:not-hex")
    with pytest.raises(ValueError):
        apt.parse_checksum("sha256:" + "a" * 32)
    with pytest.raises(ValueError, match="unsupported checksum algorithm"):
        apt.parse_checksum("shake_128:00")
    assert apt.parse_checksum(" sha256 : " + "A" * 64) == ("sha256", "a" * 64)


def test_normalize_preference_release_mapping_uses_short_fields() -> None:
    assert (
        apt.normalize_preference_release({"origin": "Docker", "suite": "trixie", "component": "stable"})
        == "o=Docker,a=trixie,c=stable"
    )


def test_normalize_preference_release_raw_string_is_normalized() -> None:
    assert apt.normalize_preference_release("origin=Docker, archive=trixie") == ("o=Docker,a=trixie")
    assert apt.normalize_preference_release("trixie-backports") == "trixie-backports"


def test_normalize_preference_release_rejects_site_and_duplicates() -> None:
    with pytest.raises(ValueError, match="pin.site"):
        apt.normalize_preference_release({"site": "example.invalid"})
    with pytest.raises(ValueError, match="more than once"):
        apt.normalize_preference_release({"archive": "stable", "a": "stable"})
    with pytest.raises(ValueError, match="newline"):
        apt.normalize_preference_release("origin=Debian\nPin-Priority: 1000")
    with pytest.raises(ValueError, match="newline"):
        apt.normalize_preference_release("trixie\nPin-Priority: 1000")


def test_normalize_pin_site_and_version_and_explanation() -> None:
    assert apt.normalize_pin_site("") == ""
    assert apt.normalize_pin_site("packages.example.invalid") == "packages.example.invalid"
    with pytest.raises(ValueError, match="whitespace"):
        apt.normalize_pin_site("bad host")
    with pytest.raises(ValueError, match="double quote"):
        apt.normalize_pin_site('bad"host')

    assert apt.normalize_pin_version("1.2.*") == "1.2.*"
    with pytest.raises(ValueError, match="empty"):
        apt.normalize_pin_version("")
    with pytest.raises(ValueError, match="whitespace"):
        apt.normalize_pin_version("1.2 3")

    assert apt.format_explanation(["Line 1", "Line 2"]) == ["Explanation: Line 1", "Explanation: Line 2"]


def test_render_preference_entries() -> None:
    rendered = apt.render_preference_entries(
        [
            {
                "packages": ["linux-*", "initramfs-tools"],
                "pin": {"release": {"codename": "trixie-backports"}},
                "priority": 500,
                "explanation": "Backports are opt-in",
            },
            {
                "packages": "*",
                "pin": {"site": "pkgs.tailscale.com"},
                "priority": 900,
            },
        ]
    )

    assert rendered == (
        "Explanation: Backports are opt-in\n"
        "Package: linux-* initramfs-tools\n"
        "Pin: release n=trixie-backports\n"
        "Pin-Priority: 500\n"
        "\n"
        "Package: *\n"
        "Pin: origin pkgs.tailscale.com\n"
        "Pin-Priority: 900\n"
    )


def test_render_preference_entries_rejects_zero_priority() -> None:
    with pytest.raises(ValueError, match="must not be 0"):
        apt.render_preference_entries([{"packages": "*", "pin": {"release": "stable"}, "priority": 0}])


def test_normalize_origins_pattern_full_names() -> None:
    assert (
        apt.normalize_origins_pattern({"o": "Docker", "suite": "trixie", "component": "stable"})
        == "origin=Docker,archive=trixie,component=stable"
    )
    assert (
        apt.normalize_origins_pattern("origin=Debian,codename=${distro_codename},label=Debian")
        == "origin=Debian,codename=${distro_codename},label=Debian"
    )


def test_normalize_origins_pattern_allows_escaped_comma() -> None:
    assert apt.normalize_origins_pattern({"label": r"Debian\,Archive"}) == (r"label=Debian\,Archive")


def test_normalize_origins_pattern_rejects_unknown_fields_and_duplicates() -> None:
    with pytest.raises(ValueError, match="unknown origins pattern field"):
        apt.normalize_origins_pattern({"version": "13"})
    with pytest.raises(ValueError, match="more than once"):
        apt.normalize_origins_pattern({"archive": "stable", "a": "stable"})


def test_format_apt_conf_value_and_periodic_value() -> None:
    assert apt.format_apt_conf_value(True, "automatic_reboot") == "true"
    assert apt.format_apt_conf_value(False, "automatic_reboot") == "false"
    assert apt.format_apt_conf_value(2, "count") == "2"
    assert apt.format_periodic_value(True, "periodic") == "1"
    assert apt.format_periodic_value(7, "periodic") == "7"
    assert apt.format_periodic_value("7", "periodic") == "7"
    with pytest.raises(ValueError):
        apt.format_periodic_value("daily", "periodic")


def test_render_apt_conf_option_accepts_generic_names() -> None:
    assert apt.render_apt_conf_option("Acquire::ForceIPv4", True) == 'Acquire::ForceIPv4 "true";'


def test_render_apt_conf_options_scalars_and_lists() -> None:
    rendered = apt.render_apt_conf_options(
        {
            "Acquire::http::Proxy": "http://proxy.example:3128",
            "Acquire::ForceIPv4": True,
            "Unattended-Upgrade::Origins-Pattern": [
                "origin=Debian,codename=trixie",
                "origin=Debian,codename=trixie-security",
            ],
        },
        header="Managed by test",
    )

    assert rendered.startswith("// Managed by test\n\n")
    assert 'Acquire::http::Proxy "http://proxy.example:3128";' in rendered
    assert 'Acquire::ForceIPv4 "true";' in rendered
    assert 'Unattended-Upgrade::Origins-Pattern:: "origin=Debian,codename=trixie";' in rendered
    assert 'Unattended-Upgrade::Origins-Pattern:: "origin=Debian,codename=trixie-security";' in rendered


def test_render_apt_conf_options_rejects_empty_input() -> None:
    with pytest.raises(ValueError, match="at least one APT configuration option"):
        apt.render_apt_conf_options({})
    with pytest.raises(ValueError, match="at least one APT configuration option"):
        apt.render_apt_conf_options({"Acquire::http::Proxy": []})


def test_render_apt_conf_options_rejects_invalid_names_and_values() -> None:
    with pytest.raises(ValueError, match="invalid APT configuration option name"):
        apt.render_apt_conf_options({"Bad Name": "value"})
    with pytest.raises(ValueError):
        apt.render_apt_conf_options({"Acquire::http::Proxy": None})


def test_data_checksum_and_armored_detection() -> None:
    assert apt.data_checksum(b"abc") == ("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
    assert apt.is_armored_key(b"-----BEGIN PGP PUBLIC KEY BLOCK-----\n")
    assert not apt.is_armored_key(b"\x99\x02\x0d\x04")


def test_decode_keyring_content() -> None:
    assert apt.decode_keyring_content(content="hello") == b"hello"
    encoded = base64.b64encode(b"\x99\x02\x0d\x04").decode("ascii")
    assert apt.decode_keyring_content(content_base64=f" {encoded}\n") == b"\x99\x02\x0d\x04"

    with pytest.raises(ValueError, match="mutually exclusive"):
        apt.decode_keyring_content(content="a", content_base64=encoded)
    with pytest.raises(ValueError, match="not valid base64"):
        apt.decode_keyring_content(content_base64="%%%")
    with pytest.raises(ValueError, match="empty"):
        apt.decode_keyring_content(content="")


def test_render_unattended_upgrades_full_and_validation() -> None:
    rendered = apt.render_unattended_upgrades(
        {
            "origins_patterns": [{"o": "Debian", "codename": "trixie"}],
            "package_blacklist": ["^linux-image-.*"],
            "package_whitelist": ["^curl$"],
            "package_whitelist_strict": True,
            "automatic_reboot": True,
            "automatic_reboot_time": "02:30",
            "mail": "ops@example.invalid",
            "periodic": {"update_package_lists": 1, "unattended_upgrade": True},
        }
    )
    assert rendered == (
        "// Managed by Ansible (ak1ra_lab.general.apt_unattended_upgrades).\n"
        "\n"
        'Unattended-Upgrade::Origins-Pattern:: "origin=Debian,codename=trixie";\n'
        'Unattended-Upgrade::Package-Blacklist:: "^linux-image-.*";\n'
        'Unattended-Upgrade::Package-Whitelist:: "^curl$";\n'
        'Unattended-Upgrade::Automatic-Reboot "true";\n'
        'Unattended-Upgrade::Package-Whitelist-Strict "true";\n'
        'Unattended-Upgrade::Automatic-Reboot-Time "02:30";\n'
        'Unattended-Upgrade::Mail "ops@example.invalid";\n'
        'APT::Periodic::Update-Package-Lists "1";\n'
        'APT::Periodic::Unattended-Upgrade "1";\n'
    )

    with pytest.raises(ValueError, match="must not be empty"):
        apt.render_unattended_upgrades({"package_blacklist": [""]})
    with pytest.raises(ValueError, match="double quote"):
        apt.render_unattended_upgrades({"mail": 'bad"addr@example.invalid'})
    with pytest.raises(ValueError, match="24-hour HH:MM"):
        apt.render_unattended_upgrades({"automatic_reboot_time": "25:00"})
    with pytest.raises(ValueError, match="unknown periodic key"):
        apt.render_unattended_upgrades({"periodic": {"bogus": 1}})
    with pytest.raises(ValueError, match="at least one"):
        apt.render_unattended_upgrades({})


def test_write_and_remove_file_and_broken_symlink(tmp_path: Path) -> None:
    target = tmp_path / "sub" / "90test"
    check_mod: Any = _FakeModule(tmp_path, check_mode=True)
    assert apt.write_file(check_mod, str(target), b"abc\n") is True
    assert not target.exists()

    mod: Any = _FakeModule(tmp_path)
    assert apt.write_file(mod, str(target), b"abc\n") is True
    assert target.read_bytes() == b"abc\n"
    assert apt.write_file(mod, str(target), b"abc\n") is False

    assert apt.remove_file(mod, str(target)) is True
    assert not target.exists()
    assert apt.remove_file(mod, str(target)) is False

    broken = tmp_path / "dangling"
    os.symlink(str(tmp_path / "nonexistent"), broken)
    assert os.path.lexists(broken)
    assert apt.remove_file(mod, str(broken)) is True
    assert not os.path.lexists(broken)


def test_extract_deb_member_valid_and_security_guards(tmp_path: Path) -> None:
    def fake_extract(args: list[str]) -> tuple[int, str, str]:
        extract_dir = Path(args[3])
        keyring = extract_dir / "usr" / "share" / "keyrings" / "vendor.gpg"
        keyring.parent.mkdir(parents=True)
        keyring.write_bytes(b"KEYBYTES")
        os.symlink("/etc/passwd", extract_dir / "usr" / "share" / "keyrings" / "escape.gpg")
        os.symlink("vendor.gpg", extract_dir / "usr" / "share" / "keyrings" / "link.gpg")
        return 0, "", ""

    mod: Any = _FakeModule(tmp_path, run_command_fn=fake_extract)
    assert apt.extract_deb_member(mod, "/tmp/pkg.deb", "usr/share/keyrings/vendor.gpg") == b"KEYBYTES"

    with pytest.raises(_ModuleFailed, match="invalid .deb member path"):
        apt.extract_deb_member(mod, "/tmp/pkg.deb", "../etc/passwd")
    with pytest.raises(_ModuleFailed, match="escapes the package root"):
        apt.extract_deb_member(mod, "/tmp/pkg.deb", "usr/share/keyrings/escape.gpg")
    with pytest.raises(_ModuleFailed, match="not a regular file"):
        apt.extract_deb_member(mod, "/tmp/pkg.deb", "usr/share/keyrings/link.gpg")
