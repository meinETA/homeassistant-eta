# Entity editor

The entity editor shows the menu tree of the ETA terminal with a search, so you can tick single values or whole groups. Open it (administrators only) with the list button next to the gear in the plant card of the sidebar, or as its own sidebar entry when the plant card is switched off. Both are set under `Configure` → **ETA in the sidebar** and on by default.

![Entity editor: menu tree of the terminal with search, presets and filters](../images/entity-editor.png)

- **Recommended** selects every value the plant card and the analytics use. When values of this set are not selected, the repair **Select recommended values** offers to add them with one click (Settings → Repairs). Declined values are not offered again; new ones after an update are.
- Old sensor values in the tree are refreshed in the background when the editor is opened.
- Selected values start recording history from then on; the [analytics](../analytics/index.md) need some of it.
- **Read-only mode** can be enabled in the top right corner. Enabling it removes all selected writable values and turn all switches into binary sensors.
- If a value has multiple variants, like the `Vorlauf Max` in the picture, the desired variant can be selected on the right side of the value. Enabling such a value via the checkbox will select all available variants.

## Updating the list of values

If the values on the ETA unit change (e.g. new hardware is added), search the terminal again: press **Rediscover** at the bottom of the entity editor. The search runs in the background and takes a few minutes; the footer shows its progress, and the editor stays locked meanwhile, but can be closed; the search continues in the background. When it is finished, a notification shows the result. Afterwards the integration reloads and the editor shows the result:

- New values are added to the editor but not selected; tick the ones you want and save.
- Values the terminal no longer offers are removed. Their entities stay in Home Assistant as *unavailable* until you delete them under Settings → Entities.
- Values the terminal just does not report at the moment (e.g. the requested power of a buffer that is not charging) are kept, and stay selected if they were.
- A selected value that moved to another category (e.g. from sensor to switch) stays selected in its new category.
