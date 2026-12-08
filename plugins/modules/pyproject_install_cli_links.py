# Copyright: (c) 2026, ak1ra <ak1ra.komj@gmail.com>
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import annotations

DOCUMENTATION = r"""
---
module: pyproject_install_cli_links
short_description: Synchronize console-script links for a virtual environment
version_added: '0.6.0'
description:
  - Synchronize selected console-script symlinks and record their targets in a manifest beside the virtual environment.
  - Preserve destinations taken over by another file or symlink.
options:
  venv_dir:
    description:
      - Absolute path to the managed virtual environment.
      - Its parent directory contains the manifest and is dedicated to this installation.
    type: path
    required: true
  bin_dir:
    description: Absolute directory path for the CLI symlinks.
    type: path
    default: /usr/local/bin
  executables:
    description:
      - Console-script basenames in the virtual environment's C(bin) directory.
      - On O(state=present), an empty list clears previously recorded links.
      - On O(state=absent), this list is used only if the manifest is missing.
    type: list
    elements: raw
    default: []
  state:
    description:
      - Whether to synchronize the requested links or remove the recorded links and manifest.
      - O(state=absent) requires a matching virtual environment if a manifest exists.
    type: str
    choices: [present, absent]
    default: present
attributes:
  check_mode:
    description: Predict link and manifest changes without writing to the host.
    support: full
  diff_mode:
    description: Return a diff of the link and manifest changes.
    support: none
author:
  - ak1ra (@ak1ra-lab)
"""

EXAMPLES = r"""
- name: Link virtual environment console scripts
  ak1ra_lab.general.pyproject_install_cli_links:
    venv_dir: /var/lib/docutils/venv
    executables: [rst2html, rst2html5]

- name: Remove the documented virtual environment's CLI links
  ak1ra_lab.general.pyproject_install_cli_links:
    venv_dir: /var/lib/docutils/venv
    state: absent
"""

RETURN = r"""
manifest_path:
  description: Path to the manifest for this virtual environment.
  returned: always
  type: str
  sample: /var/lib/docutils/.pyproject_install.json
"""

import errno
import fcntl
import json
import os
import re
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from ansible.module_utils.basic import AnsibleModule

MANIFEST_FILENAME = ".pyproject_install.json"
MANIFEST_MODE = 0o644
CLI_NAME = re.compile(r"[A-Za-z0-9._-]+")


@dataclass(frozen=True)
class Manifest:
    venv_dir: str
    links: dict[Path, str]


@dataclass(frozen=True)
class LinkChange:
    destination: Path
    before: str | None
    after: str | None


def is_cli_name(name: object) -> bool:
    return isinstance(name, str) and name not in {".", ".."} and CLI_NAME.fullmatch(name) is not None


def validate_directory(value: str, option: str) -> Path:
    path = Path(value)
    if not path.is_absolute() or path == path.parent or {".", ".."}.intersection(value.split("/")):
        raise ValueError(f"{option} must be an absolute path below the filesystem root without dot path components")
    return path


@contextmanager
def lock_state_dir(directory: Path, *, check_mode: bool) -> Iterator[None]:
    """Serialize writes for installations that share a manifest path."""
    if check_mode:
        yield
        return
    try:
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    except FileNotFoundError:
        yield
        return
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def read_manifest(path: Path, bin_dir: Path) -> tuple[Manifest | None, int | None]:
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return None, None
    if not stat.S_ISREG(mode):
        raise ValueError(f"Expected a regular CLI link manifest at {path}")

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise ValueError(f"Invalid CLI link manifest at {path}: {exc}") from exc
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("version"), int)
        or isinstance(data["version"], bool)
        or data["version"] != 1
        or not isinstance(data.get("venv_dir"), str)
        or not Path(data["venv_dir"]).is_absolute()
        or Path(data["venv_dir"]).parent != path.parent
        or not isinstance(data.get("links"), list)
    ):
        raise ValueError(f"Invalid version, virtual environment path, or links in CLI link manifest at {path}")

    venv_dir = data["venv_dir"]
    links: dict[Path, str] = {}
    for entry in data["links"]:
        if not isinstance(entry, dict) or not isinstance(entry.get("dest"), str):
            raise TypeError(f"Invalid CLI link entry in {path}: {entry!r}")
        name = os.path.basename(entry["dest"])
        dest = bin_dir / name
        source = os.path.join(venv_dir, "bin", name)
        if not is_cli_name(name) or entry["dest"] != str(dest) or entry.get("src") != source or dest in links:
            raise ValueError(f"Invalid CLI link entry in {path}: {entry!r}")
        links[dest] = source
    return Manifest(venv_dir, links), stat.S_IMODE(mode)


def read_link(path: Path) -> tuple[bool, str | None]:
    try:
        return True, os.readlink(path)
    except FileNotFoundError:
        return False, None
    except OSError as exc:
        if exc.errno != errno.EINVAL:
            raise
        return True, None


def plan_links(previous: dict[Path, str], desired: dict[Path, str], *, check_mode: bool) -> list[LinkChange]:
    for source in desired.values():
        try:
            executable = stat.S_ISREG(os.stat(source).st_mode) and os.access(source, os.X_OK)
        except FileNotFoundError:
            if check_mode:
                continue
            executable = False
        if not executable:
            raise ValueError(f"Expected an executable file at {source}")

    changes = []
    for dest, source in desired.items():
        exists, current = read_link(dest)
        if current == source:
            continue
        if exists and (current is None or current != previous.get(dest)):
            raise ValueError(f"{dest} already exists. Expected a symlink to {source}")
        changes.append(LinkChange(dest, current, source))
    for dest in sorted(previous.keys() - desired.keys()):
        exists, current = read_link(dest)
        if exists and current == previous[dest]:
            changes.append(LinkChange(dest, current, None))
    return changes


def apply_link(change: LinkChange) -> None:
    dest = change.destination
    if change.before is not None and read_link(dest) != (True, change.before):
        raise ValueError(f"{dest} changed while synchronizing CLI links")
    if change.after is None:
        dest.unlink()
        return
    if change.before is None:
        dest.symlink_to(change.after)
        return

    # Stage the new target beside the destination for an atomic retarget.
    with TemporaryDirectory(dir=dest.parent) as temp_dir:
        staged_link = Path(temp_dir) / dest.name
        staged_link.symlink_to(change.after)
        staged_link.replace(dest)


def write_manifest(path: Path, manifest: Manifest) -> None:
    data = {
        "version": 1,
        "venv_dir": manifest.venv_dir,
        "links": [{"src": source, "dest": str(dest)} for dest, source in manifest.links.items()],
    }
    with TemporaryDirectory(dir=path.parent) as temp_dir:
        staged_manifest = Path(temp_dir) / path.name
        staged_manifest.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        staged_manifest.chmod(MANIFEST_MODE)
        staged_manifest.replace(path)


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            "venv_dir": {"type": "path", "required": True},
            "bin_dir": {"type": "path", "default": "/usr/local/bin"},
            "executables": {"type": "list", "elements": "raw", "default": []},
            "state": {"type": "str", "choices": ["present", "absent"], "default": "present"},
        },
        supports_check_mode=True,
    )

    changed = False
    try:
        venv = validate_directory(module.params["venv_dir"], "venv_dir")
        bin_dir = validate_directory(module.params["bin_dir"], "bin_dir")
        manifest_path = venv.parent / MANIFEST_FILENAME

        names = module.params["executables"]
        for name in names:
            if not is_cli_name(name):
                raise ValueError(f"Invalid executable basename: {name!r}")
        requested = {bin_dir / name: str(venv / "bin" / name) for name in sorted(set(names))}
        installing = module.params["state"] == "present"

        with lock_state_dir(venv.parent, check_mode=module.check_mode):
            previous, mode = read_manifest(manifest_path, bin_dir)
            if not installing and previous is not None and Path(previous.venv_dir) != venv:
                raise ValueError(f"{manifest_path} belongs to {previous.venv_dir}. Expected a manifest for {venv}")
            old_links = previous.links if previous else ({} if installing else requested)
            new_links = requested if installing else {}
            desired = Manifest(str(venv), new_links) if new_links else None
            manifest_changed = previous != desired or (desired is not None and mode != MANIFEST_MODE)
            changes = plan_links(old_links, new_links, check_mode=module.check_mode)

            if module.check_mode:
                changed = bool(changes) or manifest_changed
            else:
                if new_links:
                    bin_dir.mkdir(parents=True, exist_ok=True)
                for change in changes:
                    apply_link(change)
                    changed = True
                if manifest_changed:
                    if desired is None:
                        manifest_path.unlink()
                    else:
                        write_manifest(manifest_path, desired)
                    changed = True
    except (OSError, TypeError, ValueError) as exc:
        module.fail_json(msg=str(exc), changed=changed)
        return

    module.exit_json(changed=changed, manifest_path=str(manifest_path))


if __name__ == "__main__":
    main()
