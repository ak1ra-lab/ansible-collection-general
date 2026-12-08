# pyproject_install

> Role documentation generated from [`meta/argument_specs.yml`](meta/argument_specs.yml)
> is the canonical variable reference. This README covers purpose, deployed
> artifacts, and operational notes.

Install or remove a Python package in a target virtual environment.

The role supports three sources:

- `local`: build a wheel on `localhost` with `uv build --wheel`, copy it to the
  target host, and install it with `pip`
- `pypi`: install from the public PyPI index
- `testpypi`: install from TestPyPI with PyPI as an extra index

## Example Playbook

```yaml
- name: Install a Python CLI into an isolated virtual environment
  hosts: app_hosts
  become: true
  roles:
    - role: ak1ra_lab.general.pyproject_install
      vars:
        pyproject_install_source: pypi
        pyproject_install_package_name: example-cli
        pyproject_install_venv_dir: /var/lib/example-cli/venv
```

## Teardown

Set **pyproject_install_state** to **absent** and pass the same package name
and virtual environment path used for installation. The role removes the
virtual environment and leaves its parent directory and distro packages in
place.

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

The canonical variable reference is generated from `meta/argument_specs.yml` in
the collection documentation.

## Notes

- The virtual environment is created at `pyproject_install_venv_dir` (by
  default `/var/lib/<package>/venv`).
- A locally built wheel is copied to the target temporary directory and removed
  after installation. Local installs use force-reinstall so version bumps from
  a git rebase are not skipped.
