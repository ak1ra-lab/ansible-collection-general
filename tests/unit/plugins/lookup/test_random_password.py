# Copyright: (c) 2026, ak1ra <ak1ra.komj@gmail.com>
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)

"""Unit tests for plugins/lookup/random_password.py."""

from __future__ import annotations

import string

import pytest
from ansible.errors import AnsibleLookupError
from ansible_collections.ak1ra_lab.general.plugins.lookup.random_password import (
    LookupModule,
)


def generate(**kwargs: object) -> str:
    result = LookupModule().run([], {}, **kwargs)
    assert isinstance(result, list)
    assert len(result) == 1
    assert isinstance(result[0], str)
    return result[0]


def test_default_length_and_alphabet() -> None:
    password = generate()
    assert len(password) == 32
    assert set(password) <= set(string.ascii_letters + string.digits)


def test_length_and_custom_alphabet() -> None:
    password = generate(length=16, alphabet="ab")
    assert len(password) == 16
    assert set(password) <= {"a", "b"}


def test_length_accepts_numeric_strings() -> None:
    assert len(generate(length="8")) == 8


def test_new_password_on_every_evaluation() -> None:
    assert generate(length=16) != generate(length=16)


@pytest.mark.parametrize("length", [0, -1, True, False, 1.5, 0.5, "nope", None])
def test_invalid_length(length: object) -> None:
    with pytest.raises(AnsibleLookupError):
        generate(length=length)


@pytest.mark.parametrize("alphabet", ["", 3, None])
def test_invalid_alphabet(alphabet: object) -> None:
    with pytest.raises(AnsibleLookupError):
        generate(alphabet=alphabet)


def test_unknown_kwargs_rejected() -> None:
    with pytest.raises(AnsibleLookupError, match="unexpected option"):
        generate(chars="digits")


def test_positional_terms_rejected() -> None:
    with pytest.raises(AnsibleLookupError):
        LookupModule().run(["32"], {})
