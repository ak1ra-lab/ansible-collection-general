===========================================
ak1ra\_lab.general Collection Release Notes
===========================================

.. contents:: Topics

v0.6.0
======

Release Summary
---------------

This release expands ``pyproject_install`` with PyPI as the default source,
direct URL installs, ``state: absent`` teardown, CLI symlink management via
the new ``pyproject_install_cli_links`` module, and pip index/proxy
configuration. It also stops ``debian_base`` from installing
``qemu-guest-agent`` inside containers on QEMU/KVM hosts and aligns the
local ``just`` tooling recipes.

Minor Changes
-------------

- Add ``pyproject_install_cli_executables`` to the ``pyproject_install`` role and add the ``pyproject_install_cli_links`` module. The role synchronizes console-script links in ``/usr/local/bin`` and records ownership in a manifest for later teardown.
- Add ``pyproject_install_pip_index_url``, ``pyproject_install_pip_extra_index_urls``, ``pyproject_install_pip_proxy``, and ``pyproject_install_pip_no_proxy`` to ``pyproject_install``. The role passes the configured package indexes to pip for both PyPI and local wheel installs, and exports the proxy settings to the pip tasks on the managed host.
- Add ``pyproject_install_state`` to the ``pyproject_install`` role so callers can remove the managed virtual environment.
- Add ``url`` to ``pyproject_install_source`` along with ``pyproject_install_url``, ``pyproject_install_additional_packages``, and ``pyproject_install_no_deps`` in ``pyproject_install``. Direct archive and wheel URLs stay idempotent by checking PEP 610 ``direct_url.json`` metadata, and additional packages are installed with normal dependency resolution before the primary package.
- Renamed the ``just ansible-collection-install`` recipe to ``just collections-install`` to match the playbook project.
- The ``just collections-install`` recipe now installs the released collection from Galaxy for a consumer-style check, while ``just collections-install-local`` installs the working tree and the test-only collections.
- The ``just lint`` recipe is now a read-only ruff check; use ``just fmt`` to apply fixes and formatting.
- The ``just typecheck``, ``just docs-lint``, ``just docs-build``, ``just ansible-lint``, and ``just molecule-*`` recipes use the local collection installed by ``just collections-install-local``.

Breaking Changes / Porting Guide
--------------------------------

- Remove ``pyproject_install_package_extras`` in favor of PEP 508 extras inline in ``pyproject_install_package_name`` (for example, ``requests[socks]``).
- The default ``pyproject_install_venv_dir`` path now uses the bare distribution name; set ``pyproject_install_venv_dir`` explicitly to reuse a previous version-qualified path.
- ``pyproject_install`` now defaults ``pyproject_install_source`` to ``pypi``; set ``pyproject_install_source: local`` to build a wheel on the controller.

Bugfixes
--------

- Keep ``debian_base`` from installing ``qemu-guest-agent`` inside containers that run on a QEMU/KVM host. Such containers report the host's virtualization technology, so the role installed the package and then failed to start ``qemu-guest-agent.service`` because the virtio port device is missing. The role now treats any host Ansible detects as a container as a non-QEMU/KVM host.

New Modules
-----------

- ak1ra_lab.general.pyproject_install_cli_links - Synchronize console\-script links for a virtual environment.

v0.5.0
======

Release Summary
---------------

This release adds a repository-only APT role and four APT configuration
modules, extends the Docker role to Ubuntu, and fixes issues in the build
roles and plugins. The porting guide covers the removal of ``apt_install``
and changes to existing role and lookup interfaces.

Minor Changes
-------------

- Add ``debian_base_apt_http_proxy`` and ``debian_base_apt_https_proxy`` to ``debian_base``. The role renders its APT proxy and force-IPv4 drop-ins with ``apt_conf`` before the first APT network operation and uses ``apt_preference`` and ``apt_unattended_upgrades`` for its policy files.
- Add ``docker_apt_pinning_priority`` and ``docker_daemon_options`` to ``docker``. The daemon options dictionary is merged over the role defaults so callers can add or override individual ``daemon.json`` keys. The default log configuration now caps ``max-file`` at ``3``.
- Add ``docker_manage_service`` for image builds and setups that manage ``docker.service`` separately.
- Add the ``apt_repository`` role for managing one third-party APT repository with a DEB822 source, an isolated keyring, optional pinning, and unattended-upgrades policy. Keyrings can come from a URL, inline data, or a member extracted from a keyring package. Keyring downloads support proxy, ``no_proxy``, timeout, and retry settings. The role installs ``python3-debian`` from the base repositories and supports Debian 12/13 and Ubuntu 22.04 and later.
- Change ``docker`` to manage its repository through ``apt_repository`` and install or hold the Docker packages itself. Add keyring checksum, force, and download proxy settings, plus optional Docker daemon proxy configuration in ``daemon.json``.
- Documentation linting now passes ``docs/docsite/antsibull-docs.cfg`` to antsibull-docs, which disables the default ``~/antsibull.log`` file emitter while keeping warnings on stderr.
- Extend ``docker`` to Ubuntu 22.04 and later. The Docker repository path is derived from the target distribution.
- The CI, docs, release and Dependabot workflows, the ``just`` recipes, pre-commit hooks, and the editor/YAML formatter scaffolding are aligned with the sibling ``certificate`` and ``network`` collections.

Breaking Changes / Porting Guide
--------------------------------

- Pass only documented keyword arguments to the ``random_*`` lookups. ``random_password`` and ``random_base64_key`` require an integer or an integer string for ``length`` and ``bytes``, respectively.
- Read the resolved checkout and working directory from ``go_build_resolved_repo_dir`` and ``go_build_resolved_chdir``. The ``go_build_repo_dir`` and ``go_build_chdir`` variables now remain inputs across invocations.
- Replace ``ak1ra_lab.general.apt_install`` with ``ak1ra_lab.general.apt_repository``. Map the repository name, URIs, and keyring to ``apt_repository_name``, ``apt_repository_uris``, and ``apt_repository_keyring`` or ``apt_repository_signed_by``. Pinning and unattended-upgrades are opt-in. Move package installation and holds into the consumer playbook.
- The ``docker`` role no longer falls back from an empty pin release or unattended-upgrades origins pattern to the repository hostname. Set explicit Docker release metadata or disable the respective policy.
- The ``docker`` role no longer forces ``storage-driver=overlay2`` in the generated ``daemon.json``. Docker selects the default storage driver for the host, and callers can set ``docker_daemon_options.storage-driver`` explicitly.

Bugfixes
--------

- Count only processor entries in ``cpu_info`` when ``/proc/cpuinfo`` includes both processor entries and machine-wide metadata.
- Fix ``github_releases_info`` requests for release tags containing slashes, validate checksum algorithms and digest lengths, and return ``candidate_assets`` when asset selection fails.
- Handle missing packages and groups in Docker check mode and discover local group members through the system account database.
- Honor check mode and run controller build tasks without privilege escalation in ``go_build``.
- Install ``qemu-guest-agent`` only on QEMU/KVM guests. The ``debian_base`` role now removes the package on bare metal, in containers, and on other hypervisors.
- Keep ``debian_base`` sysctl changes in its own drop-in and clean up the drop-in when all role-managed sysctl features are disabled.
- Keep existing virtual environment parent directory permissions in ``pyproject_install``, detect the target Python interpreter from facts, and skip the local wheel build and transfer in check mode.
- Remove a stale ``debian_base`` unattended-upgrades backports drop-in when the backports repository stays enabled but unattended backports are disabled.

New Modules
-----------

- ak1ra_lab.general.apt_conf - Manage APT configuration drop\-in files.
- ak1ra_lab.general.apt_keyring - Manage an APT repository keyring file.
- ak1ra_lab.general.apt_preference - Manage APT preference and pinning records.
- ak1ra_lab.general.apt_unattended_upgrades - Manage unattended\-upgrades policy snippets.

v0.4.0
======

Release Summary
---------------

First Galaxy release of the reorganized collection. The certificate roles now
live in ``ak1ra_lab.certificate``, and the ``random_*`` lookups moved in from
``ak1ra_lab.network``. The collection is licensed GPL-3.0-or-later and
requires ansible-core >= 2.19.0.

The hand-maintained history for 0.1.0 through 0.3.1 is preserved in
``CHANGELOG-LEGACY.md``; the generated changelog starts with this release.

Minor Changes
-------------

- Added a protected release workflow that builds, imports and publishes the collection from the ``vX.Y.Z`` GitHub release tag matching ``galaxy.yml``.
- Added the tox-ansible matrix for ansible-core 2.19/2.20/2.21 and the weekly devel/milestone environments, plus mypy alongside ruff and ansible-lint.
- CI and the release workflow now run ``galaxy-importer`` against the tarball produced by the build step instead of rebuilding the collection, so the artifact that is tested is the artifact that is published.
- CI installs ansible-lint, antsibull-changelog and Molecule from the uv dependency groups and runs every Python tool through ``uv run``, matching the local just recipes.
- Flattened the Molecule scenarios, gave each scenario its own containers, and removed the shared lifecycle and ``MOLECULE_GLOB`` workflow.
- Migrated release notes to antsibull-changelog. ``CHANGELOG.rst`` is now the canonical changelog, generated from ``changelogs/fragments/``; the pre-Galaxy 0.1.0-0.3.1 history is kept in ``CHANGELOG-LEGACY.md``.
- Migrated the documentation site to Sphinx and antsibull-docs. Role reference pages are generated from ``meta/argument_specs.yml`` and plugin reference pages from the plugin documentation, replacing MkDocs.
- Moved the shared test-only collection requirements from ``tests/molecule/requirements.yml`` to ``tests/requirements.yml`` so ansible-lint and every tox-ansible test environment use the same file.
- Operational playbooks and helper scripts moved to the separate ``ansible-playbooks-infra`` repository. The collection is now a library of roles, modules and lookup plugins; runnable examples and inventory live in that repository.
- Prepared the collection for Galaxy with ``build_ignore``, a ``meta/runtime.yml`` minimum of ansible-core 2.19.0, controller-side ``requirements.txt``/``meta/execution-environment.yml`` metadata, and a build-import CI gate that checks the tarball and runs ``galaxy-importer``.
- Removed the hard-coded collection version, license and dependency assertions from CI. The release workflow already checks the release tag against ``galaxy.yml``, and ``galaxy-importer`` validates the metadata.
- The ``just ansible-collection-install`` recipe now also installs the shared test-only collections, and the lint and Molecule recipes keep Ansible data under the repository's ``.ansible/`` directory.
- The ``random_password``, ``random_base64_key`` and ``random_uuid`` lookup plugins and their unit tests moved here from ``ak1ra_lab.network``. Use the ``ak1ra_lab.general.random_*`` names.
- The build step now asserts that exactly one collection artifact exists and exposes its path to the importer, smoke test and publish steps.
- The collection, its roles and its Python sources are licensed under GPL-3.0-or-later. ``galaxy.yml`` and the role metadata now declare that license.

Breaking Changes / Porting Guide
--------------------------------

- The ``acme_dns``, ``acme_dns_register``, ``certbot`` and ``cert_manager`` roles, their Molecule scenarios, playbooks and documentation moved to the new ``ak1ra_lab.certificate`` collection. Use the ``ak1ra_lab.certificate.*`` FQCNs and add ``ak1ra_lab.certificate`` to the consumer requirements; the ``ak1ra_lab.general.*`` certificate FQCNs are no longer available.

Bugfixes
--------

- Excluded ``AGENTS.md``, ``importer_result.json`` and the generated ``dist`` directory from the Galaxy artifact.
- Removed the unused ``distlib`` development dependency. It is only required by the legacy ``manifest`` key in ``galaxy.yml``, which this collection does not use.
