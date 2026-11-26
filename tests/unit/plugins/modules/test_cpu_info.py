# Copyright: (c) 2026, ak1ra <ak1ra.komj@gmail.com>
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)

"""Unit tests for plugins/modules/cpu_info.py."""

from __future__ import annotations

from typing import Any, NoReturn

import pytest
from ansible_collections.ak1ra_lab.general.plugins.modules import cpu_info


class _ExitJson(Exception):
    def __init__(self, kwargs: dict[str, Any]) -> None:
        super().__init__(str(kwargs))
        self.kwargs = kwargs


class _StubAnsibleModule:
    def exit_json(self, **kwargs: Any) -> NoReturn:
        raise _ExitJson(kwargs)


def test_cpu_info_main_returns_facts_and_cpu(monkeypatch: pytest.MonkeyPatch) -> None:
    sample = {
        "architecture": "x86_64",
        "vendor": "AuthenticAMD",
        "model": "AMD EPYC",
        "logical_cpus": 4,
        "flags": ["avx2"],
        "microarch_levels": {"x86-64-v1": True},
        "microarch_level": "x86-64-v1",
    }
    monkeypatch.setattr(cpu_info, "AnsibleModule", lambda **_kwargs: _StubAnsibleModule())
    monkeypatch.setattr(cpu_info, "collect_cpu_facts", lambda: sample)

    with pytest.raises(_ExitJson) as exc:
        cpu_info.main()

    assert exc.value.kwargs["changed"] is False
    assert exc.value.kwargs["cpu"] == sample
    assert exc.value.kwargs["ansible_facts"] == {"cpu": sample}
