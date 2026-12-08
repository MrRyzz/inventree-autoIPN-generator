<img src="assets/icon.svg" width="64" height="64" alt="">

# AutoIPN Generator for InvenTree

Give each part category a prefix. When a new part is saved, it gets an IPN like `RES-0042`, without anyone typing it in.

- The IPN is written in the same save as the part, so no background worker is needed. CSV imports get IPNs too.
- Subcategories use their parent's prefix unless they have their own.
- An IPN someone typed in by hand is left alone.
- If there is no free IPN left, you get an error that says so. The plugin never makes a duplicate.

<!-- Screenshot: settings page -->

## Install

Built and tested with InvenTree 1.7.5.

1. In InvenTree, go to *Admin Center → Plugins → Install plugin* and enter `inventree-autoipn-generator`. You can also add the package name to `plugins.txt`.
2. Activate **AutoIPN Generator** in the plugin list.
3. Under *System Settings → Plugin Settings*, turn on **Enable interface integration** and **Enable URL integration**, then restart the server. The settings page, the category panel and bulk assign need both. Assigning IPNs on save works without them.

## Pattern language

A pattern is plain text with a few tokens:

| Token | Becomes |
| --- | --- |
| `{prefix}` | The category prefix. Subcategories without one use the nearest parent's. |
| `{seq:N}` | The next number in sequence, N digits, zero padded. |
| `{rand:N}` | A random N-digit number that no other part uses. |

Anything else is copied as is. Every pattern needs a `{seq:N}` or a `{rand:N}`, so that no two parts get the same IPN.

| Pattern | Category prefix | Example IPN |
| --- | --- | --- |
| `{prefix}-{seq:4}` (default) | `RES` | `RES-0001`, `RES-0002`, … |
| `{prefix}-{rand:4}` | `CAP` | `CAP-8153` |
| `{prefix}{seq:6}` | `MEC` | `MEC000017` |
| `PRT-{seq:5}` | none needed | `PRT-00031` |

The next `{seq}` number is one more than the highest IPN that already matches the pattern. If you delete a part, its number can leave a gap. A number is never given twice.

## Where to find it

- **Settings page** (*Admin Center → Plugins → AutoIPN Generator*): the default pattern with a live preview, and a table of every category with its prefix, pattern and next IPN. Click a prefix or pattern to edit it.
  - **Suggest prefixes** fills in three-letter prefixes for categories without one. Nothing is saved until you apply them, and prefixes already in use are marked.
  - **Import / Export** reads and writes the prefix table as JSON: `{"Electronics|Resistors": "RES"}`.
  - **Assign missing IPNs** lists how many parts in each category have no IPN, and assigns them when you confirm.
- **Category page, IPN tab**: the prefix and pattern of that one category, plus a button to fill in its missing IPNs.
- **Part page, IPN tab**: shows up only for parts without an IPN, and says why they don't have one.

## Settings

| Setting | Default | |
| --- | --- | --- |
| Default pattern | `{prefix}-{seq:4}` | Used by every category without its own pattern. |
| Sequence scope | Per prefix | `{seq}` counts separately for each prefix, or with *Global*, once across all parts. |
| Category without a prefix | Leave IPN empty and warn | Or use the fallback pattern below. |
| Fallback pattern | `PRT-{seq:5}` | A pattern without `{prefix}`. |

Prefixes and custom patterns are stored in each category's metadata under the `autoipn` key, so they stay put when a category is renamed or moved.

## Development

```bash
cd dev && cp .env.example .env && docker compose up -d   # empty InvenTree on http://localhost:8090 (admin / inventree)
cd ../frontend && npm install && npm run build           # builds into inventree_autoipn/static
docker exec autoipn-dev-inventree-server-1 sh -c "cd src/backend/InvenTree && python manage.py collectplugins"
```

The plugin folder is mounted into the dev container. Activate the plugin and the two integration settings once, then restart the container.

```bash
pip install pytest && pytest                             # pattern engine, no InvenTree needed
AUTOIPN_E2E_URL=http://localhost:8090 AUTOIPN_E2E_TOKEN=<token> pytest tests/e2e
```

`python dev/seed_demo.py http://localhost:8090 <token>` adds a small category tree to play with. Only run it, and the e2e tests, against the dev stack: they create data.

## License

MIT
