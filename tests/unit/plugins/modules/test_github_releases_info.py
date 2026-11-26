# Copyright: (c) 2026, ak1ra <ak1ra.komj@gmail.com>
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)

"""Unit tests for plugins/modules/github_releases_info.py."""

from __future__ import annotations

import io
import json
from typing import Any, NoReturn

import pytest
from ansible_collections.ak1ra_lab.general.plugins.modules import github_releases_info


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
    def __init__(self, params: dict[str, Any]) -> None:
        self.params = params

    def exit_json(self, **kwargs: Any) -> NoReturn:
        raise _ExitJson(kwargs)

    def fail_json(self, msg: str, **kwargs: Any) -> NoReturn:
        raise _FailJson(msg, kwargs)


def _params(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "repo": "ak1ra-lab/tool",
        "release_tag": "",
        "token": "",
        "validate_certs": True,
        "timeout": 30,
        "require_digest": True,
        "asset_checksum": "",
        "asset_url": "",
        "asset_name": "",
        "asset_name_regex": "",
        "asset_name_contains": [],
        "asset_os": "linux",
        "asset_arch": "amd64",
        "asset_distro": "debian",
        "asset_libc": "gnu",
        "asset_microarch": "",
        "preferred_asset_families": ["deb", "archive"],
    }
    base.update(overrides)
    return base


def _patch_module(monkeypatch: pytest.MonkeyPatch, params: dict[str, Any]) -> None:
    monkeypatch.setattr(github_releases_info, "AnsibleModule", lambda **_kwargs: _StubAnsibleModule(params))


def _mock_fetch(monkeypatch: pytest.MonkeyPatch, payload: Any, *, status: int = 200, body: bytes = b"") -> list[str]:
    seen_urls: list[str] = []

    def _fake_fetch(_module: Any, url: str, **_kwargs: Any) -> tuple[Any, dict[str, Any]]:
        seen_urls.append(url)
        if status != 200:
            return None, {"status": status, "msg": f"HTTP {status}", "body": body}
        return io.BytesIO(json.dumps(payload).encode("utf-8")), {"status": 200, "msg": "OK"}

    monkeypatch.setattr(github_releases_info, "fetch_url", _fake_fetch)
    return seen_urls


def test_main_normalizes_repo_and_selects_asset(monkeypatch: pytest.MonkeyPatch) -> None:
    release_payload = {
        "id": 42,
        "tag_name": "v1.2.3",
        "assets": [
            {
                "id": 1,
                "name": "tool_1.2.3_linux_amd64.deb",
                "browser_download_url": "https://example.invalid/tool.deb",
                "digest": "sha256:" + "a" * 64,
            },
            {
                "id": 2,
                "name": "tool_1.2.3_darwin_arm64.tar.gz",
                "browser_download_url": "https://example.invalid/tool.tar.gz",
                "digest": "sha256:" + "b" * 64,
            },
        ],
    }
    seen_urls = _mock_fetch(monkeypatch, release_payload)
    _patch_module(monkeypatch, _params(repo="/ak1ra-lab/tool/"))

    with pytest.raises(_ExitJson) as exc:
        github_releases_info.main()

    assert seen_urls == ["https://api.github.com/repos/ak1ra-lab/tool/releases/latest"]
    assert exc.value.kwargs.get("changed", False) is False
    assert exc.value.kwargs["repo"] == "ak1ra-lab/tool"
    assert exc.value.kwargs["selected_asset"]["name"] == "tool_1.2.3_linux_amd64.deb"
    assert exc.value.kwargs["download_verification"] == "github-digest"


def test_main_fails_on_http_error_and_non_dict_json(monkeypatch: pytest.MonkeyPatch) -> None:
    _mock_fetch(monkeypatch, None, status=404, body=b'{"message":"Not Found"}')
    _patch_module(monkeypatch, _params())
    with pytest.raises(_FailJson, match="failed to query GitHub release metadata") as exc:
        github_releases_info.main()
    assert exc.value.kwargs["status"] == 404
    assert "Not Found" in exc.value.kwargs["response"]

    _mock_fetch(monkeypatch, ["not", "an", "object"])
    _patch_module(monkeypatch, _params())
    with pytest.raises(_FailJson, match="must be a JSON object"):
        github_releases_info.main()


def test_main_ambiguous_selection_includes_candidate_assets(monkeypatch: pytest.MonkeyPatch) -> None:
    release_payload = {
        "tag_name": "v1.0.0",
        "assets": [
            {"name": "tool_linux_amd64.tar.gz", "browser_download_url": "https://example.invalid/1"},
            {"name": "tool_linux_amd64.zip", "browser_download_url": "https://example.invalid/2"},
        ],
    }
    _mock_fetch(monkeypatch, release_payload)
    _patch_module(monkeypatch, _params(require_digest=False))

    with pytest.raises(_FailJson, match="Multiple GitHub release assets") as exc:
        github_releases_info.main()
    assert len(exc.value.kwargs["candidate_assets"]) == 2


def test_main_enforces_input_validation_and_require_digest(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_module(monkeypatch, _params(asset_url="https://a", asset_name="b"))
    with pytest.raises(_FailJson, match="mutually exclusive"):
        github_releases_info.main()

    _patch_module(monkeypatch, _params(asset_microarch="v9"))
    with pytest.raises(_FailJson, match="asset_microarch"):
        github_releases_info.main()

    _mock_fetch(
        monkeypatch,
        {
            "tag_name": "v1.0.0",
            "assets": [{"name": "tool_linux_amd64.deb", "browser_download_url": "https://example.invalid/1"}],
        },
    )
    _patch_module(monkeypatch, _params(require_digest=True))
    with pytest.raises(_FailJson, match="require_digest is true"):
        github_releases_info.main()
