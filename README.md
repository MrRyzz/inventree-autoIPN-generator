<img src="assets/icon.svg" width="64" height="64" alt="">

# AutoIPN Generator for InvenTree

Give each part category a prefix. When a new part is saved, it gets an IPN like `RES-0042`, without anyone typing it in.

- The IPN is written in the same save as the part, so no background worker is needed. CSV imports get IPNs too.
- Subcategories use their parent's prefix unless they have their own.
- An IPN someone typed in by hand is left alone.
- If there is no free IPN left, you get an error that says so. The plugin never makes a duplicate.

![Settings page](docs/images/settings-page.png)

**Contents:** [Install](#install) · [Getting started](#getting-started) · [Patterns](#patterns) · [Where to find things](#where-to-find-things) · [Settings](#settings) · [Troubleshooting](#troubleshooting) · [Development](#development)

## Install

Built and tested with InvenTree 1.7.0 and 1.7.5. You need an admin (superuser) account on your InvenTree.

### 1. Install the package

Pick one of these.

**From the InvenTree web interface (easiest)**

1. Go to *Admin Center → Plugins* and click **Install Plugin**.
2. Enter `inventree-autoipn-generator` as the *Package Name*, tick *Confirm plugin installation* and submit.
3. Restart InvenTree when it asks you to.

![Install plugin dialog](docs/images/install-plugin.png)

> If your server sets `INVENTREE_PLUGIN_NOINSTALL`, installing from the web interface is turned off. Use one of the other two options then.

**With `plugins.txt` (Docker installs)**

Add this line to `plugins.txt` in your InvenTree data folder (in the official Docker setup: `inventree-data/plugins.txt`), then restart the containers:

```text
inventree-autoipn-generator
```

InvenTree installs everything listed in that file when it starts.

**With pip (bare metal installs)**

In the Python environment InvenTree runs in:

```bash
pip install inventree-autoipn-generator
```

Then restart the InvenTree server and worker.

**Without PyPI.** Every [release](https://github.com/MrRyzz/inventree-autoIPN-generator/releases) also has the built `.whl` file attached. Paste its link into the *Source URL* field of the install dialog, or use it with `pip install <link>`. Installing straight from the git repository does not work, because the web interface is only built during a release.

### 2. Activate the plugin

In *Admin Center → Plugins*, find **AutoIPN Generator** and switch it on.

![Plugin list](docs/images/plugin-list.png)

### 3. Turn on plugin integration

Go to *System Settings → Plugin Settings*. Turn on **Enable URL integration** and **Enable interface integration**, then restart InvenTree.

![Plugin integration settings](docs/images/plugin-integration-settings.png)

Without these two settings, IPNs are still assigned when parts are saved. The settings page, the category tab and bulk assign need them.

## Getting started

**1. Open the plugin settings.** *Admin Center → Plugins → AutoIPN Generator*, then open the **Plugin Configuration** section.

**2. Choose the default pattern.** Pick what the IPN starts with, the separator, and whether the number is *Sequential* (`RES-0001`, `RES-0002`, …) or *Random* (`RES-3253`), and how many digits it has. The preview shows what you will get. Changes are saved on their own.

![Choosing a random pattern](docs/images/pattern-random.png)

**3. Give your categories a prefix.** In the category table, click a prefix box and type, for example `RES` for resistors. Subcategories without their own prefix use their parent's, marked *inherited*. There are two shortcuts:

- **Suggest prefixes** proposes three letters from each category name. Nothing is saved until you click *Apply suggestions*. Prefixes that are already taken are marked *conflict*; change them or leave them out.
- **Import** reads a JSON file such as `{"Electronics|Resistors": "RES"}`. **Export** writes the current table in the same format. Category names are matched ignoring case and may contain `/`. Before anything is saved, you see which paths match no category, and which prefixes would end up on two categories; those are left out.

![Suggested prefixes](docs/images/suggest-prefixes.png)

**4. Create a part.** Add a part to a category with a prefix and leave the IPN field empty. When you save, the IPN is filled in.

![New part with an IPN](docs/images/new-part.png)

**5. Fill in parts you already have.** Click **Assign missing IPNs**. You first see how many parts in each category have no IPN and what they would get. Nothing changes until you confirm. Categories without a prefix are skipped.

![Assign missing IPNs](docs/images/bulk-assign.png)

## Patterns

The choices on the settings page cover the usual cases. For anything else, click **Edit as text** and write the pattern yourself:

| Token | Becomes |
| --- | --- |
| `{prefix}` | The category prefix. Subcategories without one use the nearest parent's. |
| `{seq:N}` | The next number in sequence, N digits, zero padded. |
| `{rand:N}` | A random N-digit number that no other part uses. |

Anything else is copied as is. Every pattern needs a `{seq:N}` or a `{rand:N}`, so that no two parts get the same IPN. The default pattern counts up; for random numbers, use `{prefix}-{rand:4}`.

| Pattern | Category prefix | Example IPN |
| --- | --- | --- |
| `{prefix}-{seq:4}` (default) | `RES` | `RES-0001`, `RES-0002`, … |
| `{prefix}-{rand:4}` | `CAP` | `CAP-8153` |
| `{prefix}{seq:6}` | `MEC` | `MEC000017` |
| `PRT-{seq:5}` | none needed | `PRT-00031` |

The next `{seq}` number is one more than the highest IPN that already matches the pattern. If you delete a part, its number can leave a gap. A number is never given twice.

A category can have its own pattern: click the pencil in the *Pattern* column, or use the category's IPN tab. Its subcategories follow it.

## Where to find things

- **Settings page** (*Admin Center → Plugins → AutoIPN Generator → Plugin Configuration*): default pattern, every category's prefix and pattern, suggest, import, export and bulk assign.
- **Category page, IPN tab**: prefix and pattern for that one category, and a button to fill in its missing IPNs.

  ![Category IPN tab](docs/images/category-tab.png)

- **Part page, IPN tab**: only shows up on parts without an IPN, and says why they don't have one. If the category has no prefix, it says so:

  ![Part in a category without a prefix](docs/images/part-warning.png)

  If the part was saved before its category got a prefix, one click gives it an IPN:

  ![Part saved before its category had a prefix](docs/images/part-ready.png)

## Settings

| Setting | Default | |
| --- | --- | --- |
| Default pattern | `{prefix}-{seq:4}` | Used by every category without its own pattern. |
| Sequence scope | Per prefix | `{seq}` counts separately for each prefix, or with *Global*, once across all parts. |
| Category without a prefix | Leave IPN empty and warn | Or use the fallback pattern below. |
| Fallback pattern | `PRT-{seq:5}` | A pattern without `{prefix}`. |

InvenTree also lists these four in its own *Plugin Settings* section of the plugin page. Both places change the same values.

Prefixes and custom patterns are stored in each category's metadata under the `autoipn` key, so they stay when a category is renamed or moved.

## Troubleshooting

**The settings page is empty or says some features are off.** Turn on *Enable URL integration* and *Enable interface integration* (Install, step 3) and restart InvenTree.

**A part has no IPN.** Open the part's IPN tab to see why. Either its category and every parent above it have no prefix (set one), or the part was saved before the prefix existed (click *Assign IPN* there, or use *Assign missing IPNs* for many parts at once).

**"Pattern … has no free IPN left".** Every number the pattern can make is taken for that prefix. Add a digit to the pattern.

**"… does not match the PART_IPN_REGEX setting".** InvenTree's *IPN Regex* setting (*System Settings → Parts*) only allows IPNs that match it, and the pattern makes ones that don't. The part is not saved. Change the pattern or the setting; the settings page warns you about this as soon as the preview doesn't match.

**Removing the plugin.** Deactivate or uninstall it from *Admin Center → Plugins*. IPNs already given stay as they are.

## Development

```bash
cd dev && cp .env.example .env && docker compose up -d   # empty InvenTree on http://localhost:8090 (admin / inventree)
cd ../frontend && npm install && npm run build           # builds into inventree_autoipn/static
docker exec autoipn-dev-inventree-server-1 invoke static   # first run, and after each frontend build
```

The plugin folder is mounted into the dev container. Activate the plugin and the two integration settings once, then restart the container.

```bash
pip install pytest && pytest                             # pattern engine, no InvenTree needed
AUTOIPN_E2E_URL=http://localhost:8090 AUTOIPN_E2E_TOKEN=<token> pytest tests/e2e
```

`python dev/seed_demo.py http://localhost:8090 <token>` adds a small category tree to play with. Only run it, and the e2e tests, against the dev stack: they create data.

Releases: see [RELEASING.md](RELEASING.md).

## License

MIT
