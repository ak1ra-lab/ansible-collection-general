# Copyright: (c) 2026, ak1ra <ak1ra.komj@gmail.com>
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)

"""Unit tests for the cpu_info module_utils."""

from __future__ import annotations

from pathlib import Path

import pytest
from ansible_collections.ak1ra_lab.general.plugins.module_utils import cpu

CPUINFO = """\
processor\t: 0
vendor_id\t: AuthenticAMD
model name\t: AMD EPYC 7B13
flags\t\t: fpu pni ssse3 sse4_1 sse4_2 popcnt cx16 lahf_lm avx avx2 bmi1 bmi2 f16c fma movbe abm xsave
\n\
processor\t: 1
vendor_id\t: AuthenticAMD
model name\t: AMD EPYC 7B13
flags\t\t: fpu pni ssse3 sse4_1 sse4_2 popcnt cx16 lahf_lm avx avx2 bmi1 bmi2 f16c fma movbe abm xsave
"""


def test_parse_proc_cpuinfo_reads_entries(tmp_path: Path) -> None:
    path = tmp_path / "cpuinfo"
    path.write_text(CPUINFO, encoding="utf-8")

    entries = cpu.parse_proc_cpuinfo(str(path))

    assert len(entries) == 2
    assert entries[0]["vendor_id"] == "AuthenticAMD"
    assert entries[0]["model name"] == "AMD EPYC 7B13"
    assert "avx2" in entries[1]["flags"]


def test_parse_proc_cpuinfo_missing_file_returns_empty() -> None:
    assert cpu.parse_proc_cpuinfo("/nonexistent/cpuinfo") == []


def test_detect_cpu_flags_intersects_logical_cpus() -> None:
    entries = [
        {"flags": "sse4_1 avx avx2"},
        {"flags": "sse4_1 avx"},
    ]

    assert cpu.detect_cpu_flags(entries) == ["avx", "sse4_1"]


def test_detect_cpu_flags_uses_architecture_specific_key() -> None:
    entries = [{"features": "fp asimd"}, {"features": "fp asimd"}]

    assert cpu.detect_cpu_flags(entries) == ["asimd", "fp"]


V2_FLAGS = ["pni", "ssse3", "sse4_1", "sse4_2", "popcnt", "cx16", "lahf_lm"]
V3_FLAGS = ["avx", "avx2", "bmi1", "bmi2", "f16c", "fma", "movbe", "abm", "xsave"]
V4_FLAGS = ["avx512f", "avx512bw", "avx512cd", "avx512dq", "avx512vl"]


@pytest.mark.parametrize(
    ("flags", "expected"),
    [
        ([], {"x86-64-v1": False, "x86-64-v2": False, "x86-64-v3": False, "x86-64-v4": False}),
        (["fpu"], {"x86-64-v1": True, "x86-64-v2": False, "x86-64-v3": False, "x86-64-v4": False}),
        (
            ["sse3", "ssse3", "sse4_1", "sse4_2", "popcnt", "cx16", "lahf_lm"],
            {"x86-64-v1": True, "x86-64-v2": True, "x86-64-v3": False, "x86-64-v4": False},
        ),
        (
            V2_FLAGS + ["avx", "avx2", "bmi1", "bmi2", "f16c", "fma", "movbe", "lzcnt", "osxsave"],
            {"x86-64-v1": True, "x86-64-v2": True, "x86-64-v3": True, "x86-64-v4": False},
        ),
        (
            V2_FLAGS + V3_FLAGS + V4_FLAGS,
            {"x86-64-v1": True, "x86-64-v2": True, "x86-64-v3": True, "x86-64-v4": True},
        ),
        # All v3 flags present, but missing one v2 flag (cx16) -> v2 and v3 must both be False.
        (
            [flag for flag in V2_FLAGS if flag != "cx16"] + V3_FLAGS,
            {"x86-64-v1": True, "x86-64-v2": False, "x86-64-v3": False, "x86-64-v4": False},
        ),
    ],
)
def test_compute_x86_64_levels(flags: list[str], expected: dict[str, bool]) -> None:
    assert cpu.compute_x86_64_levels(flags) == expected


def test_compute_microarch_levels_ignores_non_x86() -> None:
    assert cpu.compute_microarch_levels("aarch64", ["asimd"]) == {}


def test_highest_microarch_level() -> None:
    levels = {"x86-64-v1": True, "x86-64-v2": True, "x86-64-v3": True, "x86-64-v4": False}

    assert cpu.highest_microarch_level(levels) == "x86-64-v3"
    assert cpu.highest_microarch_level({"armv8-a": True, "armv8.2-a": True, "armv9-a": False}) == "armv8.2-a"
    assert cpu.highest_microarch_level({}) == ""


def test_collect_cpu_facts(tmp_path: Path) -> None:
    path = tmp_path / "cpuinfo"
    path.write_text(CPUINFO, encoding="utf-8")

    facts = cpu.collect_cpu_facts(cpuinfo_path=str(path), architecture="x86_64")

    assert facts["architecture"] == "x86_64"
    assert facts["vendor"] == "AuthenticAMD"
    assert facts["model"] == "AMD EPYC 7B13"
    assert facts["logical_cpus"] == 2
    assert facts["microarch_level"] == "x86-64-v3"
    assert facts["microarch_levels"] == {
        "x86-64-v1": True,
        "x86-64-v2": True,
        "x86-64-v3": True,
        "x86-64-v4": False,
    }
    assert "avx2" in facts["flags"]


def test_collect_cpu_facts_arm_ignores_summary_stanza_and_missing_file(tmp_path: Path) -> None:
    arm_cpuinfo = tmp_path / "arm_cpuinfo"
    arm_cpuinfo.write_text(
        "processor\t: 0\nFeatures\t: fp asimd\n\n"
        "processor\t: 1\nFeatures\t: fp asimd\n\n"
        "Hardware\t: BCM2835\nSerial\t\t: 00000000\n",
        encoding="utf-8",
    )
    arm_facts = cpu.collect_cpu_facts(cpuinfo_path=str(arm_cpuinfo), architecture="aarch64")
    assert arm_facts["logical_cpus"] == 2
    assert arm_facts["vendor"] == ""
    assert arm_facts["model"] == ""
    assert arm_facts["flags"] == ["asimd", "fp"]
    assert arm_facts["microarch_levels"] == {}
    assert arm_facts["microarch_level"] == ""

    empty_facts = cpu.collect_cpu_facts(cpuinfo_path=str(tmp_path / "missing"), architecture="x86_64")
    assert empty_facts["logical_cpus"] == 0
    assert empty_facts["flags"] == []
    assert empty_facts["microarch_level"] == ""
