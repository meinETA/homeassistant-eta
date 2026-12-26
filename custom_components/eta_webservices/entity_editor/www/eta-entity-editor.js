/*
 * <eta-entity-editor> - tree editor for choosing which ETA values become entities.
 *
 * Talks to the backend through hass.callWS and one subscription:
 *   {type: "eta_webservices/entity_tree", entry_id}
 *     -> {tree: [{name, uri, ep?: {kinds, ids: {kind: unique_id}, unit, value, binary?}, children?}],
 *         selection: {chosen_float_sensors: [...], chosen_switches: [...], chosen_text_sensors: [...],
 *                     chosen_writable_sensors: [...], chosen_pending_sensors: [...]},
 *         read_only: bool,
 *         recommended: [uri, ...],
 *         stale_count: int,          // stored values missing in the terminal menu -> red warning strip
 *         last_discovery: iso|null,  // end of the last entity discovery, null = unknown
 *         values_updated_at: iso|null, // time of the shown values, null = unknown
 *         rediscovering: bool,         // a rediscovery runs: the editor is locked until it is done
 *         revision: str}               // sent back on save
 *     errors: not_found, not_loaded, discovery_running, tree_unavailable
 *   hass.connection.subscribeMessage(cb, {type: "eta_webservices/entity_values/subscribe", entry_id})
 *     -> events {refreshing: true}                                  // values older than 30 min are fetched
 *               {refreshing: false, values: {uri: value}, updated_at} // new (or current) values
 *               {refreshing: false, error: true, updated_at}         // fetching failed, old values stay
 *               {rediscovery: "running", progress: 0..100}           // a rediscovery runs
 *               {rediscovery: "failed"}
 *               {rediscovery: "finished", added, removed, moved, unread} // sent once the integration is
 *                                                                    // loaded again: reload the tree
 *     The editor opens with the stored values and updates them in place; closing it unsubscribes.
 *   {type: "eta_webservices/entity_rediscover", entry_id} -> {}  // starts a rediscovery in the background
 *     errors: rediscovery_running, discovery_running, not_loaded
 *   {type: "eta_webservices/entity_selection/save", entry_id, selection: {chosen_*...}, read_only, revision}
 *     -> {changed: bool}   errors: rediscovery_running, selection_changed (changed since the tree was loaded)
 *
 * Served by the integration (entity_editor/websocket.py) and loaded by the plant sidebar panel
 * when an admin opens it. The mock in mock/entity_editor/ loads this same file.
 *
 * The selection is the plain set of chosen unique_ids, the same lists the config entry stores.
 * Tree nodes are only a way to find and bulk-select values. One menu value can offer several
 * entities (e.g. a sensor and a writable number entity); each one is chosen separately. The same
 * URI may appear several times in the menu; all occurrences share their state. Chosen ids that
 * are not part of the tree are sent back unchanged.
 *
 * Read-only mode removes all writable entities (chosen_writable_sensors) and hides their tags.
 * Switches stay selectable; the integration creates them as binary sensors then and refuses every
 * write to the terminal. Switches the terminal does not allow to write (ep.binary) are binary
 * sensors in any mode.
 *
 * The search matches the menu path as well as the displayed value and unit (e.g. "kg").
 *
 * Events: "editor-report" (the page opens the problem report), "editor-ready", "editor-closed" (cancel), "editor-saved" (detail: {selection, read_only, result}).
 */
(() => {
  const TEXTS = {
    en: {
      title: "Entities",
      intro: "Choose which ETA values become Home Assistant entities. Tick a group to select every value in it. For writable values, you can choose on the right-hand side whether to add the value as read-only (\"Sensor\") and/or also writable (\"Writable\").",
      read_only: "Read-only mode",
      read_only_short: "Read only",
      read_only_confirm: "Switch read-only mode on?",
      read_only_hint: "No writable entities are created, values can only be read. Selected writable entities are removed, switches become binary sensors. Because the switches get new entity IDs as binary sensors, your own automations and dashboards that use them may stop working.",
      search: "Search name, path, value or unit …",
      clear: "Clear search",
      preset: "Preset",
      recommended: "Recommended",
      all: "All",
      none: "None",
      rec_tag: "recommended",
      rec_tip: "Recommended: shown on the plant card",
      preset_tips: {
        recommended: "Select the values shown on the plant card. If other entities are selected too, you can replace the selection or only add the missing ones.",
        all: "Select every value found (several hundred entities on large systems). Replaces the current selection.",
        none: "Deselect all values, to choose the entities yourself.",
      },
      preset_extra: (n, missing) => `${n} selected ${n === 1 ? "entity is" : "entities are"} not part of the recommended preset. ${missing ? "Replace the selection with the recommended entities, or only add the missing ones?" : "Replace the selection with the recommended entities?"}`,
      preset_replace: "Replace selection",
      preset_add: (n) => `Add missing (${n})`,
      selected_only: "Selected only",
      changed_only: "Changed only",
      select_matches: "Select matches",
      deselect_matches: "Deselect matches",
      matches: "matches",
      count: (n, total, ent) => `${n} of ${total} values selected · ${ent} entities`,
      expand_selected: "Expand selected",
      collapse_all: "Collapse all",
      cancel: "Cancel",
      save: "Save",
      no_changes: "No changes",
      changes: (a, r, c) => [a && `+${a} added`, r && `−${r} removed`, c && `${c} changed`].filter(Boolean).join(" · "),
      ro_on: "read-only mode on",
      ro_off: "read-only mode off",
      nothing: "Nothing matches the current filters.",
      loading: "Loading …",
      errors: {
        not_found: "This plant no longer exists.",
        not_loaded: "The integration is not loaded right now (e.g. it is restarting). Try again in a moment.",
        discovery_running: "The entity discovery is still running. The entities can be chosen as soon as it is finished.",
        tree_unavailable: "The menu of the ETA terminal could not be read. Check that the terminal is reachable and try again.",
        rediscovery_running: "A rediscovery is running. Wait until it is finished.",
        selection_changed: "The selection was changed meanwhile (in another window, or a value became available). Close the editor and open it again.",
        other: "The entities could not be loaded:",
      },
      retry: "Retry",
      close: "Close",
      save_failed: "Saving failed:",
      stale: (n) => `The stored entity data no longer match the ETA terminal (${n} ${n === 1 ? "value is" : "values are"} missing in its menu). Search the terminal again with \u201cRediscover\u201d at the bottom.`,
      last_discovery: "Last discovery:",
      values_at: "Values from:",
      values_refreshing: "Refreshing values …",
      values_failed: "Values could not be refreshed",
      report: "Report a problem",
      rediscover: "Rediscover",
      rediscover_tip: "Search the ETA terminal for entities again",
      rediscover_dirty: "Save or discard your changes first",
      rediscover_confirm: "Search the ETA terminal for entities again? This takes a few minutes; afterwards the integration reloads.\n\nYou can close the editor meanwhile, the search continues in the background.",
      rediscovering: (p) => `Rediscovering entities … ${p} %`,
      rediscover_failed: "Rediscovery failed",
      rediscover_done: (a, r, m, u) => `Rediscovery finished: ${[a && `${a}\u00a0new`, r && `${r}\u00a0removed`, m && `${m}\u00a0moved`, u && `${u}\u00a0not read (terminal not reachable)`].filter(Boolean).join(" · ") || "no changes"}`,
      unknown: "unknown",
      discard: "Discard unsaved changes?",
      filtered_hint: "Filter active: checkboxes only affect the visible values.",
      kinds: { sensor: "Sensor", switch: "Switch", text: "Text", number: "Writable", pending: "Pending sensor" },
      ro_kinds: { switch: "Binary sensor" }, // labels in read-only mode (and for ep.binary)
      ro_kind_tips: { switch: "On/off state as read-only binary sensor" },
      kind_tips: {
        sensor: "Read-only numeric sensor",
        switch: "On/off switch",
        text: "Text / state sensor",
        number: "Writable value (number / time entity)",
        pending: "Pending sensor: currently without a valid value, activated as soon as the value becomes valid",
      },
    },
    de: {
      title: "Entitäten",
      intro: "Wähle, welche ETA-Werte als Home-Assistant-Entitäten angelegt werden. Ein Häkchen bei einer Gruppe wählt alle Werte darin aus. Bei schreibbaren Werten kannst du auf der rechten Seite auswählen, ob der Wert nur lesbar (\"Sensor\") und/oder auch schreibbar (\"Schreibbar\") hinzugefügt werden soll.",
      read_only: "Nur-Lese-Modus",
      read_only_short: "Nur lesen",
      read_only_confirm: "Nur-Lese-Modus einschalten?",
      read_only_hint: "Es werden keine schreibbaren Entitäten angelegt, Werte können nur gelesen werden. Ausgewählte schreibbare Entitäten werden entfernt, Schalter werden zu Binärsensoren. Da die Schalter als Binärsensoren neue Entitäts-IDs bekommen, funktionieren eigene Automationen und Dashboards, die sie verwenden, eventuell nicht mehr.",
      search: "Name, Pfad, Wert oder Einheit suchen …",
      clear: "Suche löschen",
      preset: "Vorlage",
      recommended: "Empfohlen",
      all: "Alle",
      none: "Keine",
      rec_tag: "empfohlen",
      rec_tip: "Empfohlen: wird auf der Anlagenkarte angezeigt",
      preset_tips: {
        recommended: "Die Werte auswählen, die die Anlagenkarte zeigt. Sind auch andere Entitäten ausgewählt, kannst du die Auswahl ersetzen oder nur die fehlenden hinzufügen.",
        all: "Jeden gefundenen Wert auswählen (bei großen Anlagen mehrere hundert Entitäten). Ersetzt die aktuelle Auswahl.",
        none: "Alle Werte abwählen, um die Entitäten selbst auszuwählen.",
      },
      preset_extra: (n, missing) => `${n} ausgewählte ${n === 1 ? "Entität gehört" : "Entitäten gehören"} nicht zur empfohlenen Vorlage. ${missing ? "Die Auswahl durch die empfohlenen Entitäten ersetzen oder nur die fehlenden hinzufügen?" : "Die Auswahl durch die empfohlenen Entitäten ersetzen?"}`,
      preset_replace: "Auswahl ersetzen",
      preset_add: (n) => `Fehlende hinzufügen (${n})`,
      selected_only: "Nur ausgewählte",
      changed_only: "Nur geänderte",
      select_matches: "Treffer auswählen",
      deselect_matches: "Treffer abwählen",
      matches: "Treffer",
      count: (n, total, ent) => `${n} von ${total} Werten ausgewählt · ${ent} Entitäten`,
      expand_selected: "Ausgewählte aufklappen",
      collapse_all: "Alle zuklappen",
      cancel: "Abbrechen",
      save: "Speichern",
      no_changes: "Keine Änderungen",
      changes: (a, r, c) => [a && `+${a} neu`, r && `−${r} entfernt`, c && `${c} geändert`].filter(Boolean).join(" · "),
      ro_on: "Nur-Lese-Modus ein",
      ro_off: "Nur-Lese-Modus aus",
      nothing: "Keine Treffer für die aktuellen Filter.",
      loading: "Wird geladen …",
      errors: {
        not_found: "Diese Anlage gibt es nicht mehr.",
        not_loaded: "Die Integration ist gerade nicht geladen (z. B. weil sie neu startet). Bitte gleich noch einmal versuchen.",
        discovery_running: "Die Suche nach Entitäten läuft noch. Die Entitäten können gewählt werden, sobald sie fertig ist.",
        tree_unavailable: "Das Menü des ETA-Terminals konnte nicht gelesen werden. Bitte prüfen, ob das Terminal erreichbar ist, und erneut versuchen.",
        rediscovery_running: "Gerade läuft eine neue Suche. Bitte warten, bis sie fertig ist.",
        selection_changed: "Die Auswahl wurde inzwischen geändert (in einem anderen Fenster, oder ein Wert ist verfügbar geworden). Bitte den Editor schließen und neu öffnen.",
        other: "Die Entitäten konnten nicht geladen werden:",
      },
      retry: "Erneut versuchen",
      close: "Schließen",
      save_failed: "Speichern fehlgeschlagen:",
      stale: (n) => `Die gespeicherten Entitätsdaten passen nicht mehr zum ETA-Terminal (${n} ${n === 1 ? "Wert fehlt" : "Werte fehlen"} in seinem Menü). Bitte das Terminal mit \u201eNeu suchen\u201c unten erneut durchsuchen.`,
      last_discovery: "Letzte Suche:",
      values_at: "Werte vom:",
      values_refreshing: "Werte werden aktualisiert …",
      values_failed: "Werte konnten nicht aktualisiert werden",
      report: "Problem melden",
      rediscover: "Neu suchen",
      rediscover_tip: "Das ETA-Terminal erneut nach Entitäten durchsuchen",
      rediscover_dirty: "Bitte zuerst speichern oder die Änderungen verwerfen",
      rediscover_confirm: "Das ETA-Terminal erneut nach Entitäten durchsuchen? Das dauert einige Minuten, danach wird die Integration neu geladen.\n\nDer Editor kann währenddessen geschlossen werden, die Suche läuft im Hintergrund weiter.",
      rediscovering: (p) => `Entitäten werden neu gesucht … ${p} %`,
      rediscover_failed: "Neue Suche fehlgeschlagen",
      rediscover_done: (a, r, m, u) => `Suche abgeschlossen: ${[a && `${a}\u00a0neu`, r && `${r}\u00a0entfernt`, m && `${m}\u00a0verschoben`, u && `${u}\u00a0nicht gelesen (Gerät nicht erreichbar)`].filter(Boolean).join(" · ") || "keine Änderungen"}`,
      unknown: "unbekannt",
      discard: "Ungespeicherte Änderungen verwerfen?",
      filtered_hint: "Filter aktiv: Häkchen wirken nur auf die sichtbaren Werte.",
      kinds: { sensor: "Sensor", switch: "Schalter", text: "Text", number: "Schreibbar", pending: "Später verfügbarer Sensor" },
      ro_kinds: { switch: "Binärsensor" },
      ro_kind_tips: { switch: "Ein/Aus-Zustand als Binärsensor (nur lesen)" },
      kind_tips: {
        sensor: "Numerischer Sensor (nur lesen)",
        switch: "Ein/Aus-Schalter",
        text: "Text-/Zustandssensor",
        number: "Einstellbarer Wert (Zahl-/Zeit-Entität)",
        pending: "Später verfügbarer Sensor: derzeit ohne gültigen Wert, wird aktiviert, sobald der Wert gültig ist",
      },
    },
    it: {
      title: "Entità",
      intro: "Scegli quali valori ETA diventano entità di Home Assistant. Spunta un gruppo per selezionare tutti i valori al suo interno. Per i valori scrivibili puoi scegliere sul lato destro se aggiungere il valore in sola lettura (\"Sensore\") e/o anche scrivibile (\"Scrivibile\").",
      read_only: "Modalità sola lettura",
      read_only_short: "Sola lettura",
      read_only_confirm: "Attivare la modalità sola lettura?",
      read_only_hint: "Non vengono create entità scrivibili, i valori possono essere solo letti. Le entità scrivibili selezionate vengono rimosse, gli interruttori diventano sensori binari. Poiché come sensori binari gli interruttori ricevono nuovi ID entità, le tue automazioni e plance che li utilizzano potrebbero smettere di funzionare.",
      search: "Cerca nome, percorso, valore o unità …",
      clear: "Cancella ricerca",
      preset: "Preimpostazione",
      recommended: "Consigliate",
      all: "Tutte",
      none: "Nessuna",
      rec_tag: "consigliato",
      rec_tip: "Consigliato: mostrato nella scheda dell'impianto",
      preset_tips: {
        recommended: "Seleziona i valori mostrati nella scheda dell'impianto. Se sono selezionate anche altre entità, puoi sostituire la selezione o aggiungere solo quelle mancanti.",
        all: "Seleziona ogni valore trovato (diverse centinaia di entità su impianti di grandi dimensioni). Sostituisce la selezione attuale.",
        none: "Deseleziona tutti i valori, per scegliere tu le entità.",
      },
      preset_extra: (n, missing) => `${n} ${n === 1 ? "entità selezionata non fa" : "entità selezionate non fanno"} parte della preimpostazione consigliata. ${missing ? "Sostituire la selezione con le entità consigliate o aggiungere solo quelle mancanti?" : "Sostituire la selezione con le entità consigliate?"}`,
      preset_replace: "Sostituisci selezione",
      preset_add: (n) => `Aggiungi mancanti (${n})`,
      selected_only: "Solo selezionati",
      changed_only: "Solo modificati",
      select_matches: "Seleziona risultati",
      deselect_matches: "Deseleziona risultati",
      matches: "risultati",
      count: (n, total, ent) => `${n} di ${total} valori selezionati · ${ent} entità`,
      expand_selected: "Espandi selezionati",
      collapse_all: "Comprimi tutto",
      cancel: "Annulla",
      save: "Salva",
      no_changes: "Nessuna modifica",
      changes: (a, r, c) => [a && `+${a} aggiunti`, r && `−${r} rimossi`, c && `${c} modificati`].filter(Boolean).join(" · "),
      ro_on: "modalità sola lettura attiva",
      ro_off: "modalità sola lettura disattivata",
      nothing: "Nessun risultato per i filtri attuali.",
      loading: "Caricamento …",
      errors: {
        not_found: "Questo impianto non esiste più.",
        not_loaded: "L'integrazione al momento non è caricata (ad es. perché si sta riavviando). Riprova tra un momento.",
        discovery_running: "Il rilevamento delle entità è ancora in corso. Potrai scegliere le entità non appena sarà terminato.",
        tree_unavailable: "Impossibile leggere il menu del terminale ETA. Verifica che il terminale sia raggiungibile e riprova.",
        rediscovery_running: "È in corso un nuovo rilevamento. Attendi che sia terminato.",
        selection_changed: "La selezione è stata modificata nel frattempo (in un'altra finestra, oppure un valore è diventato disponibile). Chiudi l'editor e riaprilo.",
        other: "Impossibile caricare le entità:",
      },
      retry: "Riprova",
      close: "Chiudi",
      save_failed: "Salvataggio non riuscito:",
      stale: (n) => `I dati delle entità salvati non corrispondono più al terminale ETA (${n} ${n === 1 ? "valore manca" : "valori mancano"} nel suo menu). Cerca di nuovo sul terminale con «Rileva di nuovo» in basso.`,
      last_discovery: "Ultimo rilevamento:",
      values_at: "Valori del:",
      values_refreshing: "Aggiornamento valori …",
      values_failed: "Impossibile aggiornare i valori",
      report: "Segnala un problema",
      rediscover: "Rileva di nuovo",
      rediscover_tip: "Cerca di nuovo le entità sul terminale ETA",
      rediscover_dirty: "Prima salva o annulla le modifiche",
      rediscover_confirm: "Cercare di nuovo le entità sul terminale ETA? L'operazione richiede alcuni minuti; al termine l'integrazione viene ricaricata.\n\nNel frattempo puoi chiudere l'editor, la ricerca prosegue in background.",
      rediscovering: (p) => `Nuovo rilevamento delle entità … ${p} %`,
      rediscover_failed: "Nuovo rilevamento non riuscito",
      rediscover_done: (a, r, m, u) => `Rilevamento completato: ${[a && `${a} nuovi`, r && `${r} rimossi`, m && `${m} spostati`, u && `${u} non letti (terminale non raggiungibile)`].filter(Boolean).join(" · ") || "nessuna modifica"}`,
      unknown: "sconosciuto",
      discard: "Annullare le modifiche non salvate?",
      filtered_hint: "Filtro attivo: le caselle di spunta agiscono solo sui valori visibili.",
      kinds: { sensor: "Sensore", switch: "Interruttore", text: "Testo", number: "Scrivibile", pending: "Sensore in attesa" },
      ro_kinds: { switch: "Sensore binario" },
      ro_kind_tips: { switch: "Stato on/off come sensore binario in sola lettura" },
      kind_tips: {
        sensor: "Sensore numerico in sola lettura",
        switch: "Interruttore on/off",
        text: "Sensore di testo / stato",
        number: "Valore scrivibile (entità numero / orario)",
        pending: "Sensore in attesa: al momento senza un valore valido, viene attivato non appena il valore diventa valido",
      },
    },
  };
  const KINDS = ["sensor", "switch", "text", "number", "pending"];
  const WRITABLE = new Set(["number"]);
  const LISTS = {
    sensor: "chosen_float_sensors",
    switch: "chosen_switches",
    text: "chosen_text_sensors",
    number: "chosen_writable_sensors",
    pending: "chosen_pending_sensors",
  };

  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

  const ICON_CHECK = '<svg viewBox="0 0 24 24"><path fill="currentColor" d="M9,16.17L4.83,12L3.41,13.41L9,19L21,7L19.59,5.59L9,16.17Z"/></svg>';
  const ICON_DASH = '<svg viewBox="0 0 24 24"><path fill="currentColor" d="M5,11H19V13H5Z"/></svg>';
  const ICON_CARET = '<svg viewBox="0 0 24 24"><path fill="currentColor" d="M8.59,16.58L13.17,12L8.59,7.41L10,6L16,12L10,18L8.59,16.58Z"/></svg>';
  const ICON_LOCK = '<svg viewBox="0 0 24 24"><path fill="currentColor" d="M12,17A2,2 0 0,0 14,15C14,13.89 13.1,13 12,13A2,2 0 0,0 10,15A2,2 0 0,0 12,17M18,8A2,2 0 0,1 20,10V20A2,2 0 0,1 18,22H6A2,2 0 0,1 4,20V10C4,8.89 4.9,8 6,8H7V6A5,5 0 0,1 12,1A5,5 0 0,1 17,6V8H18M12,3A3,3 0 0,0 9,6V8H15V6A3,3 0 0,0 12,3Z"/></svg>';
  const ICON_CLOSE = '<svg viewBox="0 0 24 24"><path fill="currentColor" d="M19,6.41L17.59,5L12,10.59L6.41,5L5,6.41L10.59,12L5,17.59L6.41,19L12,13.41L17.59,19L19,17.59L13.41,12L19,6.41Z"/></svg>';
  const ICON_SEARCH = '<svg viewBox="0 0 24 24"><path fill="currentColor" d="M9.5,3A6.5,6.5 0 0,1 16,9.5C16,11.11 15.41,12.59 14.44,13.73L14.71,14H15.5L20.5,19L19,20.5L14,15.5V14.71L13.73,14.44C12.59,15.41 11.11,16 9.5,16A6.5,6.5 0 0,1 3,9.5A6.5,6.5 0 0,1 9.5,3M9.5,5C7,5 5,7 5,9.5C5,12 7,14 9.5,14C12,14 14,12 14,9.5C14,7 12,5 9.5,5Z"/></svg>';

  class EtaEntityEditor extends HTMLElement {
    set hass(hass) {
      const first = !this._hass;
      this._hass = hass;
      if (first) this._load();
    }

    set entryId(id) {
      this._entry = id;
    }

    set language(lang) {
      this._language = lang;
      if (this._ready) this._renderShell();
    }

    get dirty() {
      if (!this._ready) return false;
      const d = this._diff();
      return d.added.size + d.removed.size + d.changed.size > 0 || this._readOnly !== this._initialReadOnly;
    }

    _t() {
      const h = this._hass || {};
      const l = this._language || (h.locale && h.locale.language) || h.language || "en";
      return TEXTS[l.slice(0, 2)] || TEXTS.en;
    }

    // kind label / tooltip; some kinds are created differently in read-only mode
    _kindLabel(T, k, ep) {
      return ((this._readOnly || (ep && ep.binary)) && T.ro_kinds[k]) || T.kinds[k];
    }

    _kindTip(T, k, ep) {
      return ((this._readOnly || (ep && ep.binary)) && T.ro_kind_tips[k]) || T.kind_tips[k];
    }

    // ---------- data ----------

    disconnectedCallback() {
      this._unsubscribeValues();
    }

    async _load() {
      if (!this.shadowRoot) this.attachShadow({ mode: "open" });
      this._unsubscribeValues();
      this._ready = false;
      this.shadowRoot.innerHTML = `<style>${STYLE}</style><div class="loading">${this._t().loading}</div>`;
      let res;
      try {
        res = await this._hass.callWS({ type: "eta_webservices/entity_tree", entry_id: this._entry });
      } catch (err) {
        this._renderError(err);
        this.dispatchEvent(new CustomEvent("editor-ready"));
        return;
      }
      this._setup(res);
      this._ready = true;
      this._renderShell();
      this.dispatchEvent(new CustomEvent("editor-ready"));
      this._subscribeValues();
    }

    // values: shown at once from the store, refreshed in the background if outdated
    async _subscribeValues() {
      const conn = this._hass && this._hass.connection;
      if (!conn || !conn.subscribeMessage) return;
      const gen = (this._valuesGen = (this._valuesGen || 0) + 1);
      let first = true;
      try {
        const unsub = await conn.subscribeMessage(
          (ev) => {
            if (gen !== this._valuesGen) return;
            // a running rediscovery is always the first event; without it, a
            // rediscovery reported by the tree has ended in the meantime
            if (first && ev && !ev.rediscovery && this._rediscovering) {
              this._rediscovering = false;
              this._update();
            }
            first = false;
            this._onValues(ev);
          },
          { type: "eta_webservices/entity_values/subscribe", entry_id: this._entry });
        if (gen === this._valuesGen) this._unsubValues = unsub;
        else this._callUnsub(unsub); // closed or reloaded in the meantime
      } catch (err) {
        // the stored values stay
      }
    }

    _unsubscribeValues() {
      this._valuesGen = (this._valuesGen || 0) + 1;
      const unsub = this._unsubValues;
      this._unsubValues = null;
      if (unsub) this._callUnsub(unsub);
    }

    _callUnsub(unsub) {
      try {
        Promise.resolve(unsub()).catch(() => {});
      } catch (err) {
        // connection already gone
      }
    }

    _onValues(ev) {
      if (!this._ready || !ev) return;
      if (ev.rediscovery) {
        this._onRediscovery(ev);
        return;
      }
      this._refreshing = !!ev.refreshing;
      this._valuesFailed = !!ev.error;
      if (ev.updated_at) this._valuesAt = ev.updated_at;
      const values = ev.values || {};
      let changed = false;
      for (const n of this._nodes) {
        if (!n.ep || !Object.prototype.hasOwnProperty.call(values, n.uri)) continue;
        if (n.ep.value === values[n.uri]) continue;
        n.ep.value = values[n.uri];
        this._setVal(n);
        changed = true;
      }
      if (changed) this._update();
      this._renderStatus();
    }

    // rediscovery: the editor is locked while it runs and reloads the tree when it is done
    _onRediscovery(ev) {
      if (ev.rediscovery === "running") {
        this._rediscovering = true;
        this._rediscoverProgress = ev.progress || 0;
        this._rediscoverFailed = false;
        this._rediscoverResult = null;
        this._refreshing = false; // the rediscovery brings the new values
      } else if (ev.rediscovery === "failed") {
        this._rediscovering = false;
        this._rediscoverFailed = true;
      } else if (ev.rediscovery === "finished") {
        this._rediscovering = false;
        this._rediscoverResult = ev; // kept across the reload below
        this._load();
        return;
      }
      this._update();
    }

    async _rediscover() {
      const T = this._t();
      if (this._rediscovering || this.dirty || !window.confirm(T.rediscover_confirm)) return;
      this._rediscoverError = null;
      try {
        // the subscription gets "running" before this answer, then the progress
        await this._hass.callWS({ type: "eta_webservices/entity_rediscover", entry_id: this._entry });
      } catch (err) {
        this._rediscoverFailed = true;
        this._rediscoverError = (err && T.errors[err.code]) || (err && err.message) || String(err);
        this._update();
      }
    }

    // footer: last discovery (or the rediscovery state) and the values state
    _renderStatus() {
      const root = this.shadowRoot;
      const disc = root && root.querySelector(".disc.last");
      const vals = root && root.querySelector(".vals");
      if (!disc || !vals) return;
      const T = this._t();
      const last = `${T.last_discovery} ${this._formatTime(T, this._lastDiscoveryAt)}`;
      const res = this._rediscoverResult;
      disc.classList.toggle("busy", !!this._rediscovering);
      disc.classList.toggle("fail", !this._rediscovering && !!this._rediscoverFailed);
      disc.textContent = this._rediscovering ? T.rediscovering(this._rediscoverProgress || 0)
        : this._rediscoverFailed ? (this._rediscoverError ? `${T.rediscover_failed}: ${this._rediscoverError}` : T.rediscover_failed)
        : last;
      vals.hidden = !!this._rediscovering;
      vals.classList.toggle("busy", !!this._refreshing);
      vals.classList.toggle("fail", !!this._valuesFailed && !this._refreshing);
      // right after a rediscovery the values are as old as it: show its result instead
      vals.textContent = this._refreshing ? T.values_refreshing
        : this._valuesFailed ? T.values_failed
        : res ? T.rediscover_done(res.added || 0, res.removed || 0, res.moved || 0, res.unread || 0)
        : `${T.values_at} ${this._formatTime(T, this._valuesAt)}`;
    }

    _renderError(err) {
      const T = this._t();
      const code = err && err.code;
      const msg = T.errors[code] || `${T.errors.other} ${esc((err && err.message) || err)}`;
      this.shadowRoot.innerHTML = `<style>${STYLE}</style>
        <div class="head"><div class="titlebar"><h2>${T.title}</h2>${code === "not_found" ? "" : `<button class="report" data-report>${T.report}</button>`}</div></div>
        <div class="error" role="alert">${msg}</div>
        <div class="tree"></div>
        <div class="foot"><span class="sp"></span>
          ${code === "not_found" ? "" : `<button class="cancel retry">${T.retry}</button>`}
          <button class="save close">${T.close}</button></div>`;
      const retry = this.shadowRoot.querySelector(".retry");
      if (retry) retry.addEventListener("click", () => this._load());
      this._wireReport();
      this.shadowRoot.querySelector(".close").addEventListener("click", () =>
        this.dispatchEvent(new CustomEvent("editor-closed", { bubbles: true, composed: true })));
    }

    _formatTime(T, iso) {
      if (!iso) return T.unknown;
      const d = new Date(iso);
      if (Number.isNaN(d.getTime())) return T.unknown;
      const h = this._hass || {};
      const l = this._language || (h.locale && h.locale.language) || h.language || "en";
      return d.toLocaleString(l, { dateStyle: "medium", timeStyle: "short" });
    }

    _setup(res) {
      this._revision = res.revision || null;
      this._staleCount = res.stale_count || 0;
      this._lastDiscoveryAt = res.last_discovery || null;
      this._valuesAt = res.values_updated_at || null;
      this._refreshing = false;
      this._valuesFailed = false;
      this._rediscovering = !!res.rediscovering;
      this._rediscoverProgress = 0;
      this._rediscoverFailed = false;
      this._rediscoverError = null;
      this._nodes = [];
      this._eps = new Map(); // uri -> endpoint info
      const add = (raw, parent, depth) => {
        const n = {
          id: this._nodes.length, name: raw.name, uri: raw.uri, ep: raw.ep || null,
          parent, depth, children: [],
        };
        n.path = parent ? `${parent.path} › ${raw.name}` : raw.name;
        n.lpath = n.path.toLowerCase();
        this._setVal(n);
        this._nodes.push(n);
        if (n.ep) this._eps.set(n.uri, n.ep);
        for (const c of raw.children || []) n.children.push(add(c, n, depth + 1));
        return n;
      };
      this._roots = res.tree.map((r) => add(r, null, 0));
      this._kindOf = new Map(); // unique_id -> kind, for all ids known to the tree
      for (const ep of this._eps.values()) for (const k of ep.kinds) this._kindOf.set(ep.ids[k], k);
      this._chosen = new Set(); // chosen unique_ids known to the tree
      this._unknown = {}; // chosen ids the tree does not know: passed through unchanged on save
      for (const k of KINDS) {
        for (const id of res.selection[LISTS[k]] || []) {
          if (this._kindOf.has(id)) this._chosen.add(id);
          else (this._unknown[LISTS[k]] = this._unknown[LISTS[k]] || []).push(id);
        }
      }
      this._readOnly = this._initialReadOnly = !!res.read_only;
      this._recommended = res.recommended || [];
      this._recSet = new Set(this._recommended);
      this._expanded = new Set();
      this._fcollapsed = new Set(); // collapsed while a filter is active
      this._f = { q: "", kinds: new Set(), selected: false, changed: false };
      if (this._readOnly) this._dropWritable();
      this._compute();
      this._initial = this._snapshot();
    }

    // displayed value and its search text
    _setVal(n) {
      n.val = n.ep ? `${n.ep.value ?? ""}${n.ep.unit ? ` ${n.ep.unit}` : ""}` : "";
      n.lval = n.val.toLowerCase();
    }

    // entity kinds offered for a value (writable ones are gone in read-only mode)
    _avail(ep) {
      return this._readOnly ? ep.kinds.filter((k) => !WRITABLE.has(k)) : ep.kinds;
    }

    _selKinds(uri) {
      const ep = this._eps.get(uri);
      return ep.kinds.filter((k) => this._chosen.has(ep.ids[k]));
    }

    _valueState(uri) {
      const ep = this._eps.get(uri);
      const avail = this._avail(ep);
      const sel = avail.filter((k) => this._chosen.has(ep.ids[k])).length;
      return sel === 0 ? "" : sel === avail.length ? "on" : "part";
    }

    // selected / fully selected / total values per node (a value counts once per occurrence)
    _compute() {
      const count = (n) => {
        let total = 0;
        let sel = 0;
        let full = 0;
        if (n.ep && this._avail(n.ep).length) {
          const st = this._valueState(n.uri);
          total = 1;
          sel = st ? 1 : 0;
          full = st === "on" ? 1 : 0;
        }
        for (const c of n.children) {
          count(c);
          total += c.total;
          sel += c.selCount;
          full += c.fullCount;
        }
        n.total = total;
        n.selCount = sel;
        n.fullCount = full;
      };
      for (const r of this._roots) count(r);
    }

    _snapshot() {
      const snap = new Map();
      for (const uri of this._eps.keys()) {
        const ks = this._selKinds(uri);
        if (ks.length) snap.set(uri, ks.join());
      }
      return snap;
    }

    _diff() {
      const cur = this._snapshot();
      const added = new Set();
      const removed = new Set();
      const changed = new Set();
      for (const [uri, ks] of cur) {
        if (!this._initial.has(uri)) added.add(uri);
        else if (this._initial.get(uri) !== ks) changed.add(uri);
      }
      for (const uri of this._initial.keys()) if (!cur.has(uri)) removed.add(uri);
      return { added, removed, changed };
    }

    _selection() {
      const sel = Object.fromEntries(KINDS.map((k) => [LISTS[k], [...(this._unknown[LISTS[k]] || [])]]));
      for (const uid of this._chosen) sel[LISTS[this._kindOf.get(uid)]].push(uid);
      return sel;
    }

    // ---------- edits ----------

    _commit() {
      this._compute();
      this._update();
    }

    _setValue(uri, on) {
      const ep = this._eps.get(uri);
      const avail = this._avail(ep);
      for (const k of ep.kinds) {
        if (on && avail.includes(k)) this._chosen.add(ep.ids[k]);
        else if (!on) this._chosen.delete(ep.ids[k]);
      }
    }

    _valuesBelow(n, visibleOnly) {
      const out = new Set();
      const walk = (x) => {
        if (x.ep && this._avail(x.ep).length && (!visibleOnly || x.match)) out.add(x.uri);
        for (const c of x.children) if (!visibleOnly || c.vis) walk(c);
      };
      walk(n);
      return [...out];
    }

    // checkbox: partly or not selected -> select every variant; fully selected -> deselect
    _toggleNode(n) {
      const uris = this._valuesBelow(n, this._filtering());
      const on = !uris.every((u) => this._valueState(u) === "on");
      for (const u of uris) this._setValue(u, on);
      this._commit();
    }

    _toggleKind(uri, kind) {
      const id = this._eps.get(uri).ids[kind];
      if (this._chosen.has(id)) this._chosen.delete(id);
      else this._chosen.add(id);
      this._commit();
    }

    _dropWritable() {
      for (const ep of this._eps.values()) for (const k of ep.kinds) if (WRITABLE.has(k)) this._chosen.delete(ep.ids[k]);
    }

    _setReadOnly(on) {
      this._readOnly = on;
      if (on) {
        this._dropWritable();
        for (const k of WRITABLE) this._f.kinds.delete(k);
      } else {
        // switched off again before saving: the writable values chosen when the editor opened come back
        for (const [uri, kinds] of this._initial) {
          const ep = this._eps.get(uri);
          if (!ep) continue;
          for (const k of kinds.split(",")) if (WRITABLE.has(k) && ep.ids[k]) this._chosen.add(ep.ids[k]);
        }
      }
      this._commit();
    }

    // presets replace the selection; every variant of a value is chosen.
    // "recommended" asks first if entities outside the preset are selected:
    // replace the selection, or only add the missing entities
    async _preset(name) {
      const all = name === "recommended" ? this._recommended : name === "all" ? [...this._eps.keys()] : [];
      const uris = all.filter((u) => this._eps.has(u));
      if (name === "recommended") {
        const ids = new Set(uris.flatMap((u) => {
          const ep = this._eps.get(u);
          return this._avail(ep).map((k) => ep.ids[k]);
        }));
        const extra = [...this._chosen].filter((id) => !ids.has(id)).length;
        const missing = [...ids].filter((id) => !this._chosen.has(id)).length;
        if (extra) {
          const T = this._t();
          const choice = await this._ask(T.preset_extra(extra, missing), [
            ["cancel", T.cancel],
            ["replace", T.preset_replace, !missing],
            ...(missing ? [["add", T.preset_add(missing), true]] : []),
          ]);
          if (choice !== "replace" && choice !== "add") return;
          if (choice === "add") {
            for (const uri of uris) this._setValue(uri, true);
            this._commit();
            return;
          }
        }
      }
      this._chosen.clear();
      for (const uri of uris) this._setValue(uri, true);
      this._commit();
    }

    // dialog with several choices (window.confirm has only two); a modal <dialog>
    // lies above the whole page, so its backdrop also covers the box around the
    // editor. Resolves with the key of the chosen button, null if dismissed
    // (Escape, click on the backdrop).
    _ask(text, options) {
      return new Promise((resolve) => {
        const dlg = document.createElement("dialog");
        dlg.className = "ask";
        dlg.innerHTML = `<div class="ask-in"><p>${esc(text)}</p><div class="ask-bt">${
          options.map(([key, label, main]) => `<button class="opt${main ? " main" : ""}" data-key="${key}">${esc(label)}</button>`).join("")}</div></div>`;
        let result = null;
        dlg.addEventListener("click", (e) => {
          const b = e.target.closest("[data-key]");
          if (b) result = b.dataset.key;
          // the content fills the dialog: a click on the dialog itself hit the backdrop
          if (b || e.target === dlg) dlg.close();
        });
        // Escape closes the dialog by itself; it must not reach the page as well
        dlg.addEventListener("keydown", (e) => {
          if (e.key === "Escape") e.stopPropagation();
        });
        dlg.addEventListener("close", () => {
          dlg.remove();
          resolve(result);
        });
        this.shadowRoot.appendChild(dlg);
        dlg.showModal();
        (dlg.querySelector(".opt.main") || dlg.querySelector(".opt")).focus();
      });
    }

    _setMatches(on) {
      for (const r of this._roots) for (const u of this._valuesBelow(r, true)) this._setValue(u, on);
      this._commit();
    }

    // ---------- filtering ----------

    _filtering() {
      const f = this._f;
      return !!(f.q || f.kinds.size || f.selected || f.changed);
    }

    _applyFilter() {
      const f = this._f;
      const diff = f.changed ? this._diff() : null;
      const changed = diff ? new Set([...diff.added, ...diff.removed, ...diff.changed]) : null;
      const match = (n) =>
        !!n.ep && this._avail(n.ep).length > 0 &&
        (!f.q || n.lpath.includes(f.q) || n.lval.includes(f.q)) &&
        (!f.kinds.size || this._avail(n.ep).some((k) => f.kinds.has(k))) &&
        (!f.selected || this._valueState(n.uri) !== "") &&
        (!changed || changed.has(n.uri));
      const visit = (n) => {
        n.match = match(n);
        let vis = n.match;
        for (const c of n.children) vis = visit(c) || vis;
        n.vis = vis;
        return vis;
      };
      for (const r of this._roots) visit(r);
    }

    _isOpen(n) {
      return this._filtering() ? !this._fcollapsed.has(n.id) : this._expanded.has(n.id);
    }

    // ---------- rendering ----------

    _renderShell() {
      const T = this._t();
      this.shadowRoot.innerHTML = `<style>${STYLE}</style>
        <div class="head">
          <div class="titlebar"><h2>${T.title}</h2>
            <button class="report" data-report>${T.report}</button>
            <label class="ro-sw" title="${esc(T.read_only_hint)}"><input type="checkbox" class="ro-cb"${this._readOnly ? " checked" : ""}>${ICON_LOCK}${T.read_only_short}</label></div>
          ${this._staleCount ? `<div class="stale" role="alert">${esc(T.stale(this._staleCount))}</div>` : ""}
          <p class="intro">${T.intro}</p>
          <div class="tools">
            <label class="search">${ICON_SEARCH}<input type="search" class="q" placeholder="${esc(T.search)}" value="${esc(this._f.q)}"><button class="clear" title="${esc(T.clear)}" aria-label="${esc(T.clear)}"${this._f.q ? "" : " hidden"}>${ICON_CLOSE}</button></label>
            <div class="preset"><span>${T.preset}:</span>
              ${["recommended", "all", "none"].map((p) => `<button data-preset="${p}" title="${esc(T.preset_tips[p])}">${T[p]}</button>`).join("")}
            </div>
          </div>
          <div class="tools chips">
            ${KINDS.map((k) => `<button class="fchip" data-fkind="${k}"><i class="k-${k}"></i><span></span></button>`).join("")}
            <span class="sep"></span>
            <button class="fchip" data-fsel>${T.selected_only}</button>
            <button class="fchip" data-fchg>${T.changed_only}</button>
            <span class="sp"></span>
            <span class="count"></span>
          </div>
          <div class="matchbar"></div>
        </div>
        <div class="tree" role="tree"></div>
        <div class="foot">
          <span class="diff"></span>
          <span class="sp"></span>
          <span class="times" aria-live="polite">
            <span class="disc last"></span>
            <span class="disc vals"></span>
          </span>
          <button class="lnk redisc" data-rediscover>${T.rediscover}</button>
          <button class="lnk" data-expand>${T.expand_selected}</button>
          <button class="lnk" data-collapse>${T.collapse_all}</button>
          <button class="cancel">${T.cancel}</button>
          <button class="save">${T.save}</button>
        </div>`;
      const root = this.shadowRoot;
      const input = root.querySelector(".q");
      const clear = root.querySelector(".clear");
      clear.addEventListener("click", (e) => {
        e.preventDefault(); // the button sits inside the <label>
        input.value = "";
        input.dispatchEvent(new Event("input"));
        input.focus();
      });
      input.addEventListener("input", () => {
        clear.hidden = !input.value;
        this._f.q = input.value.trim().toLowerCase();
        this._fcollapsed.clear();
        this._update();
      });
      input.addEventListener("keydown", (e) => {
        if (e.key === "Escape" && input.value) {
          e.stopPropagation();
          input.value = "";
          input.dispatchEvent(new Event("input"));
        }
      });
      // read-only is rarely changed: switching it on asks first, with what it does
      root.querySelector(".ro-cb").addEventListener("change", (e) => {
        if (e.target.checked && !window.confirm(`${T.read_only_confirm}\n\n${T.read_only_hint}`)) {
          e.target.checked = false;
          return;
        }
        this._setReadOnly(e.target.checked);
      });
      root.querySelectorAll("[data-preset]").forEach((b) => b.addEventListener("click", () => this._preset(b.dataset.preset)));
      root.querySelectorAll("[data-fkind]").forEach((b) =>
        b.addEventListener("click", () => {
          const k = b.dataset.fkind;
          if (this._f.kinds.has(k)) this._f.kinds.delete(k);
          else this._f.kinds.add(k);
          this._fcollapsed.clear();
          this._update();
        }));
      root.querySelector("[data-fsel]").addEventListener("click", () => { this._f.selected = !this._f.selected; this._fcollapsed.clear(); this._update(); });
      root.querySelector("[data-fchg]").addEventListener("click", () => { this._f.changed = !this._f.changed; this._fcollapsed.clear(); this._update(); });
      root.querySelector("[data-expand]").addEventListener("click", () => {
        this._f = { q: "", kinds: new Set(), selected: false, changed: false };
        input.value = "";
        this._expanded = new Set(this._nodes.filter((n) => n.children.length && n.selCount > 0).map((n) => n.id));
        this._update();
      });
      root.querySelector("[data-collapse]").addEventListener("click", () => {
        this._expanded.clear();
        this._fcollapsed = new Set(this._nodes.map((n) => n.id));
        this._update();
      });
      root.querySelector(".matchbar").addEventListener("click", (e) => {
        const b = e.target.closest("button");
        if (b) this._setMatches(b.dataset.on === "1");
      });
      root.querySelector(".cancel").addEventListener("click", () => {
        if (this.dirty && !window.confirm(T.discard)) return;
        this.dispatchEvent(new CustomEvent("editor-closed", { bubbles: true, composed: true }));
      });
      root.querySelector(".save").addEventListener("click", () => this._save());
      root.querySelector("[data-rediscover]").addEventListener("click", () => this._rediscover());
      this._wireReport();
      root.querySelector(".tree").addEventListener("click", (e) => this._onTreeClick(e));
      this._update();
    }

    // the window is part of the card file, which also opens it from its settings
    _wireReport() {
      const link = this.shadowRoot.querySelector("[data-report]");
      if (link) link.addEventListener("click", () => this.dispatchEvent(new CustomEvent("editor-report")));
    }

    _onTreeClick(e) {
      const row = e.target.closest(".row");
      if (!row) return;
      const n = this._nodes[+row.dataset.id];
      const chip = e.target.closest(".chip");
      if (chip) {
        this._toggleKind(n.uri, chip.dataset.k);
        return;
      }
      if (e.target.closest(".cb")) {
        this._toggleNode(n);
        return;
      }
      if (n.children.length && (e.target.closest(".caret") || e.target.closest(".name"))) {
        const filtering = this._filtering();
        const set = filtering ? this._fcollapsed : this._expanded;
        const open = this._isOpen(n);
        if (filtering ? !open : open) set.delete(n.id);
        else set.add(n.id);
        this._update();
        return;
      }
      if (!n.children.length && e.target.closest(".name")) this._toggleNode(n);
    }

    async _save() {
      const T = this._t();
      const btn = this.shadowRoot.querySelector(".save");
      btn.disabled = true;
      btn.textContent = "…";
      const selection = this._selection();
      const readOnly = this._readOnly;
      this._saveError = null;
      try {
        const result = await this._hass.callWS({
          type: "eta_webservices/entity_selection/save", entry_id: this._entry, selection, read_only: readOnly,
          ...(this._revision ? { revision: this._revision } : {}),
        });
        this._initial = this._snapshot();
        this._initialReadOnly = readOnly;
        this.dispatchEvent(new CustomEvent("editor-saved", {
          bubbles: true, composed: true, detail: { selection, read_only: readOnly, result },
        }));
      } catch (err) {
        this._saveError = `${T.save_failed} ${(err && T.errors[err.code]) || (err && err.message) || err}`;
      } finally {
        btn.textContent = T.save;
        this._update();
      }
    }

    _highlight(name) {
      const q = this._f.q;
      if (!q) return esc(name);
      const i = name.toLowerCase().indexOf(q);
      if (i < 0) return esc(name);
      return `${esc(name.slice(0, i))}<mark>${esc(name.slice(i, i + q.length))}</mark>${esc(name.slice(i + q.length))}`;
    }

    _rowHtml(n, diff, T) {
      const filtering = this._filtering();
      let state;
      let badge = "";
      if (n.children.length) {
        // while filtering, checkbox and badge refer to the visible values only
        let sel = n.selCount;
        let full = n.fullCount;
        let total = n.total;
        if (filtering) {
          const states = this._valuesBelow(n, true).map((u) => this._valueState(u));
          sel = states.filter(Boolean).length;
          full = states.filter((s) => s === "on").length;
          total = states.length;
        }
        state = sel === 0 ? "" : full === total ? "on" : "part";
        badge = `<span class="badge${sel ? " some" : ""}">${sel}/${total}</span>`;
      } else {
        state = this._valueState(n.uri);
      }
      const open = this._isOpen(n);
      const mark = n.ep ? (diff.added.has(n.uri) ? "add" : diff.removed.has(n.uri) ? "rem" : diff.changed.has(n.uri) ? "chg" : "") : "";
      let tail = "";
      if (n.ep) {
        const ks = this._selKinds(n.uri);
        tail = `<span class="val" title="${esc(n.val)}">${this._highlight(n.val)}</span>` +
          this._avail(n.ep).map((k) => `<button class="chip k-${k}${ks.includes(k) ? " on" : ""}" data-k="${k}" title="${esc(this._kindTip(T, k, n.ep))}">${this._kindLabel(T, k, n.ep)}</button>`).join("");
      }
      return `<div class="row ${mark}" data-id="${n.id}" role="treeitem" style="--d:${n.depth}"${n.children.length ? ` aria-expanded="${open}"` : ""}>
        <span class="caret${n.children.length ? (open ? " open" : "") : " none"}">${n.children.length ? ICON_CARET : ""}</span>
        <span class="cb ${state}" role="checkbox" aria-checked="${state === "on" ? "true" : state === "part" ? "mixed" : "false"}">${state === "on" ? ICON_CHECK : state === "part" ? ICON_DASH : ""}</span>
        <span class="name${n.children.length ? " grp" : ""}${filtering && !n.match && n.children.length ? " dim" : ""}" title="${esc(n.path)}">${this._highlight(n.name)}</span>
        ${n.ep && this._recSet.has(n.uri) ? `<span class="rec" title="${esc(T.rec_tip)}">${T.rec_tag}</span>` : ""}${badge}<span class="sp"></span>${tail}
      </div>`;
    }

    _update() {
      if (!this._ready) return;
      const T = this._t();
      const root = this.shadowRoot;
      const filtering = this._filtering();
      if (filtering) this._applyFilter();
      const diff = this._diff();
      const rows = [];
      const walk = (n) => {
        if (filtering ? !n.vis : n.total === 0) return;
        rows.push(this._rowHtml(n, diff, T));
        if (n.children.length && this._isOpen(n)) for (const c of n.children) walk(c);
      };
      for (const r of this._roots) walk(r);
      const tree = root.querySelector(".tree");
      const top = tree.scrollTop;
      tree.innerHTML = rows.length ? rows.join("") : `<div class="empty">${T.nothing}</div>`;
      tree.scrollTop = top;

      // toolbar state
      root.querySelector(".ro-cb").checked = this._readOnly;
      root.querySelectorAll("[data-fkind]").forEach((b) => {
        b.classList.toggle("on", this._f.kinds.has(b.dataset.fkind));
        b.hidden = this._readOnly && WRITABLE.has(b.dataset.fkind);
        b.title = this._kindTip(T, b.dataset.fkind);
        b.querySelector("span").textContent = this._kindLabel(T, b.dataset.fkind);
      });
      root.querySelector("[data-fsel]").classList.toggle("on", this._f.selected);
      root.querySelector("[data-fchg]").classList.toggle("on", this._f.changed);
      const uris = [...this._eps.keys()].filter((u) => this._avail(this._eps.get(u)).length);
      const selected = uris.filter((u) => this._valueState(u) !== "").length;
      root.querySelector(".count").textContent = T.count(selected, uris.length, this._chosen.size);
      const mb = root.querySelector(".matchbar");
      if (filtering) {
        const matches = new Set(this._roots.flatMap((r) => this._valuesBelow(r, true))).size;
        mb.innerHTML = `<span>${matches} ${T.matches} · ${T.filtered_hint}</span><button data-on="1">${T.select_matches}</button><button data-on="0">${T.deselect_matches}</button>`;
        mb.hidden = false;
      } else {
        mb.innerHTML = "";
        mb.hidden = true;
      }
      const a = diff.added.size;
      const r = diff.removed.size;
      const c = diff.changed.size;
      const roChanged = this._readOnly !== this._initialReadOnly;
      const parts = [];
      if (a + r + c) parts.push(`${a ? `<b class="add">+${a}</b> ` : ""}${r ? `<b class="rem">−${r}</b> ` : ""}${c ? `<b class="chg">~${c}</b> ` : ""}<span>${T.changes(a, r, c)}</span>`);
      if (roChanged) parts.push(`<span>${this._readOnly ? T.ro_on : T.ro_off}</span>`);
      root.querySelector(".diff").innerHTML = (this._saveError ? `<b class="rem">${esc(this._saveError)}</b> ` : "") +
        (parts.length ? parts.join(" · ") : `<span>${T.no_changes}</span>`);
      const busy = !!this._rediscovering;
      root.querySelector(".save").disabled = busy || (!(a + r + c) && !roChanged);
      root.querySelector(".head").classList.toggle("locked", busy);
      root.querySelector(".ro-cb").disabled = busy;
      root.querySelector(".tree").classList.toggle("locked", busy);
      const redisc = root.querySelector("[data-rediscover]");
      const dirty = !!(a + r + c) || roChanged;
      redisc.disabled = busy || dirty;
      redisc.title = dirty ? T.rediscover_dirty : T.rediscover_tip;
      this._renderStatus();
    }
  }

  const STYLE = `
    :host{display:flex;flex-direction:column;height:100%;min-height:0;color:var(--primary-text-color,#e1e1e1);font-family:var(--paper-font-body1_-_font-family,Roboto,system-ui,sans-serif);font-size:14px}
    .loading{padding:24px;color:var(--secondary-text-color,#9b9b9b)}
    .error{margin:16px 0;padding:12px 14px;border-radius:8px;background:rgba(229,57,53,.12);border:1px solid var(--error-color,#e53935)}
    .stale{margin:4px 0 10px;padding:10px 12px;border-radius:8px;background:var(--error-color,#e53935);color:#fff;font-size:13px;font-weight:500}
    .disc{font-size:12px;color:var(--secondary-text-color,#9b9b9b)}
    .times{display:flex;flex-direction:column;align-items:flex-end;gap:2px;max-width:250px;text-align:right}
    .disc.fail{color:var(--warning-color,#ffa000)}
    .locked{pointer-events:none;opacity:.5}
    .lnk:disabled{opacity:.4;cursor:default}
    .lnk.redisc{color:var(--error-color,#e53935);font-weight:700}
    .disc.busy::before{content:"";display:inline-block;width:8px;height:8px;margin-right:6px;vertical-align:-1px;border:2px solid currentColor;border-right-color:transparent;border-radius:50%;animation:eta-spin 1s linear infinite}
    @keyframes eta-spin{to{transform:rotate(360deg)}}
    button{font:inherit;color:inherit;cursor:pointer}
    [hidden]{display:none!important}
    .head{padding:0 0 8px;border-bottom:1px solid var(--divider-color,#3a3a3a)}
    h2{margin:0 0 4px;font-size:20px;font-weight:500}
    .intro{margin:0 0 12px;color:var(--secondary-text-color,#9b9b9b);font-size:13px}
    .report{padding:5px 12px;border:1px solid #ffc400;border-radius:8px;background:#ffc400;color:#1a1a1a;font-size:13px}
    /* a problem can be reported during a rediscovery too */
    .head.locked{pointer-events:auto;opacity:1}
    .head.locked>:not(.titlebar),.head.locked .ro-sw{pointer-events:none;opacity:.5}
    @media (max-width:600px){.titlebar{flex-wrap:wrap;gap:8px}}
    .titlebar{display:flex;align-items:center;gap:12px;margin:0 0 4px}.titlebar h2{margin:0;flex:1}
    .ro-sw{display:inline-flex;align-items:center;gap:6px;font-size:13px;color:var(--secondary-text-color,#9b9b9b);cursor:pointer}
    .ro-sw svg{width:15px;height:15px}
    .ro-sw input{appearance:none;-webkit-appearance:none;width:30px;height:16px;margin:0;border-radius:8px;flex:none;cursor:pointer;position:relative;
      background:var(--divider-color,#4a4a4a);transition:background .15s}
    .ro-sw input::after{content:"";position:absolute;left:2px;top:2px;width:12px;height:12px;border-radius:50%;background:#fff;transition:left .15s}
    .ro-sw input:checked{background:var(--primary-color,#03a9f4)}
    .ro-sw input:checked::after{left:16px}
    .ro-sw:has(input:checked){color:var(--warning-color,#ffa600);font-weight:500}
    .ro-sw:has(input:checked) input{background:var(--warning-color,#ffa600)}
    .tools{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-bottom:8px}
    .search{flex:1 1 260px;display:flex;align-items:center;gap:6px;padding:0 10px;height:38px;border-radius:8px;
      background:var(--secondary-background-color,#2a2a2a);border:1px solid var(--divider-color,#3a3a3a)}
    .search svg{width:20px;height:20px;color:var(--secondary-text-color,#9b9b9b);flex:none}
    .search input{flex:1;border:0;outline:0;background:none;color:inherit;font:inherit;min-width:0}
    .search input::-webkit-search-cancel-button{-webkit-appearance:none;appearance:none}
    .clear{flex:none;display:flex;align-items:center;justify-content:center;width:28px;height:28px;margin-right:-4px;padding:0;
      border:0;border-radius:50%;background:none;color:var(--secondary-text-color,#9b9b9b)}
    .clear:hover{background:rgba(127,127,127,.2);color:var(--primary-text-color,#e1e1e1)}
    .clear svg{width:18px;height:18px}
    .search:focus-within{border-color:var(--primary-color,#03a9f4)}
    .preset{display:flex;align-items:center;gap:4px;color:var(--secondary-text-color,#9b9b9b);font-size:13px}
    .preset button{padding:6px 10px;border-radius:8px;border:1px solid var(--divider-color,#3a3a3a);background:none}
    .preset button:hover,.fchip:hover,.lnk:hover{background:rgba(127,127,127,.15)}
    .chips{gap:6px}
    .fchip{display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:16px;border:1px solid var(--divider-color,#3a3a3a);background:none;font-size:13px}
    .fchip.on{background:var(--primary-color,#03a9f4);border-color:transparent;color:var(--text-primary-color,#fff)}
    .fchip i{width:8px;height:8px;border-radius:50%;background:var(--kc)}
    .sep{width:1px;height:20px;background:var(--divider-color,#3a3a3a);margin:0 2px}
    .sp{flex:1}
    .count{font-size:13px;color:var(--secondary-text-color,#9b9b9b)}
    .matchbar{display:flex;flex-wrap:wrap;align-items:center;gap:8px;font-size:13px;color:var(--secondary-text-color,#9b9b9b)}
    .matchbar button{padding:4px 10px;border-radius:8px;border:1px solid var(--primary-color,#03a9f4);background:none;color:var(--primary-color,#03a9f4)}
    .tree{flex:1;overflow:auto;min-height:0;padding:4px 0}
    .empty{padding:24px;text-align:center;color:var(--secondary-text-color,#9b9b9b)}
    .row{display:flex;align-items:center;gap:6px;min-height:34px;padding:0 8px 0 calc(var(--d) * 22px + 4px);border-left:3px solid transparent;border-radius:4px}
    .row:hover{background:rgba(127,127,127,.08)}
    .row.add{border-left-color:var(--success-color,#43a047)}
    .row.rem{border-left-color:var(--error-color,#e53935)}
    .row.chg{border-left-color:var(--warning-color,#ffa000)}
    .caret{width:22px;height:22px;flex:none;color:var(--secondary-text-color,#9b9b9b);cursor:pointer;transition:transform .12s}
    .caret.open{transform:rotate(90deg)}
    .caret.none{cursor:default}
    .caret svg{width:22px;height:22px}
    .cb{width:18px;height:18px;flex:none;border:2px solid var(--secondary-text-color,#9b9b9b);border-radius:3px;cursor:pointer;box-sizing:border-box;display:flex;align-items:center;justify-content:center}
    .cb.on,.cb.part{background:var(--primary-color,#03a9f4);border-color:var(--primary-color,#03a9f4);color:var(--text-primary-color,#fff)}
    .cb svg{width:16px;height:16px}
    .name{cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0;flex:0 1 auto}
    .name.grp{font-weight:500}
    .name.dim{color:var(--secondary-text-color,#9b9b9b)}
    mark{background:rgba(255,193,7,.45);color:inherit;border-radius:2px}
    .rec{flex:none;font-size:11px;padding:1px 7px;border-radius:10px;background:rgba(67,160,71,.18);color:var(--success-color,#43a047)}
    .badge{font-size:12px;padding:1px 7px;border-radius:10px;background:rgba(127,127,127,.18);color:var(--secondary-text-color,#9b9b9b);flex:none}
    .badge.some{background:rgba(3,169,244,.18);color:var(--primary-color,#03a9f4)}
    .val{color:var(--secondary-text-color,#9b9b9b);font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:220px;text-align:right}
    .chip{flex:none;font-size:11px;padding:2px 8px;border-radius:10px;border:1px solid var(--kc);background:none;color:var(--kc);opacity:.55}
    .chip.on{background:var(--kc);color:#fff;opacity:1}
    .chip:hover{opacity:1}
    .k-sensor{--kc:#29b6f6}.k-switch{--kc:#ab47bc}.k-text{--kc:#78909c}.k-number{--kc:#ef6c00}.k-pending{--kc:#f9a825}
    .foot{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding-top:12px;border-top:1px solid var(--divider-color,#3a3a3a)}
    .diff{font-size:13px;color:var(--secondary-text-color,#9b9b9b)}
    .diff b{margin-right:2px}
    .diff .add{color:var(--success-color,#43a047)}.diff .rem{color:var(--error-color,#e53935)}.diff .chg{color:var(--warning-color,#ffa000)}
    .lnk{background:none;border:0;color:var(--primary-color,#03a9f4);padding:8px}
    .cancel,.save{padding:8px 16px;border-radius:8px;border:1px solid var(--divider-color,#3a3a3a);background:none}
    .save{background:var(--primary-color,#03a9f4);border-color:transparent;color:#fff}
    .save:disabled{opacity:.4;cursor:default}
    .ask{padding:0;border:0;border-radius:12px;background:none;color:inherit;max-width:min(560px,calc(100vw - 32px))}
    .ask::backdrop{background:rgba(0,0,0,.45)}
    .ask-in{padding:20px;border-radius:12px;background:var(--card-background-color,#1c1c1c);box-shadow:0 8px 24px rgba(0,0,0,.4)}
    .ask-in p{margin:0 0 16px;line-height:1.45}
    .ask-bt{display:flex;flex-wrap:wrap;justify-content:flex-end;gap:8px}
    .opt{padding:8px 16px;border-radius:8px;border:1px solid var(--divider-color,#3a3a3a);background:none;white-space:nowrap}
    .opt.main{background:var(--primary-color,#03a9f4);border-color:transparent;color:#fff}
    @media (max-width:600px){.ask-bt{flex-direction:column-reverse;align-items:stretch}}
    @media (max-width:600px){.val{display:none}.row{padding-left:calc(var(--d) * 14px + 2px)}}
  `;

  if (!customElements.get("eta-entity-editor")) customElements.define("eta-entity-editor", EtaEntityEditor);
})();
