# Releasing

How a new version gets to GitHub and PyPI. Users then install it by name from InvenTree.

## One-time setup

1. **Make the repository public** on GitHub (*Settings → General → Danger Zone → Change visibility*).
2. **PyPI account**: sign in at <https://pypi.org> and turn on two-factor authentication.
3. **Trusted publisher** (lets GitHub upload without a stored token): on PyPI go to *Your projects → Publishing → Add a new pending publisher* and enter
   - PyPI project name: `inventree-autoipn-generator`
   - Owner: `MrRyzz`
   - Repository: `inventree-autoIPN-generator`
   - Workflow: `release.yaml`
   - Environment: `pypi`
4. On GitHub, create the environment: *Settings → Environments → New environment* → `pypi`.

## Each release

1. Set the version in `inventree_autoipn/__init__.py` (`PLUGIN_VERSION = "0.1.0"`), commit, push.
2. Make sure CI is green on `main`.
3. On GitHub: *Releases → Draft a new release* → tag `v0.1.0` (the same version with a `v`) → write what changed → *Publish release*.
4. The **Release** workflow tests, builds the frontend into the package, uploads it to PyPI and attaches the wheel to the GitHub release. It stops if the tag and the version do not match.
5. Check <https://pypi.org/project/inventree-autoipn-generator/>, then install it once on a test InvenTree from *Admin Center → Plugins → Install Plugin*.

## Listing on the InvenTree plugin page (optional)

InvenTree lists community plugins at <https://inventree.org/plugins>. The list lives in the [`inventree/inventree-website`](https://github.com/inventree/inventree-website) repository (see "Adding a plugin to the list" in its README):

1. Fork the repository and create a branch, e.g. `plugin/inventree-autoipn-generator`.
2. Copy `templates/plugin.md` to `docs/plugins/inventree-autoipn-generator.md` and fill it in.
3. First contribution only: copy `templates/publisher.yml` to `publishers/MrRyzz.yml` and fill it in.
4. Open a pull request titled `[REPO] Add plugin inventree-autoipn-generator`. The list is moderated.
