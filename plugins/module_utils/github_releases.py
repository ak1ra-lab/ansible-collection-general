# Copyright: (c) 2026, ak1ra <ak1ra.komj@gmail.com>
# GNU General Public License v3.0+ (see LICENSE or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import annotations

import ast
import hashlib
import platform
import re
from collections.abc import Mapping, Sequence
from typing import Any
from urllib.parse import quote

API_BASE_URL = "https://api.github.com"
API_ACCEPT = "application/vnd.github+json"
API_VERSION = "2026-03-10"

OS_FACT_MAP = {
    "linux": "linux",
    "darwin": "darwin",
    "freebsd": "freebsd",
    "openbsd": "openbsd",
    "netbsd": "netbsd",
    "win32nt": "windows",
}

ARCH_FACT_MAP = {
    "amd64": "amd64",
    "x86_64": "amd64",
    "i386": "386",
    "i686": "386",
    "arm64": "arm64",
    "aarch64": "arm64",
    "armv7": "armv7",
    "armv7l": "armv7",
    "armv6": "armv6",
    "armv6l": "armv6",
    "ppc64le": "ppc64le",
    "ppc64el": "ppc64le",
    "riscv64": "riscv64",
    "s390x": "s390x",
}

DISTRO_FACT_MAP = {
    "debian": "debian",
    "ubuntu": "ubuntu",
    "redhat": "rhel",
    "red hat enterprise linux": "rhel",
    "centos": "centos",
    "rocky": "rocky",
    "almalinux": "almalinux",
    "fedora": "fedora",
    "alpine": "alpine",
    "opensuse": "suse",
    "opensuse leap": "suse",
    "suse": "suse",
}

LIBC_FACT_MAP = {
    "alpine": "musl",
    "debian": "gnu",
    "ubuntu": "gnu",
    "redhat": "gnu",
    "red hat enterprise linux": "gnu",
    "centos": "gnu",
    "rocky": "gnu",
    "almalinux": "gnu",
    "fedora": "gnu",
    "opensuse": "gnu",
    "opensuse leap": "gnu",
    "suse": "gnu",
}

OS_ALIAS_MAP = {
    "linux": ["linux"],
    "darwin": ["darwin", "macos", "osx", "mac"],
    "windows": ["windows", "win32", "win64"],
    "freebsd": ["freebsd"],
    "openbsd": ["openbsd"],
    "netbsd": ["netbsd"],
}

# Asset filename tokens for x86-64 microarchitecture levels, covering common
# naming styles: x86-64-v3, x86_64_v3 (GoReleaser), amd64-v3, x86_64v3, ...
MICROARCH_LEVEL_ALIASES = {
    f"x86-64-v{level}": [
        f"{prefix}{separator}v{level}" for prefix in ("x86-64", "x86_64", "amd64") for separator in ("-", "_", "")
    ]
    for level in range(1, 5)
}

ARCH_ALIAS_MAP = {
    "amd64": ["amd64", "x86_64", "x86-64", "x64", "64bit"],
    "386": ["386", "i386", "i686", "32bit"],
    "arm64": ["arm64", "aarch64", "armv8"],
    "armv7": ["armv7", "armv7l", "armhf"],
    "armv6": ["armv6", "armv6l", "armel"],
    "ppc64le": ["ppc64le", "ppc64el"],
    "riscv64": ["riscv64"],
    "s390x": ["s390x"],
}

LIBC_ALIAS_MAP = {
    "gnu": ["gnu", "glibc"],
    "musl": ["musl"],
}

DISTRO_ALIAS_MAP = {
    "debian": ["debian"],
    "ubuntu": ["ubuntu"],
    "rhel": ["rhel", "redhat", "el"],
    "centos": ["centos"],
    "rocky": ["rocky"],
    "almalinux": ["almalinux"],
    "fedora": ["fedora"],
    "alpine": ["alpine"],
    "suse": ["suse", "opensuse"],
}

CHECKSUM_LENGTH_TO_ALGORITHM = {
    32: "md5",
    40: "sha1",
    56: "sha224",
    64: "sha256",
    96: "sha384",
    128: "sha512",
}

ASSET_EXTENSION_PATTERN = re.compile(
    r"(\.pkg\.tar\.zst|\.pkg\.tar\.xz|\.tar\.gz|\.tar\.xz|\.tar\.bz2|\.tgz|\.tbz2|\.txz|\.deb|\.rpm|\.apk|\.zip)$"
)
SIMPLE_EXTENSION_PATTERN = re.compile(r"\.[^.]+$")
HEX_DIGEST_PATTERN = re.compile(r"^[0-9a-fA-F]+$")


def lower_string(value: Any) -> str:
    return str(value or "").lower()


def ensure_string_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        stripped = value.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            try:
                parsed = ast.literal_eval(stripped)
            except (SyntaxError, ValueError):
                pass
            else:
                if isinstance(parsed, (list, tuple)):
                    return [str(item) for item in parsed]
        return [value]
    return [str(item) for item in value]


def split_repo(repo: str) -> tuple[str, str]:
    parts = [part for part in str(repo).strip("/").split("/") if part]
    if len(parts) != 2:
        raise ValueError("repo must be in OWNER/REPO format")
    return parts[0], parts[1]


def build_release_api_url(repo: str, release_tag: str) -> str:
    owner, name = split_repo(repo)
    suffix = f"tags/{quote(release_tag, safe='')}" if release_tag else "latest"
    return f"{API_BASE_URL}/repos/{quote(owner, safe='')}/{quote(name, safe='')}/releases/{suffix}"


def build_request_headers(token: str) -> dict[str, str]:
    headers = {
        "Accept": API_ACCEPT,
        "X-GitHub-Api-Version": API_VERSION,
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def parse_os_release(paths: Sequence[str] = ("/etc/os-release", "/usr/lib/os-release")) -> dict[str, str]:
    for path in paths:
        try:
            with open(path, "r", encoding="utf-8") as handle:
                data = {}
                for line in handle:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue

                    key, value = line.split("=", 1)
                    data[key.lower()] = value.strip().strip('"').strip("'")
                return data
        except OSError:
            continue

    return {}


def detect_local_platform_facts() -> dict[str, str]:
    os_release = parse_os_release()
    return {
        "system": lower_string(platform.system()),
        "architecture": lower_string(platform.machine()),
        "distribution": lower_string(os_release.get("id", "")),
    }


def normalize_microarch(value: Any) -> str:
    microarch = lower_string(value).strip()
    if not microarch:
        return ""
    match = re.match(r"^v?([1-4])$", microarch)
    if match:
        return f"x86-64-v{match.group(1)}"
    if microarch not in MICROARCH_LEVEL_ALIASES:
        allowed = ", ".join(MICROARCH_LEVEL_ALIASES)
        raise ValueError(f"asset_microarch must be empty or one of {allowed} (shorthands v1..v4 are accepted)")
    return microarch


def normalized_request_platform(
    *,
    asset_os: str = "",
    asset_arch: str = "",
    asset_distro: str = "",
    asset_libc: str = "",
    asset_microarch: str = "",
    facts: Mapping[str, Any] | None = None,
) -> dict[str, str]:
    detected_facts = detect_local_platform_facts()
    if facts:
        detected_facts.update(
            {
                "system": lower_string(facts.get("system")) or detected_facts["system"],
                "architecture": lower_string(facts.get("architecture")) or detected_facts["architecture"],
                "distribution": lower_string(facts.get("distribution")) or detected_facts["distribution"],
            }
        )

    system = detected_facts["system"]
    architecture = detected_facts["architecture"]
    distribution = detected_facts["distribution"]

    requested_os = lower_string(asset_os).strip() or OS_FACT_MAP.get(system, "")
    requested_arch = lower_string(asset_arch).strip() or ARCH_FACT_MAP.get(architecture, "")

    requested_distro = lower_string(asset_distro).strip()
    if not requested_distro and requested_os == "linux" and system == "linux":
        requested_distro = DISTRO_FACT_MAP.get(distribution, "")

    requested_libc = lower_string(asset_libc).strip()
    if not requested_libc and requested_os == "linux":
        libc_key = requested_distro or (distribution if system == "linux" else "")
        requested_libc = LIBC_FACT_MAP.get(libc_key, "gnu")

    requested_microarch = normalize_microarch(asset_microarch)

    return {
        "requested_os": requested_os,
        "requested_arch": requested_arch,
        "requested_distro": requested_distro,
        "requested_libc": requested_libc,
        "requested_microarch": requested_microarch,
    }


def detect_file_extension(name_lower: str) -> str:
    match = ASSET_EXTENSION_PATTERN.search(name_lower)
    if match:
        return match.group(0)

    match = SIMPLE_EXTENSION_PATTERN.search(name_lower)
    return match.group(0) if match else ""


def detect_package_type(name_lower: str) -> str:
    if name_lower.endswith(".deb"):
        return "deb"
    if name_lower.endswith(".rpm"):
        return "rpm"
    if name_lower.endswith(".apk"):
        return "apk"
    if name_lower.endswith((".pkg.tar.zst", ".pkg.tar.xz")):
        return "pkg"
    return ""


def detect_archive_type(name_lower: str) -> str:
    if name_lower.endswith((".tar.gz", ".tgz")):
        return "tar.gz"
    if name_lower.endswith((".tar.xz", ".txz")):
        return "tar.xz"
    if name_lower.endswith((".tar.bz2", ".tbz2")):
        return "tar.bz2"
    if name_lower.endswith(".zip"):
        return "zip"
    return ""


def parse_digest(digest: str) -> tuple[str, str, str]:
    digest = str(digest or "")
    if ":" not in digest:
        return digest, "", ""

    algorithm, value = digest.split(":", 1)
    return digest, lower_string(algorithm), value.strip()


def infer_alias_matches(
    name_lower: str,
    alias_map: Mapping[str, Sequence[str]],
    pattern_template: str = r"(^|[._-]){0}([._-]|$)",
) -> list[str]:
    matches = []
    for canonical, aliases in alias_map.items():
        for alias in aliases:
            pattern = pattern_template.format(re.escape(alias))
            if re.search(pattern, name_lower):
                matches.append(canonical)
                break
    return matches


# Microarch level tokens must not run into a version string: in
# tool-amd64-v1.19.30.deb the "v1" belongs to version 1.19.30, so a
# level tag is only recognized when the following separator is not directly
# followed by a digit (the rare "level-1.2.3" spelling is left untagged).
MICROARCH_ALIAS_PATTERN = r"(^|[._-]){0}(?:[._-](?!\d)|$)"


def infer_microarch_matches(name_lower: str) -> list[str]:
    return infer_alias_matches(name_lower, MICROARCH_LEVEL_ALIASES, MICROARCH_ALIAS_PATTERN)


def normalize_release(release_raw: Mapping[str, Any], repo: str, api_url: str) -> dict[str, Any]:
    assets_raw = release_raw.get("assets") or []
    return {
        "repo": repo,
        "api_url": api_url,
        "id": release_raw.get("id") or "",
        "tag_name": release_raw.get("tag_name") or "",
        "name": release_raw.get("name") or "",
        "html_url": release_raw.get("html_url") or "",
        "draft": bool(release_raw.get("draft", False)),
        "prerelease": bool(release_raw.get("prerelease", False)),
        "published_at": release_raw.get("published_at") or "",
        "target_commitish": release_raw.get("target_commitish") or "",
        "asset_count": len(assets_raw),
    }


def normalize_asset(asset_raw: Mapping[str, Any]) -> dict[str, Any]:
    name = str(asset_raw.get("name") or "")
    name_lower = name.lower()
    digest, digest_algorithm, digest_value = parse_digest(asset_raw.get("digest") or "")
    package_type = detect_package_type(name_lower)
    archive_type = detect_archive_type(name_lower)

    return {
        "id": asset_raw.get("id") or "",
        "name": name,
        "label": asset_raw.get("label") or "",
        "size": int(asset_raw.get("size") or 0),
        "content_type": asset_raw.get("content_type") or "",
        "state": asset_raw.get("state") or "",
        "browser_download_url": asset_raw.get("browser_download_url") or "",
        "download_count": int(asset_raw.get("download_count") or 0),
        "created_at": asset_raw.get("created_at") or "",
        "updated_at": asset_raw.get("updated_at") or "",
        "digest": digest,
        "digest_algorithm": digest_algorithm,
        "digest_value": digest_value,
        "file_extension": detect_file_extension(name_lower),
        "package_type": package_type,
        "archive_type": archive_type,
        "asset_family": package_type or ("archive" if archive_type else "raw"),
        "inferred_os": infer_alias_matches(name_lower, OS_ALIAS_MAP),
        "inferred_arch": infer_alias_matches(name_lower, ARCH_ALIAS_MAP),
        "inferred_distro": infer_alias_matches(name_lower, DISTRO_ALIAS_MAP),
        "inferred_libc": infer_alias_matches(name_lower, LIBC_ALIAS_MAP),
        "inferred_microarch": infer_microarch_matches(name_lower),
    }


def asset_matches_platform(asset: Mapping[str, Any], requested_platform: Mapping[str, str]) -> bool:
    for requested_key, inferred_key in (
        ("requested_os", "inferred_os"),
        ("requested_arch", "inferred_arch"),
        ("requested_distro", "inferred_distro"),
        ("requested_libc", "inferred_libc"),
        ("requested_microarch", "inferred_microarch"),
    ):
        requested_value = requested_platform.get(requested_key, "")
        inferred_values = asset.get(inferred_key) or []
        if requested_value and inferred_values and requested_value not in inferred_values:
            return False
    return True


def prefer_specific_candidates(
    candidates: Sequence[dict[str, Any]],
    requested_value: str,
    inferred_key: str,
) -> list[dict[str, Any]]:
    if len(candidates) <= 1 or not requested_value:
        return list(candidates)

    specific_candidates = [
        asset for asset in candidates if asset.get(inferred_key) and requested_value in asset[inferred_key]
    ]
    return specific_candidates or list(candidates)


class NoMatchingAssetError(LookupError):
    """Raised when asset selection leaves zero matching candidates."""

    def __init__(self, message: str, candidates: Sequence[dict[str, Any]] = ()) -> None:
        super().__init__(message)
        self.candidates = list(candidates)


class AmbiguousAssetError(RuntimeError):
    """Raised when asset selection leaves more than one matching candidate."""

    def __init__(self, message: str, candidates: Sequence[dict[str, Any]] = ()) -> None:
        super().__init__(message)
        self.candidates = list(candidates)


def select_candidate_assets(
    repo: str,
    assets: Sequence[dict[str, Any]],
    requested_platform: Mapping[str, str],
    *,
    asset_url: str = "",
    asset_name: str = "",
    asset_name_regex: str = "",
    asset_name_contains: Any = (),
    preferred_asset_families: Any = (),
) -> tuple[list[dict[str, Any]], str, dict[str, Any]]:
    asset_url = str(asset_url or "")
    asset_name = str(asset_name or "")
    asset_name_regex = str(asset_name_regex or "")
    contains_tokens = [value.lower() for value in ensure_string_list(asset_name_contains) if value]

    candidates = list(assets)
    selected_family = ""

    if asset_url:
        candidates = [asset for asset in assets if asset.get("browser_download_url") == asset_url]
    elif asset_name:
        candidates = [asset for asset in assets if asset.get("name") == asset_name]
    else:
        if asset_name_regex:
            try:
                pattern = re.compile(asset_name_regex)
            except re.error as exc:
                raise ValueError(f"asset_name_regex is invalid: {exc}") from exc

            candidates = [asset for asset in candidates if pattern.search(str(asset.get("name") or ""))]

        if contains_tokens:
            candidates = [
                asset
                for asset in candidates
                if all(token in lower_string(asset.get("name")) for token in contains_tokens)
            ]

        candidates = [asset for asset in candidates if asset_matches_platform(asset, requested_platform)]

        for asset_family in ensure_string_list(preferred_asset_families):
            asset_family = asset_family.lower()
            matching_family_assets = [
                asset for asset in candidates if lower_string(asset.get("asset_family")) == asset_family
            ]
            if matching_family_assets:
                selected_family = asset_family
                candidates = matching_family_assets
                break

        candidates = prefer_specific_candidates(
            candidates,
            requested_platform.get("requested_distro", ""),
            "inferred_distro",
        )
        candidates = prefer_specific_candidates(
            candidates,
            requested_platform.get("requested_libc", ""),
            "inferred_libc",
        )
        candidates = prefer_specific_candidates(
            candidates,
            requested_platform.get("requested_os", ""),
            "inferred_os",
        )
        candidates = prefer_specific_candidates(
            candidates,
            requested_platform.get("requested_arch", ""),
            "inferred_arch",
        )
        candidates = prefer_specific_candidates(
            candidates,
            requested_platform.get("requested_microarch", ""),
            "inferred_microarch",
        )

    if not candidates:
        raise NoMatchingAssetError(
            f"No GitHub release assets matched for {repo}. Use the github_releases_info module's "
            "asset_name_regex or asset_name_contains inputs to narrow the selection, or inspect the "
            "returned assets and candidate_assets lists.",
            candidates=[],
        )

    if len(candidates) != 1:
        candidate_names = ", ".join(str(asset.get("name") or "") for asset in candidates)
        raise AmbiguousAssetError(
            f"Multiple GitHub release assets matched for {repo}: {candidate_names}. Refine selection inputs "
            "(e.g. asset_microarch, asset_name_regex, or asset_name_contains) or inspect the "
            "candidate_assets output of the github_releases_info module.",
            candidates=candidates,
        )

    return candidates, selected_family, candidates[0]


def prepare_download_hints(
    selected_asset: Mapping[str, Any],
    *,
    asset_checksum: str = "",
) -> dict[str, str]:
    explicit_checksum = str(asset_checksum or "").strip()
    selected_digest = str(selected_asset.get("digest") or "")

    if explicit_checksum:
        download_verification = "explicit"
        algorithm, value = checksum_parts(explicit_checksum)
        download_checksum = f"{algorithm}:{value}"
    elif selected_digest:
        download_verification = "github-digest"
        download_checksum = selected_digest
    else:
        download_verification = "none"
        download_checksum = ""

    return {
        "download_url": str(selected_asset.get("browser_download_url") or ""),
        "download_checksum": download_checksum,
        "download_verification": download_verification,
    }


def checksum_parts(checksum: str) -> tuple[str, str]:
    checksum = str(checksum or "").strip()
    if not checksum:
        return "", ""

    if ":" in checksum:
        raw_algorithm, raw_value = checksum.split(":", 1)
        algorithm = lower_string(raw_algorithm).strip()
        value = raw_value.strip().lower()
        if algorithm not in hashlib.algorithms_available:
            raise ValueError(f"unsupported checksum algorithm {algorithm!r}")
        digest_size = hashlib.new(algorithm).digest_size
        if digest_size == 0:
            raise ValueError(f"unsupported checksum algorithm {algorithm!r}")
        if not HEX_DIGEST_PATTERN.fullmatch(value):
            raise ValueError("checksum digest must be hexadecimal")
        expected_length = digest_size * 2
        if len(value) != expected_length:
            raise ValueError(f"{algorithm} checksum must contain {expected_length} hexadecimal characters")
        return algorithm, value

    if HEX_DIGEST_PATTERN.fullmatch(checksum):
        algorithm = CHECKSUM_LENGTH_TO_ALGORITHM.get(len(checksum), "")
        if algorithm:
            return algorithm, checksum.lower()

    raise ValueError("checksum must be in algorithm:value format or be a recognizable hexadecimal digest")
