# Copyright: (c) 2026, ak1ra <ak1ra.komj@gmail.com>
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import annotations

DOCUMENTATION = r"""
---
module: apt_unattended_upgrades
short_description: Manage unattended-upgrades policy snippets
version_added: '0.5.0'
description:
  - Render an APT configuration drop-in for unattended-upgrades.
  - The module can add origins patterns, package blacklists and whitelists,
    automatic reboot settings, and the C(APT::Periodic) schedule options.
  - Origins patterns accept both the full names used by unattended-upgrades
    (C(origin), C(archive), C(codename), C(component), C(label), C(site)) and
    the single-letter aliases. Generated files use the full names.
options:
  name:
    description:
      - Basename of the file in C(/etc/apt/apt.conf.d).
      - Mutually exclusive with O(path).
    type: str
  path:
    description:
      - Full path of the configuration file.
      - Mutually exclusive with O(name).
    type: path
  state:
    description:
      - Whether the configuration file should exist.
    type: str
    choices: [present, absent]
    default: present
  origins_patterns:
    description:
      - Origins patterns appended to C(Unattended-Upgrade::Origins-Pattern).
      - Each item is either a mapping of pattern fields or a raw
        C(field=value,field=value) string.
      - Supported fields are C(origin)/C(o), C(archive)/C(suite)/C(a),
        C(codename)/C(n), C(component)/C(c), C(label)/C(l), and C(site).
    type: list
    elements: raw
    default: []
  package_blacklist:
    description:
      - Python regular expressions for packages that unattended-upgrades must
        not upgrade.
    type: list
    elements: str
    default: []
  package_whitelist:
    description:
      - Python regular expressions for packages that unattended-upgrades may
        upgrade.
    type: list
    elements: str
    default: []
  package_whitelist_strict:
    description:
      - Whether only whitelisted packages may be upgraded.
    type: bool
  automatic_reboot:
    description:
      - Reboot automatically when C(/var/run/reboot-required) exists after an
        upgrade.
    type: bool
  automatic_reboot_with_users:
    description:
      - Allow automatic reboots while users are logged in.
    type: bool
  automatic_reboot_time:
    description:
      - Reboot time as C(HH:MM) or C(now), used with O(automatic_reboot).
    type: str
    default: ''
  mail:
    description:
      - Mail address for upgrade reports.
    type: str
    default: ''
  mail_report:
    description:
      - When to send the upgrade report.
    type: str
    choices: [always, only-on-error, on-change]
  remove_unused_dependencies:
    description:
      - Run an C(apt-get autoremove)-style cleanup after upgrades.
    type: bool
  remove_new_unused_dependencies:
    description:
      - Remove dependencies that became unused during the upgrade.
    type: bool
  remove_unused_kernel_packages:
    description:
      - Remove unused kernel-related packages.
    type: bool
  minimal_steps:
    description:
      - Install upgrades in small steps so an interrupted run can stop safely.
    type: bool
  install_on_shutdown:
    description:
      - Install pending upgrades during shutdown instead of while running.
    type: bool
  auto_fix_interrupted_dpkg:
    description:
      - Run C(dpkg --force-confold --configure -a) after an unclean dpkg exit.
    type: bool
  syslog_enable:
    description:
      - Enable syslog logging from unattended-upgrades.
    type: bool
  verbose:
    description:
      - Enable verbose unattended-upgrades logging.
    type: bool
  periodic:
    description:
      - C(APT::Periodic) schedule values.
      - Supported keys are C(update_package_lists),
        C(unattended_upgrade), C(download_upgradeable_packages),
        C(autoclean_interval), and C(clean_interval).
    type: dict
    default: {}
  validate:
    description:
      - Validate the generated file with C(apt-config -c FILE dump) before
        writing it.
    type: bool
    default: true
  mode:
    description:
      - File mode of the configuration file.
    type: raw
    default: '0644'
  owner:
    description:
      - Owner of the configuration file.
    type: str
    default: root
  group:
    description:
      - Group of the configuration file.
    type: str
    default: root
notes:
  - APT parses files in C(/etc/apt/apt.conf.d) in alphanumeric order. A later
    scalar option overrides an earlier one; list options are appended with
    C(::) entries.
  - Debian and Ubuntu ship different default policy files, but both accept
    C(Unattended-Upgrade::Origins-Pattern); Ubuntu's legacy
    C(Allowed-Origins) entries remain additive.
author:
  - ak1ra (@ak1ra-lab)
"""

EXAMPLES = r"""
- name: Add a vendor repository to unattended-upgrades
  ak1ra_lab.general.apt_unattended_upgrades:
    name: 90unattended-upgrades-example
    origins_patterns:
      - site: packages.example.invalid

- name: Enable automatic reboots and the daily periodic schedule
  ak1ra_lab.general.apt_unattended_upgrades:
    name: 90unattended-upgrades-debian-base
    origins_patterns:
      - origin: Debian
        codename: trixie
        label: Debian
    automatic_reboot: true
    automatic_reboot_time: "02:00"
    periodic:
      update_package_lists: 1
      unattended_upgrade: 1

- name: Remove the role-owned policy snippet
  ak1ra_lab.general.apt_unattended_upgrades:
    name: 90unattended-upgrades-example
    state: absent
"""

RETURN = r"""
path:
  description: Path of the managed configuration file.
  returned: always
  type: str
  sample: /etc/apt/apt.conf.d/90unattended-upgrades-example
changed:
  description: Whether the configuration file changed.
  returned: always
  type: bool
"""

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.ak1ra_lab.general.plugins.module_utils.apt import (
    APT_CONF_DIR,
    MAIL_REPORT_CHOICES,
    remove_file,
    render_unattended_upgrades,
    resolve_apt_path,
    validate_apt_conf,
    write_file,
)


def main() -> None:
    module = AnsibleModule(
        argument_spec={
            "name": {"type": "str"},
            "path": {"type": "path"},
            "state": {
                "type": "str",
                "choices": ["present", "absent"],
                "default": "present",
            },
            "origins_patterns": {"type": "list", "elements": "raw", "default": []},
            "package_blacklist": {"type": "list", "elements": "str", "default": []},
            "package_whitelist": {"type": "list", "elements": "str", "default": []},
            "package_whitelist_strict": {"type": "bool"},
            "automatic_reboot": {"type": "bool"},
            "automatic_reboot_with_users": {"type": "bool"},
            "automatic_reboot_time": {"type": "str", "default": ""},
            "mail": {"type": "str", "default": ""},
            "mail_report": {"type": "str", "choices": list(MAIL_REPORT_CHOICES)},
            "remove_unused_dependencies": {"type": "bool"},
            "remove_new_unused_dependencies": {"type": "bool"},
            "remove_unused_kernel_packages": {"type": "bool"},
            "minimal_steps": {"type": "bool"},
            "install_on_shutdown": {"type": "bool"},
            "auto_fix_interrupted_dpkg": {"type": "bool"},
            "syslog_enable": {"type": "bool"},
            "verbose": {"type": "bool"},
            "periodic": {"type": "dict", "default": {}},
            "validate": {"type": "bool", "default": True},
            "mode": {"type": "raw", "default": "0644"},
            "owner": {"type": "str", "default": "root"},
            "group": {"type": "str", "default": "root"},
        },
        mutually_exclusive=[("name", "path")],
        required_one_of=[("name", "path")],
        supports_check_mode=True,
    )

    path = resolve_apt_path(module, default_dir=APT_CONF_DIR, extension=".conf")

    if module.params["state"] == "absent":
        changed = remove_file(module, path)
        module.exit_json(changed=changed, path=path)

    try:
        content = render_unattended_upgrades(module.params)
    except ValueError as exc:
        module.fail_json(msg=str(exc))

    if module.params["validate"]:
        validate_apt_conf(module, content)

    changed = write_file(
        module,
        path,
        content.encode("utf-8"),
        mode=module.params["mode"],
        owner=module.params["owner"],
        group=module.params["group"],
    )
    module.exit_json(changed=changed, path=path)


if __name__ == "__main__":
    main()
