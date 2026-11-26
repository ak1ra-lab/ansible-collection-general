# Copyright: (c) 2026, ak1ra <ak1ra.komj@gmail.com>
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)

"""Unit tests for plugins/lookup/random_base64_key.py."""

from __future__ import annotations

import base64

import pytest
from ansible.errors import AnsibleLookupError
from ansible_collections.ak1ra_lab.general.plugins.lookup.random_base64_key import (
    LookupModule,
)


def generate(**kwargs: object) -> str:
    result = LookupModule().run([], {}, **kwargs)
    assert isinstance(result, list)
    assert len(result) == 1
    assert isinstance(result[0], str)
    return result[0]


def test_default_bytes() -> None:
    decoded = base64.b64decode(generate(), validate=True)
    assert len(decoded) == 32


def test_custom_bytes() -> None:
    decoded = base64.b64decode(generate(bytes=16), validate=True)
    assert len(decoded) == 16


def test_bytes_accepts_numeric_strings() -> None:
    decoded = base64.b64decode(generate(bytes="8"), validate=True)
    assert len(decoded) == 8


def test_new_key_on_every_evaluation() -> None:
    assert generate(bytes=16) != generate(bytes=16)


@pytest.mark.parametrize("size", [0, -1, True, False, 1.5, 0.5, "nope", None])
def test_invalid_bytes(size: object) -> None:
    with pytest.raises(AnsibleLookupError):
        generate(bytes=size)


def test_unknown_kwargs_rejected() -> None:
    with pytest.raises(AnsibleLookupError, match="unexpected option"):
        generate(length=16)


def test_positional_terms_rejected() -> None:
    with pytest.raises(AnsibleLookupError):
        LookupModule().run(["16"], {})
