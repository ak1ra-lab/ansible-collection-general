# Copyright: (c) 2026, ak1ra <ak1ra.komj@gmail.com>
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)

import json
from pathlib import Path
from typing import Any

import pytest
from ansible_collections.ak1ra_lab.general.plugins.modules import pyproject_install_cli_links


class ModuleResult(Exception):
    def __init__(self, result: dict[str, Any]):
        self.result = result


@pytest.fixture
def run_module(tmp_path, monkeypatch):
    def run(*, executables=None, state="present", check_mode=False, venv_dir=None):
        class FakeModule:
            def __init__(self, **kwargs):
                self.params = {
                    "venv_dir": str(venv_dir or tmp_path / "app" / "venv"),
                    "bin_dir": str(tmp_path / "local" / "bin"),
                    "executables": executables or [],
                    "state": state,
                }
                self.check_mode = check_mode

            def exit_json(self, **kwargs):
                raise ModuleResult(kwargs)

            def fail_json(self, **kwargs):
                raise ModuleResult({"failed": True, **kwargs})

        monkeypatch.setattr(pyproject_install_cli_links, "AnsibleModule", FakeModule)
        with pytest.raises(ModuleResult) as result:
            pyproject_install_cli_links.main()
        return result.value.result

    return run


def create_executable(venv: Path, name: str) -> Path:
    executable = venv / "bin" / name
    executable.parent.mkdir(parents=True, exist_ok=True)
    executable.touch()
    executable.chmod(0o755)
    return executable


def test_fresh_check_mode_does_not_create_directories(tmp_path, run_module):
    assert run_module(executables=["demo"], check_mode=True)["changed"]
    assert list(tmp_path.iterdir()) == []


def test_sync_retargets_v1_manifest_links_in_check_mode_and_real_run(tmp_path, run_module):
    app = tmp_path / "app"
    old_venv = app / "old"
    new_venv = app / "venv"
    old_source = create_executable(old_venv, "demo")
    new_source = create_executable(new_venv, "demo")
    dest = tmp_path / "local" / "bin" / "demo"
    dest.parent.mkdir(parents=True)
    dest.symlink_to(old_source)
    manifest = app / ".pyproject_install.json"
    legacy = {
        "version": 1,
        "venv_dir": f"{old_venv}/",
        "links": [{"src": str(old_source), "dest": str(dest)}],
    }
    original = json.dumps(legacy)
    manifest.write_text(original, encoding="utf-8")

    assert run_module(executables=["demo"], check_mode=True)["changed"]
    assert dest.readlink() == old_source
    assert manifest.read_text(encoding="utf-8") == original

    assert run_module(executables=["demo"])["changed"]
    assert dest.readlink() == new_source
    assert json.loads(manifest.read_text(encoding="utf-8")) == {
        "version": 1,
        "venv_dir": str(new_venv),
        "links": [{"src": str(new_source), "dest": str(dest)}],
    }
    assert not run_module(executables=["demo"])["changed"]


@pytest.mark.parametrize("conflict", [False, True], ids=["missing-executable", "occupied-destination"])
def test_failed_sync_preserves_previous_links_and_manifest(tmp_path, run_module, conflict):
    venv = tmp_path / "app" / "venv"
    previous = create_executable(venv, "old")
    assert run_module(executables=["old"])["changed"]
    bin_dir = tmp_path / "local" / "bin"
    manifest = venv.parent / ".pyproject_install.json"
    before = manifest.read_bytes()
    if conflict:
        create_executable(venv, "new")
        (bin_dir / "new").write_text("external", encoding="utf-8")

    result = run_module(executables=["new"])
    assert result["failed"]
    assert not result["changed"]
    expected_failure = "already exists" if conflict else "Expected an executable file"
    assert expected_failure in result["msg"]
    assert (bin_dir / "old").readlink() == previous
    assert manifest.read_bytes() == before


def test_absent_rejects_another_venv_then_removes_owned_broken_link(tmp_path, run_module):
    venv = tmp_path / "app" / "venv"
    source = create_executable(venv, "demo")
    assert run_module(executables=["demo"])["changed"]
    source.unlink()
    manifest = venv.parent / ".pyproject_install.json"
    dest = tmp_path / "local" / "bin" / "demo"

    rejected = run_module(state="absent", venv_dir=venv.parent / "different")
    assert rejected["failed"]
    assert "belongs to" in rejected["msg"]
    assert dest.readlink() == source
    assert manifest.is_file()

    assert run_module(state="absent", check_mode=True)["changed"]
    assert dest.is_symlink()
    assert manifest.is_file()
    assert run_module(state="absent")["changed"]
    assert not dest.is_symlink()
    assert not manifest.exists()
    assert not run_module(state="absent")["changed"]


def test_absent_fallback_preserves_replaced_links(tmp_path, run_module):
    venv = tmp_path / "app" / "venv"
    bin_dir = tmp_path / "local" / "bin"
    bin_dir.mkdir(parents=True)
    (bin_dir / "owned").symlink_to(venv / "bin" / "owned")
    external = tmp_path / "elsewhere"
    (bin_dir / "replaced").symlink_to(external)

    assert run_module(state="absent", executables=["owned", "replaced"])["changed"]
    assert not (bin_dir / "owned").is_symlink()
    assert (bin_dir / "replaced").readlink() == external


def test_sync_shrinks_then_clears_the_manifest(tmp_path, run_module):
    venv = tmp_path / "app" / "venv"
    kept = create_executable(venv, "kept")
    create_executable(venv, "dropped")
    assert run_module(executables=["kept", "dropped"])["changed"]
    bin_dir = tmp_path / "local" / "bin"
    manifest = venv.parent / ".pyproject_install.json"

    assert run_module(executables=["kept"])["changed"]
    assert (bin_dir / "kept").readlink() == kept
    assert not (bin_dir / "dropped").is_symlink()
    assert json.loads(manifest.read_text(encoding="utf-8"))["links"] == [
        {"src": str(kept), "dest": str(bin_dir / "kept")}
    ]

    assert run_module()["changed"]
    assert not manifest.exists()
    assert not (bin_dir / "kept").is_symlink()
    assert kept.exists()
    assert not run_module()["changed"]
