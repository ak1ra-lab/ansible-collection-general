# Copyright: (c) 2026, ak1ra <ak1ra.komj@gmail.com>
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import annotations

DOCUMENTATION = r"""
---
module: cpu_info
short_description: Collect CPU capability facts for the managed host
description:
  - Gathers CPU flags and standardized microarchitecture levels from the
    managed host and exposes them as facts under C(cpu).
  - On Linux the facts are parsed from C(/proc/cpuinfo). On other platforms,
    RV(cpu.architecture) is still reported; RV(cpu.vendor), RV(cpu.model),
    RV(cpu.logical_cpus), RV(cpu.flags), and the microarchitecture fields are
    empty or zero.
  - The C(flags) value is the intersection across all logical CPUs, so it is
    safe to treat as the capability set of the whole machine.
options: {}
notes:
  - Facts from third-party collections cannot be gathered by
    M(ansible.builtin.setup); run this module explicitly and either register
    its return value or read C(ansible_facts['cpu']) afterwards.
  - The microarchitecture levels currently cover the x86-64 psABI levels
    C(x86-64-v1) through C(x86-64-v4). The return shape is architecture
    agnostic, so other architectures can add their own level tables later.
author:
  - ak1ra (@ak1ra-lab)
"""

EXAMPLES = r"""
- name: Collect CPU capability facts
  ak1ra_lab.general.cpu_info:
  register: cpu_facts

- name: Show the detected microarchitecture level
  ansible.builtin.debug:
    var: cpu_facts.cpu.microarch_level

- name: Feed the detected level into github_releases_info asset selection
  ak1ra_lab.general.github_releases_info:
    repo: example/tool
    asset_microarch: "{{ ansible_facts['cpu']['microarch_level'] }}"
"""

RETURN = r"""
ansible_facts:
  description: Facts to add to C(ansible_facts).
  returned: always
  type: dict
  contains:
    cpu:
      description: CPU capability facts (same structure as RV(cpu)).
      returned: always
      type: dict
cpu:
  description: CPU capability facts. Also exposed as C(ansible_facts['cpu']).
  returned: always
  type: dict
  contains:
    architecture:
      description: Machine architecture as reported by C(platform.machine).
      returned: always
      type: str
      sample: x86_64
    vendor:
      description: CPU vendor identifier. Empty on non-x86 hosts.
      returned: always
      type: str
      sample: AuthenticAMD
    model:
      description: CPU model name. Empty on hosts that do not report one.
      returned: always
      type: str
      sample: AMD Ryzen 9 5900X 12-Core Processor
    logical_cpus:
      description: Number of logical CPU entries found.
      returned: always
      type: int
      sample: 24
    flags:
      description:
        - Raw CPU capability flags (intersected across logical CPUs). Empty on
          platforms without a parseable source.
      returned: always
      type: list
      elements: str
      sample: [avx2, fma, sse4_2]
    microarch_levels:
      description:
        - Mapping of standardized microarchitecture levels to whether the CPU
          supports them. Empty on architectures without a level table.
      returned: always
      type: dict
      sample:
        x86-64-v1: true
        x86-64-v2: true
        x86-64-v3: true
        x86-64-v4: false
    microarch_level:
      description:
        - Highest supported microarchitecture level, for example
          C(x86-64-v3). Empty when no level table applies.
      returned: always
      type: str
"""

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.ak1ra_lab.general.plugins.module_utils.cpu import (
    collect_cpu_facts,
)


def main() -> None:
    module = AnsibleModule(argument_spec={}, supports_check_mode=True)
    cpu = collect_cpu_facts()
    module.exit_json(changed=False, ansible_facts={"cpu": cpu}, cpu=cpu)


if __name__ == "__main__":
    main()
