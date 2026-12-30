# Plant card

The integration ships a dashboard card that shows the plant like the ETA touch display: storage, boiler, buffer, heating circuits, fresh water module and pool with live values and animated pipes. No extra installation is needed; the card is loaded automatically.

![Plant card: pellet boiler with storage, buffer, heating circuit and fresh water module](images/plant-card-pellets.png)

- **Add it:** edit a dashboard, add a card and pick **ETA Plant**. A panel view gives the best result.
- **Sidebar:** alternatively, show the card as its own sidebar entry, no dashboard needed: `Configure` → **ETA in the sidebar** → *Plant card*. On by default. Admins change name, language and icons there via the gear and the entities via the list button.
- **Detection:** the plant layout is detected automatically from the selected values. If a value is missing on the card, select the matching value in the [entity editor](getting-started/entity-editor.md), or accept the repair **Select recommended values**.
- **Assign values manually:** if a value is still missing or wrong, pick the right entity per value in the card settings (from a list or by pasting the entity ID), rename, hide or add plant parts. **Reset everything** returns to the automatic detection.
- **Live values:** values shown on the card are read every 10 seconds (see [faster updates](getting-started/options.md#faster-updates)).
- **Ash box:** fill level as a bar above the boiler (orange from 80 %, red from 100 % when ETA asks to empty it) and in the control tab with the expected emptying date.
- **Suction probes:** a pellet store with a changeover unit (3, 4 or 8 probes) is drawn with its probes, the active one yellow and locked ones red, as on the ETAtouch. The values *Umschalteinheit*, *Typ der Umschalteinheit* and *Position 1*, *Position 2*, … must be selected in the entity editor; they are part of the recommended values.
- **Heating rod:** an electric heating rod in the buffer (e.g. for PV surplus) can be added in the card settings as plant part **Heating rod**, also with values of other integrations (paste the entity ID). It shows in the control tab and glows while its power is above 0 W.
- **Card settings:** plant (if several are configured), name, language and an icon per block (e.g. the exact boiler model).

## Tabs

- **Plant:** the plant with live values.
- **Control:** switch the boiler and heating circuits on or off and select heat, setback or time program. **Charge now** charges a buffer or hot water tank once, without changing the charging times; on a buffer with a hot water zone, **Charge DHW** charges only this zone. This needs the corresponding switches (e.g. *On/Off button*) to be selected in the entity editor. In read-only mode the tab is called **Operation** and only shows the states.
- **Analytics** shows the energy signature, costs, consumption, boiler and deliveries. See [Analytics](analytics/index.md).

## User management

Admins can choose which tabs each Home Assistant account sees, including their own. Open **User management** with the people icon in the ETA sidebar panel or go to **Settings → Devices & Services → ETA Heating → Configure → User management**. Each plant has its own settings. Saving updates all open cards for that plant on dashboards and in the sidebar.

| Tab | Admins by default | Other users by default |
| --- | --- | --- |
| Plant | Always visible | Always visible |
| Control/Operation | Visible | Hidden |
| Analytics | Visible | Visible |

Select the users who should see each tab. Control appears when the plant has relevant equipment. Hiding the active tab returns the user to Plant. If Plant is the only visible tab, the tab bar is hidden.

The reset button next to a user in the sidebar dialog restores their role defaults. Custom choices follow the account through name and role changes. Resetting the card layout keeps these choices.

On upgrade, the previous **Analytics on the plant card** setting applies to all existing users, including admins. New accounts start with Analytics visible.

These settings only affect the card. Home Assistant permissions govern access to entities, actions and APIs. Analytics sensors keep updating even when the tab is hidden.

## On a phone or tablet

Held upright, the card lists the plant parts below each other instead of drawing them, in the same order and with the same pictures. The line on the left lights up where heat is flowing. Control and analytics are adapted to the narrow screen as well. Slide a finger across a chart to go through its values. A tablet held upright shows the same view with two tiles side by side. In landscape and on larger screens the drawing is shown; the card switches by itself.

## Heating and charging times

The time bar of a heating circuit, hot water tank or fresh water module shows the time slots of today, with the target temperature in the slots and the setback temperature between them, if available. Click it to edit the three time slots per day, for one day, Mon–Fri, Sat–Sun or all days. If the slots have a target temperature, the setback temperature outside of them can be set as well. Needs the time slots selected as writable values; otherwise they are read only.

| Heating times | Card settings |
| --- | --- |
| ![Editing the heating times of a heating circuit](images/plant-card-times.png) | ![Card settings: name, language, icons and manually assigned values](images/plant-card-settings.png) |

## Report a problem

If the plant is not shown correctly, press **Upload Plant Data** on the ETA device (see [plant data upload](plant-data-upload.md)), then use **Open GitHub issue** in the card settings. It opens the issue form with your instance UUID filled in; add a screenshot. The plant data stays encrypted with the maintainers, nothing of it goes into the public issue.
