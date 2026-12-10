# Contributing

## Setup

Prerequisites: `uv`, a Podman daemon (rootless is enough; CI uses rootful),
and `go` on the controller for the `go_build` scenario.

```shell
just sync
just collections-install-local
```

`just sync` installs the `dev` dependency group (ruff, mypy, ansible-core,
ansible-lint, tox-ansible, Molecule, pre-commit, antsibull-docs, Sphinx).
`just collections-install-local` installs the working tree and the shared
test-only collections into `.ansible/collections` so FQCN role references, the
modules' `module_utils` imports, and ansible-lint resolve for lint, mypy, and
docs. `just collections-install` installs the released collection from Galaxy
for a consumer-style check. Molecule installs the collection under test itself
and reads its test collection requirements from `tests/requirements.yml`; the
`just molecule-*` recipes keep its Ansible data under the repository's
`.ansible/` directory.

The repository's `ansible.cfg` sets `collections_path=./.ansible/collections`
for development commands.

## Checks

```shell
just fmt           # ruff check --fix + ruff format over plugins/ and tests/
just lint          # read-only ruff check + format check
just typecheck     # mypy over plugins/ and tests/
just unit-test     # ansible-test units in the tox-ansible unit-py3.13-2.21 env
just tox-list      # show the tox-ansible ansible-core/Python matrix
just ansible-lint  # ansible-lint (profile: production)
just changelog-lint # antsibull-changelog fragment lint
just docs-lint     # antsibull-docs lint-collection-docs
just docs-build    # regenerate reference pages + sphinx-build -W
just secret-scan   # scan full git history with trufflehog
```

`just all` runs lint, typecheck, unit tests, ansible-lint, changelog lint,
docs lint, and the docs build. Molecule is separate because it needs a
container runtime.

Run one matrix entry with `just tox sanity-py3.13-2.21` (or any environment
shown by `just tox-list`). `ansible-test sanity` is the authoritative
Ansible/Python gate; mypy is the fast local typecheck. The matrix follows
ansible-core 2.19/2.20/2.21 plus the weekly devel/milestone environments, and
`tox-ansible` installs the test-only collections from `tests/requirements.yml`
and the `galaxy.yml` dependencies through `ade`; tox does not use the
project-local `.ansible/collections`.

Python changes under `plugins/` and `tests/` must pass ruff lint, ruff format,
mypy, and the unit tests. Ansible changes must pass ansible-lint and the
Molecule scenarios. Docs changes must pass `just docs-build`.

## Testing with Molecule

Molecule scenarios live flat under `extensions/molecule/<name>/`. Each
scenario owns its containers: the shared `create.yml`/`destroy.yml` playbooks
build names from the scenario name and a checkout hash, so scenarios and
parallel checkouts cannot collide. There is no shared `default` lifecycle
scenario and no `shared_state`.

| Scenario | Coverage |
| --- | --- |
| `apt_conf` | Generic `apt_conf` module scalar/list rendering, permissions, `apt-config dump` validation, teardown |
| `apt_repository` | PostgreSQL PGDG keyring, release pinning, unattended-upgrades, and APT index refresh across Debian 12/13 and Ubuntu 24.04/26.04; deb-multimedia `.deb` keyring extraction on Debian 13; dependency install and role teardown |
| `debian_base` | DEB822 archive/security sources, backports pinning and first-run index refresh, unattended-upgrades drop-ins, force-IPv4, baseline package, sudoers |
| `docker` | Docker CE repository, pinning, unattended-upgrades, `apt-get install --simulate`, `/etc/docker/daemon.json` merging, and `docker` group membership across Debian and Ubuntu without starting `dockerd` |
| `go_build` | Controller-only fixture git repository (no containers), subdirectory `go_build_chdir` build, URL-derived checkout path, stamp-based rebuild skip |
| `pyproject_install_local` | `uv build --wheel` on the controller, wheel install into the target venv, remote wheel cleanup |
| `pyproject_install_pypi` | PyPI install into a target venv, role-provided system packages |

The default managed nodes are the Debian 12/13 systemd images from
[ak1ra-lab/docker-systemd](https://github.com/ak1ra-lab/docker-systemd). Cross-distro
scenarios (`apt_repository`, `docker`) select `MOLECULE_CONTAINER_GROUP=test_resources`
to cover both Debian 12/13 and Ubuntu 24.04/26.04. `debian_base` remains Debian-only.

```shell
just molecule-test                   # every scenario
just molecule-test-one apt_repository
just molecule-syntax                 # syntax-check converge playbooks
just molecule-list
```

Molecule's dependency action installs `tests/requirements.yml`
(`containers.podman`, `community.docker`); ansible-compat's prerun installs
the collection under test and its `galaxy.yml` dependencies. The
`just molecule-*` recipes keep Ansible data under the repository's `.ansible/`
directory.

Podman is required. Rootless Podman works for the whole general suite; CI uses
rootful Podman for a uniform systemd container runtime. A Docker daemon is
supported as an alternative; set `MOLECULE_CONTAINER_RUNTIME=docker` for every
molecule invocation. The controller additionally needs `go` (the `go_build`
scenario) and `uv` (the `pyproject_install` local scenario).

Molecule caches scenario state, so a changed `molecule.yml` needs
`molecule reset` (or `destroy`).

## Changelog

`CHANGELOG.rst` is the canonical changelog and is generated by
`antsibull-changelog`. Do not edit it by hand.

- Add a YAML fragment under `changelogs/fragments/` for every user-visible
  change. Use the section names from `changelogs/config.yaml`
  (`minor_changes`, `breaking_changes`, `bugfixes`, ...); use
  `release_summary` only for release-level prose.
- Run `just changelog-lint` before committing.
- At release time, run `just changelog-release X.Y.Z`, then
  `just changelog-generate`, and commit `changelogs/changelog.yml`,
  `CHANGELOG.rst`, and the retained fragments. `keep_fragments` is enabled, so
  the released fragments stay in the tree for audit; antsibull-changelog
  records them and does not reuse them for the next release.
- The pre-Galaxy 0.1.0-0.3.1 history remains in `CHANGELOG-LEGACY.md`; the
  generated changelog starts at 0.4.0.

## Documentation

The Sphinx site is generated from role argument specs and plugin documentation;
it is not a second source of truth.

- Role argument specs live in `roles/<role>/meta/argument_specs.yml` and
  generate the canonical variable reference; role READMEs keep purpose,
  deployed artifacts, and examples.
- Role reference pages and plugin pages are generated by `antsibull-docs`.
  Do not edit the generated `*_role.rst`, `*_module.rst`, or `*_lookup.rst`
  pages by hand.
- Module documentation comes from the `DOCUMENTATION`, `EXAMPLES`, and
  `RETURN` blocks in `plugins/modules/`.
- Hand-written guides live in `docs/docsite/rst/`.

When adding a role:

1. Add `roles/<role>/meta/argument_specs.yml`.
2. Add `roles/<role>/README.md` for narrative and deployed artifacts.
3. Run `just docs-lint` and `just docs-build`.

Preview the site locally with:

```shell
just docs-serve
```

`just clean` removes the generated `docs/docsite/_build/` directory.

## Releases

Publish `ak1ra_lab.general` before sibling releases that require its new
version. Each sibling declares its minimum compatible version in `galaxy.yml`.

Per release:

1. Update `version` in `galaxy.yml` and run
   `just changelog-release X.Y.Z` plus `just changelog-generate`.
2. Run the full local gate: `just all`, the supported `ansible-test
   sanity`/unit environments, the release-scope Molecule scenarios, and
   `just docs-build`.
3. Build and inspect the artifact:
   `just build`, verify `meta/runtime.yml` is in the tarball, and run
   `galaxy-importer`.
4. Commit the release and tag it `vX.Y.Z`. The tag must match `galaxy.yml`.
5. Publish a GitHub release from that tag. The `Release` workflow runs in the
   protected `release` environment, builds the collection, verifies the tag,
   runs `galaxy-importer`, and publishes with `ANSIBLE_GALAXY_API_KEY`.
   Do not publish from a local shell or a non-tag commit.

The Galaxy API key is stored only as an environment secret on the protected
`release` environment. The workflow does not push tags or create releases.
