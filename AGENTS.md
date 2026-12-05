# AGENTS.md

## Project type

This repository is the `ak1ra_lab.general` Ansible collection: a library of
reusable roles and plugins, not a consumer or a playbook project. Operational
playbooks, inventories, and helper scripts live in the separate
`ansible-playbooks-services` repository; this collection ships no runnable
playbooks.

## Skills

Actively use the `developing-ansible` skill for Ansible work; load it before
writing or reviewing playbooks, roles, plugins, inventory, Molecule, or
collection metadata.

Prefer a user-level installation of the skill. Agents that do not have it
installed may bootstrap from
`https://raw.githubusercontent.com/ak1ra-komj/agents-skills/refs/heads/master/skills/developing-ansible/SKILL.md`;
the URL is a fallback, not the normal workflow.

## Layout

- Roles: `apt_repository`, `debian_base`, `docker`, `go_build`, and
  `pyproject_install` under `roles/`.
- Modules: `github_releases_info`, `cpu_info`, `apt_keyring`, `apt_conf`,
  `apt_preference`, and `apt_unattended_upgrades`, with shared logic in
  `plugins/module_utils/`; lookup plugins are `random_*` under `plugins/lookup/`.
- Unit tests live in `tests/unit/`; Molecule scenarios are flat under
  `extensions/molecule/`; the Sphinx source is `docs/docsite/`.
- `apt_repository` is the only third-party APT repository role. Package
  installation and holds stay in consumer playbooks. Do not add playbooks or
  operational inventories here.

## YAML and documentation

Use `.yml` for Ansible and repository YAML files. Unavoidable exceptions:

- `galaxy.yml` already uses `.yml`.
- `changelogs/config.yaml` is hardcoded by antsibull-changelog.
- `.pre-commit-config.yaml` stays `.yaml` because pre-commit 4.7 discovers only
  that name.
- Generated or upstream filenames such as `*.proxies.yaml`, `host_vars/*.yaml`,
  `50-cloud-init.yaml`, netplan files, and downloaded manifests keep their
  existing names.

`roles/<role>/meta/argument_specs.yml` is the canonical role variable
reference. Generated role docs come from argument specs; role READMEs are
concise narrative (purpose, requirements, artifacts, examples, teardown) and
must not duplicate variable tables. Module docs come from the plugin
`DOCUMENTATION`, `EXAMPLES`, and `RETURN` blocks. Never edit generated
`*_role.rst`, `*_module.rst`, or `*_lookup.rst` pages by hand.

## Tooling and validation

- Use **uv** and **just**; never `pip` or `poetry`. `just sync` installs the
  `dev` group.
- Python: **ruff** and **mypy** via `just fmt` (fix), `just lint` (check), and
  `just typecheck`.
  `ansible-test sanity` remains the authoritative gate.
- Ansible: `just ansible-lint` (production profile) and **tox-ansible**
  (`just tox <env>`, `just unit-test`).
- Molecule: `just molecule-test`, `just molecule-test-one <scenario>`, or
  `just molecule-syntax`. The recipes install the working tree and test
  collections first, then Molecule refreshes its own copy.
- Docs and changelog: `just docs-lint`, `just docs-build`, and
  `just changelog-lint`, using antsibull-docs/antsibull-changelog.
  `CHANGELOG.rst` is generated and must not be edited by hand.
- Runtime collection dependencies belong in `galaxy.yml`; installing the
  working tree (`.`) resolves them. The root `requirements.yml` is only the
  ansible-builder execution-environment list, and `tests/requirements.yml`
  holds only the test-only collections.
- `just collections-install` installs the released collection from Galaxy for
  a consumer-style check. `just collections-install-local` installs the
  working tree and `tests/requirements.yml`; mypy and the docs recipes depend
  on it. The modules import themselves through the installed collection
  namespace.
- Local lint and Molecule use the working tree too: ansible-compat installs it
  and its `galaxy.yml` dependencies, and Molecule's dependency action installs
  `tests/requirements.yml`. Tox-ansible/ADE resolves the published Galaxy
  dependencies in its isolated environments.

## Workflow and safety

- Run `just all` plus the relevant Molecule scenarios before commit.
- Preserve public behavior unless the task explicitly changes it; keep changes
  consistent with the existing layout and naming.
- Do not add unpublished-dependency workarounds to CI, tests, docs, or release.
- Do not edit installed copies under `.ansible/`, `.tox/`, or `.venv/`.
- Follow the release procedure in `CONTRIBUTING.md`. Tags `vX.Y.Z` match
  `galaxy.yml`. Build and run `galaxy-importer`, then publish via the protected
  `Release` workflow only.
