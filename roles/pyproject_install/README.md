# pyproject_install

> Role documentation generated from [`meta/argument_specs.yml`](meta/argument_specs.yml)
> is the canonical variable reference. This README covers purpose, deployed
> artifacts, and operational notes.

Install or remove a Python package in a target virtual environment.

The role supports three sources:

- `local`: build a wheel on `localhost` with `uv build --wheel`, copy it to the
  target host, and install it with `pip`
- `pypi`: install from the public PyPI index (default)
- `testpypi`: install from TestPyPI with PyPI as an extra index

## Example Playbook

```yaml
- name: Install a Python CLI into an isolated virtual environment
  hosts: app_hosts
  become: true
  roles:
    - role: ak1ra_lab.general.pyproject_install
      vars:
        pyproject_install_package_name: docutils
        pyproject_install_cli_executables:
          - rst2html
          - rst2html5
```

This makes `rst2html` and `rst2html5` available via `/usr/local/bin`. Use the
same option for TestPyPI or local wheels that install command-line entry points.
The role checks all requested executables and destination paths before creating
links. Run the role with privileges that can write to `/usr/local/bin`; the
example uses `become: true`.

On `present`, `pyproject_install_cli_executables` is the source of truth. Links
recorded in the manifest but no longer listed are removed, including links whose
targets are already broken. An empty list removes all managed links but keeps
the virtual environment. A destination that points elsewhere is never replaced
and fails the run when it collides with a requested name.

To remove the managed links, the virtual environment, and the manifest:

```yaml
- name: Remove the Python CLI
  hosts: app_hosts
  become: true
  roles:
    - role: ak1ra_lab.general.pyproject_install
      vars:
        pyproject_install_state: absent
        pyproject_install_package_name: docutils
```

Pass the same `pyproject_install_venv_dir` that was used for installation when
it was customized.

## Requirements

`uv` must be available on the controller when using the `local` source. The
target needs a Python interpreter with `venv` support; the role installs the
distro packages needed by `ansible.builtin.pip` before creating the environment.

## Package index mirror and proxy

Target hosts that cannot reach PyPI reliably can use a mirror, and the pip
tasks can export a proxy for the managed host:

```yaml
- role: ak1ra_lab.general.pyproject_install
  vars:
    pyproject_install_source: pypi
    pyproject_install_package_name: example-cli
    pyproject_install_pip_index_url: https://pypi.tuna.tsinghua.edu.cn/simple
    pyproject_install_pip_extra_index_urls:
      - https://pypi.org/simple
    pyproject_install_pip_proxy: http://proxy.example:3128
    pyproject_install_pip_no_proxy: localhost,127.0.0.1,.internal
```

`pyproject_install_pip_index_url` replaces the default index for `pypi` and is
added as an extra index for `testpypi`, which keeps TestPyPI as its primary
index. `pyproject_install_pip_proxy` is exported as `http_proxy` and
`https_proxy` to the pip tasks on the managed host; empty values leave the
environment unchanged. Local wheel installs use the same index settings to
resolve their dependencies.

## Variables

Specify extras directly in `pyproject_install_package_name`, for example
`requests[socks]>=2,<3` for PyPI or `requests[socks]` for a local wheel. Both
use `/var/lib/requests/venv` by default.

The canonical variable reference is generated from `meta/argument_specs.yml` in
the collection documentation.

## Notes

- The virtual environment is created at `pyproject_install_venv_dir` (by
  default `/var/lib/<package>/venv`).
- A locally built wheel is copied to the target temporary directory and removed
  after installation. Local installs use force-reinstall so version bumps from
  a git rebase are not skipped.
- The role records managed links in
  `{{ pyproject_install_venv_dir | dirname }}/.pyproject_install.json`, outside
  the virtual environment. The manifest stores each link's `src` and `dest` and
  survives `pyproject_install_venv_force`. Keep that parent directory dedicated
  to this package because the manifest uses a fixed filename. Teardown
  fails if the manifest belongs to another virtual environment.
- Links are removed only while they still point to the source recorded in the
  manifest. A stale destination that was changed manually is left in place and
  dropped from the manifest; a changed destination that is still requested
  fails the conflict check.
- `pyproject_install_state: absent` removes the recorded links, the virtual
  environment, and the manifest. It does not remove the distro packages or the
  virtual environment parent directory.
- If the manifest is missing, `present` treats the role as having no
  previously managed links, so links for names not in the list are left alone.
  `absent` falls back to `pyproject_install_cli_executables`; with an empty
  list it removes only the virtual environment, so remove any remaining links
  manually.
- Changing the virtual environment's parent directory moves the manifest, so
  links recorded under the old parent are no longer found. Keep the parent
  stable or remove the old links manually.
- Changing only the virtual environment directory name within the same parent
  lets the role update the recorded links, but it does not remove the old
  virtual environment directory.
- `pyproject_install_venv_force` only applies to `state: present`.
- Check mode previews link changes; it does not create the virtual environment
  or its state directory.
