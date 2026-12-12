/* ETA Heating – analytics tab of the plant card: energy signature, costs,
   consumption and deliveries. Loaded by the card when the tab is opened first;
   install() adds the methods to the card class and the texts to its labels. */

const LABELS = {
  de: {
    st_estimated: "Wärme berechnet aus Volllaststunden × Nennleistung (kein Wärmemengenzähler ausgewählt). Absolutwerte können abweichen, Heizgrenze und Verlauf sind belastbar.", st_what: "Jeder Punkt ist ein Tag: Tagesmittel der Außentemperatur gegen den Verbrauch. Die Kennlinie zeigt, wie viel die Anlage bei welcher Temperatur braucht. Ausreißer darüber oder darunter haben andere Ursachen, etwa Sonne, Wind, Warmwasser oder die Pufferladung.",
    st_x: "Außentemperatur (Tagesmittel)",
    st_y: "pro Tag",
    st_balance: "Heizgrenze",
    st_slope: "Pro Grad kälter",
    st_slope_txt: "Mehrverbrauch je Tag",
    st_base: "Grundlast",
    st_base_txt: "Warmwasser und Verluste, ohne Heizen",
    st_fit: "Genauigkeit",
    st_fit_txt: "des Verbrauchs erklärt die Außentemperatur",
    st_store: "Lager reicht bis",
    st_between: "wahrscheinlich zwischen",
    st_and: "und",
    st_recent: "letzte 30 Tage",
    st_older: "ältere Tage",
    st_curve: "Kennlinie",
    st_days: "Tage Verlauf",
    sv_sig: "Energiesignatur",
    sv_cost: "Kosten",
    sv_deliv: "Lieferungen",
    c_avg: "Durchschnittspreis",
    c_avg_txt: "aus {n} Lieferungen",
    c_total: "Alle Lieferungen",
    c_last: "Letzte Lieferung",
    c_add_txt: "Auch ältere Lieferungen nachtragen, vor allem die letzte vor Beginn des Verlaufs: Dann stimmen die Kosten von Anfang an.",
    c_nodeliv: "Noch keine Lieferung.",
    c_rescan: "Im Verlauf suchen",
    c_rescan_done: "Suche im Verlauf fertig: {n} Lieferungen gefunden oder wiederhergestellt.",
    sv_use: "Verbrauch",
    c_value: "Wert des Lagers",
    c_est: "Teilweise geschätzt: Für einen Teil des Brennstoffs ist kein Preis bekannt, etwa für den Vorrat, der schon vor Beginn des Verlaufs im Lager war, oder für Lieferungen ohne Preis. Dafür gilt der zeitlich nächste bekannte Preis. Trag die fehlenden Preise oder die Lieferung davor nach, dann wird es genau.",
    c_none: "Noch keine Kosten: trage bei einer Lieferung den Preis ein.",
    c_deliv: "Lieferungen",
    c_add: "Lieferung hinzufügen",
    c_kg: "Menge kg",
    c_eur: "Gesamtpreis", c_amount: "Menge", c_per_srm: "kg je srm",
    c_save: "Speichern",
    c_missing: "Preis fehlt",
    c_detected: "erkannt",
    c_del: "Löschen",
    c_del_ask: "Lieferung löschen?",
    c_admin: "Lieferungen kann nur ein Administrator ändern.",
    u_used: "Verbrauch",
    u_none: "Noch kein Monat mit Verbrauch.",
    u_partial: "unvollständiger Monat",
    u_prev: "Vorjahr",
    u_fit_q: "Passt der Verbrauch zur Energiesignatur?",
    u_fit_txt: "Die Energiesignatur zeigt, wie viel deine Anlage bei einer bestimmten Außentemperatur braucht. Liegt ein Monat darüber, wurde mehr verbraucht, als die Temperatur erklärt.",
    u_normal: "wie erwartet",
    u_more: "{p} % über der Energiesignatur",
    u_less: "{p} % unter der Energiesignatur",
    u_usual: "Kennlinie Energiesignatur",
    u_usual_tip: "laut Energiesignatur",
    u_how: "Berechnet aus der Energiesignatur der letzten 12 Monate mit der Außentemperatur jedes Tages.",
    s_missing: "An deiner Anlage gibt es passende Werte für die Auswertung, sie sind aber nicht ausgewählt:",
    s_pick: "Wähle sie im Entitäten-Editor aus (Listen-Schaltfläche, nur für Admins). Ab dann zeichnet Home Assistant den Verlauf auf.",
    s_collect: "Die Energiesignatur sammelt noch Daten: {days} Tage Verlauf, davon {heat} Heiztage.",
    s_ready: "Voraussichtlich ab {date} verfügbar.",
    s_summer: "Sie erscheint, sobald wieder geheizt wird.",
    s_lowfit: "Es gibt genug Verlauf, aber der Verbrauch folgt der Außentemperatur nicht deutlich genug, etwa wegen Solar, Holzofen oder viel Warmwasser. Die Prognose rechnet deshalb mit dem Vorjahr oder dem Durchschnitt.",
    s_nosource: "Deine Anlage liefert keinen Brennstoffverbrauch und keine Wärmemenge. Ohne einen dieser Zähler ist keine Auswertung möglich.",
    s_stock: "Für Lieferungen und Kosten fehlt der Lagervorrat: {name}. Wähle ihn im Entitäten-Editor aus.",
    r_consumption_total: "Pelletverbrauch gesamt", r_ash_used: "Verbrauch seit Aschebox leeren",
    r_energy_total: "Wärmemenge",
    r_outside: "Außentemperatur",
    r_stock: "Lagervorrat (für Lieferungen und Kosten)",
  },
  en: {
    st_estimated: "Heat computed from full-load hours × nominal power (no heat meter selected). Absolute values may differ, heating limit and course are reliable.", st_what: "Every dot is a day: daily mean outside temperature against consumption. The curve shows how much the plant needs at which temperature. Dots above or below it have other causes, such as sun, wind, hot water or charging the buffer.",
    st_x: "Outside temperature (daily mean)",
    st_y: "per day",
    st_balance: "Heating limit",
    st_slope: "Per degree colder",
    st_slope_txt: "extra consumption per day",
    st_base: "Base load",
    st_base_txt: "Hot water and losses, no heating",
    st_fit: "Accuracy",
    st_fit_txt: "of the consumption is explained by the outside temperature",
    st_store: "Store lasts until",
    st_between: "likely between",
    st_and: "and",
    st_recent: "last 30 days",
    st_older: "earlier days",
    st_curve: "curve",
    st_days: "days of history",
    sv_sig: "Energy signature",
    sv_cost: "Costs",
    sv_deliv: "Deliveries",
    c_avg: "Average price",
    c_avg_txt: "from {n} deliveries",
    c_total: "All deliveries",
    c_last: "Last delivery",
    c_add_txt: "Older deliveries can be added too, above all the last one before the history starts: then the costs are right from the beginning.",
    c_nodeliv: "No delivery yet.",
    c_rescan: "Search history",
    c_rescan_done: "History searched: {n} deliveries found or restored.",
    sv_use: "Consumption",
    c_value: "Value of the store",
    c_est: "Partly estimated: some of the fuel has no known price, e.g. the stock that was in the store before the history starts, or deliveries without price. They use the nearest known price. Add the missing prices or the delivery before, then it is exact.",
    c_none: "No costs yet: enter the price of a delivery.",
    c_deliv: "Deliveries",
    c_add: "Add delivery",
    c_kg: "Amount kg",
    c_eur: "Total price", c_amount: "Amount", c_per_srm: "kg per srm",
    c_save: "Save",
    c_missing: "price missing",
    c_detected: "detected",
    c_del: "Delete",
    c_del_ask: "Delete delivery?",
    c_admin: "Only an administrator can change deliveries.",
    u_used: "Consumption",
    u_none: "No month with consumption yet.",
    u_partial: "incomplete month",
    u_prev: "last year",
    u_fit_q: "Does the consumption fit the energy signature?",
    u_fit_txt: "The energy signature shows how much your plant needs at a given outside temperature. A month above it used more than the temperature explains.",
    u_normal: "as expected",
    u_more: "{p} % above the energy signature",
    u_less: "{p} % below the energy signature",
    u_usual: "energy signature curve",
    u_usual_tip: "by the energy signature",
    u_how: "Computed from the energy signature of the last 12 months with the outside temperature of every day.",
    s_missing: "Your plant has suitable values for the analytics, but they are not selected:",
    s_pick: "Select them in the entity editor (list button, admins only). From then on Home Assistant records the history.",
    s_collect: "The energy signature is still collecting data: {days} days of history, {heat} of them heating days.",
    s_ready: "Expected from {date}.",
    s_summer: "It appears as soon as heating starts again.",
    s_lowfit: "There is enough history, but the consumption does not follow the outside temperature clearly enough, e.g. because of solar, a wood stove or much hot water. The forecast therefore uses last year or the average.",
    s_nosource: "Your plant provides no fuel consumption and no heat amount. Without one of these counters no analytics are possible.",
    s_stock: "Deliveries and costs need the store level: {name}. Select it in the entity editor.",
    r_consumption_total: "Total pellet consumption", r_ash_used: "Consumption since emptying the ash box",
    r_energy_total: "Heat amount",
    r_outside: "Outside temperature",
    r_stock: "Store level (for deliveries and costs)",
  },
  it: {
    st_estimated: "Calore calcolato da ore a pieno carico × potenza nominale (nessun contatore di calore selezionato). I valori assoluti possono differire, limite di riscaldamento e andamento sono affidabili.", st_what: "Ogni punto è un giorno: temperatura esterna media giornaliera rispetto al consumo. La curva mostra quanto consuma l'impianto a quale temperatura. I punti sopra o sotto hanno altre cause, come sole, vento, acqua calda o la carica del puffer.",
    st_x: "Temperatura esterna (media giornaliera)",
    st_y: "al giorno",
    st_balance: "Limite di riscaldamento",
    st_slope: "Per grado in meno",
    st_slope_txt: "consumo extra al giorno",
    st_base: "Carico di base",
    st_base_txt: "Acqua calda e perdite, senza riscaldamento",
    st_fit: "Precisione",
    st_fit_txt: "del consumo è spiegato dalla temperatura esterna",
    st_store: "Deposito basta fino al",
    st_between: "probabilmente tra",
    st_and: "e",
    st_recent: "ultimi 30 giorni",
    st_older: "giorni precedenti",
    st_curve: "curva",
    st_days: "giorni di cronologia",
    sv_sig: "Firma energetica",
    sv_cost: "Costi",
    sv_deliv: "Consegne",
    c_avg: "Prezzo medio",
    c_avg_txt: "da {n} consegne",
    c_total: "Tutte le consegne",
    c_last: "Ultima consegna",
    c_add_txt: "Si possono aggiungere anche consegne precedenti, soprattutto l\'ultima prima dell\'inizio della cronologia: così i costi sono giusti dall\'inizio.",
    c_nodeliv: "Ancora nessuna consegna.",
    c_rescan: "Cerca nella cronologia",
    c_rescan_done: "Ricerca completata: {n} consegne trovate o ripristinate.",
    sv_use: "Consumo",
    c_value: "Valore del deposito",
    c_est: "In parte stimato: per una parte del combustibile il prezzo non è noto, ad es. per la scorta presente nel deposito prima dell'inizio della cronologia o per consegne senza prezzo. Si usa il prezzo noto più vicino. Inserisci i prezzi mancanti o la consegna precedente per un risultato esatto.",
    c_none: "Nessun costo ancora: inserisci il prezzo di una consegna.",
    c_deliv: "Consegne",
    c_add: "Aggiungi consegna",
    c_kg: "Quantità kg",
    c_eur: "Prezzo totale", c_amount: "Quantità", c_per_srm: "kg per msr",
    c_save: "Salva",
    c_missing: "prezzo mancante",
    c_detected: "rilevata",
    c_del: "Elimina",
    c_del_ask: "Eliminare la consegna?",
    c_admin: "Solo un amministratore può modificare le consegne.",
    u_used: "Consumo",
    u_none: "Ancora nessun mese con consumo.",
    u_partial: "mese incompleto",
    u_prev: "anno precedente",
    u_fit_q: "Il consumo corrisponde alla firma energetica?",
    u_fit_txt: "La firma energetica mostra quanto consuma il tuo impianto a una certa temperatura esterna. Un mese sopra di essa ha consumato più di quanto spiega la temperatura.",
    u_normal: "come previsto",
    u_more: "{p} % sopra la firma energetica",
    u_less: "{p} % sotto la firma energetica",
    u_usual: "curva firma energetica",
    u_usual_tip: "secondo la firma energetica",
    u_how: "Calcolato dalla firma energetica degli ultimi 12 mesi con la temperatura esterna di ogni giorno.",
    s_missing: "Il tuo impianto ha valori adatti per l'analisi, ma non sono selezionati:",
    s_pick: "Selezionali nell'editor delle entità (pulsante elenco, solo amministratori). Da allora Home Assistant registra la cronologia.",
    s_collect: "La firma energetica sta ancora raccogliendo dati: {days} giorni di cronologia, di cui {heat} giorni di riscaldamento.",
    s_ready: "Prevista dal {date}.",
    s_summer: "Compare appena si riprende a riscaldare.",
    s_lowfit: "La cronologia è sufficiente, ma il consumo non segue abbastanza la temperatura esterna, ad es. per solare, stufa a legna o molta acqua calda. La previsione usa quindi l'anno scorso o la media.",
    s_nosource: "Il tuo impianto non fornisce né un consumo di combustibile né una quantità di calore. Senza uno di questi contatori l'analisi non è possibile.",
    s_stock: "Per consegne e costi manca il livello del deposito: {name}. Selezionalo nell'editor delle entità.",
    r_consumption_total: "Consumo pellet totale", r_ash_used: "Consumo dallo svuotamento del cassetto cenere",
    r_energy_total: "Quantità di calore",
    r_outside: "Temperatura esterna",
    r_stock: "Livello deposito (per consegne e costi)",
  },
};

const CSS = `
  .stc{flex:none;display:flex;flex-direction:column;gap:8px}
  .stc svg{background:#1b1b1b;border:1px solid #3b3b3b;border-radius:14px}
  .stc .gl{stroke:#2e2e2e;stroke-width:1}.stc .ax{fill:#999;font-size:20px}.stc .al{fill:#bbb;font-size:20px}
  .stc .po{fill:#8a8a8a;opacity:.45}.stc .pr{fill:#ffc400;stroke:#111;stroke-width:1.5}
  .stc circle{cursor:default}.stc circle:hover{opacity:1;stroke:#fff;stroke-width:2}
  .stc [data-tip]:hover{filter:brightness(1.25)}
  .stc .tip{pointer-events:none}.stc .tip rect{fill:#0d0d0d;stroke:#ffc400;stroke-width:1.5;opacity:.96}
  .stc .tip text{fill:#f2f2f2;font-size:19px}
  .stc .cl{fill:none;stroke:#ff7a1a;stroke-width:5;stroke-linejoin:round;stroke-linecap:round}
  .stc .bl{stroke:#ff7a1a;stroke-width:2;stroke-dasharray:8 7;opacity:.8}.stc .bt{fill:#ff9a4a;font-size:21px;font-weight:600}
  .stlg{display:flex;gap:26px;font-size:18px;color:#bbb;padding-left:6px}.stlg span{display:flex;align-items:center;gap:8px}
  .stlg .n{margin-left:auto;color:#888}
  .stlg i{display:inline-block;width:14px;height:14px;border-radius:50%}.stlg .lr{background:#ffc400}.stlg .lo{background:#8a8a8a}
  .stlg .lc{width:26px;height:5px;border-radius:3px;background:#ff7a1a}
  .sts{flex:1;display:flex;flex-direction:column;gap:16px;min-width:0}
  .stt{background:#1b1b1b;border:1px solid #3b3b3b;border-radius:14px;padding:14px 20px;
    box-shadow:inset 0 1px 0 rgba(255,255,255,.05),0 6px 16px rgba(0,0,0,.5)}
  .stt .h{font-size:18px;color:#aaa}.stt .v{font-size:34px;font-weight:600;color:#ffc400;margin:4px 0}
  .stt .x{font-size:17px;color:#bbb;line-height:1.35}
  .stt.fc{border-color:#ffc400}
  .stw{flex-wrap:wrap;align-content:flex-start}
  .stnav{flex:0 0 100%;display:flex;gap:8px;margin-bottom:-8px}
  .stnav button{font:inherit;font-size:20px;font-weight:600;color:#ddd;background:#1b1b1b;border:1px solid #444;border-radius:9px;padding:7px 20px;cursor:pointer}
  .stnav button.act{color:#ffc400;border-color:#ffc400;background:#2b2610}
  .stbody{flex:0 0 100%;display:flex;gap:26px;min-height:0}
  .stmsg.sm{margin:40px auto;font-size:20px}
  .stmsg.left{text-align:left}.stmsg ul{margin:14px 0;padding-left:28px}.stmsg li{margin:6px 0}.stmsg b{color:#ffc400;font-weight:600}
  .stnote{font-size:16px;color:#aaa;max-width:980px}
  .stc .bar{fill:#ffc400}.stc .bar.part{fill:#ffc400;opacity:.45}.stc .ref{stroke:#ff7a1a;stroke-width:5;stroke-linecap:round}
  .stlg .lb{border-radius:3px;background:#ffc400}
  .stc .pv{fill:none;stroke:#5aa9ff;stroke-width:3;stroke-dasharray:9 6;stroke-linejoin:round}
  .stc .pvd{fill:#5aa9ff;stroke:#111;stroke-width:1.5}
  .stlg .lp{width:26px;height:4px;border-radius:2px;background:#5aa9ff}
  .ctiles{display:grid;grid-template-columns:1fr 1fr;gap:16px}
  .dlist{flex:1;display:flex;flex-direction:column;gap:16px;min-width:0}
  .dlist .stt.dl{max-height:none;overflow-y:auto;flex:1}
  .drow label{display:flex;align-items:center;gap:6px;font-size:14px;color:#999}
  .drow .miss{font-style:normal;color:#ff9a4a}
  .dlh{display:flex;align-items:center;justify-content:space-between}
  .stw .rescan{font:inherit;font-size:15px;color:#ddd;background:#2a2a2a;border:1px solid #555;border-radius:7px;padding:5px 12px;cursor:pointer}
  .ctiles .stt .v{font-size:28px}
  .stt.dl{display:flex;flex-direction:column;gap:8px;overflow-y:auto;max-height:560px}
  .stbody{flex:1 1 auto}
  .drow{display:flex;align-items:center;gap:10px;font-size:17px;padding:6px 0;border-bottom:1px solid #2c2c2c}
  .drow .dd{width:170px}.drow .dk{width:90px;text-align:right}.drow .dt{flex:1;font-size:14px;color:#999}
  .stw input{font:inherit;font-size:16px;color:#eee;background:#111;border:1px solid #444;border-radius:7px;padding:5px 8px;width:110px}
  .stw input[type=date]{width:150px}
  .stw .dsave,.stw .na-save,.stw .ddel{font:inherit;font-size:15px;color:#1a1a1a;background:#ffc400;border:0;border-radius:7px;padding:6px 12px;cursor:pointer}
  .stw .ddel{background:#3a3a3a;color:#ddd}
  .dadd{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-top:8px;font-size:16px}.dadd b{flex:0 0 100%;color:#aaa;font-weight:500}
  .urow{display:flex;justify-content:space-between;font-size:19px;padding:6px 0;border-bottom:1px solid #2c2c2c}
  .urow b{font-weight:600}.urow b.up{color:#ff7a1a}.urow b.dn{color:#5fd068}
  .urow i{font-style:normal;font-size:15px;color:#999;margin-left:6px}
  .stt .x.how{margin-top:12px;font-size:15px;color:#999}
  .stt .h.big{font-size:21px;color:#eee;font-weight:600}
`;

// helpers of the card, set by install()
let esc;
let H;

const METHODS = {
    _renderStats(box) {
      if (!box) return;
      // the styles of the tab go into the card once per build
      const root = this.shadowRoot;
      if (root && !root.querySelector("style.eta-an")) {
        const style = document.createElement("style");
        style.className = "eta-an";
        style.textContent = this._analyticsCss;
        root.appendChild(style);
      }
      const d = this._stats && this._stats.data;
      const views = ["sig"];
      if (d && d.deliveries) views.push("cost");
      if (d && d.months && d.months.length) views.push("use");
      if (d && d.deliveries) views.push("deliv");
      const view = views.includes(this._statsView) ? this._statsView : views[0];
      const nav = views.length > 1 ? `<div class="stnav">${views.map((v) => `<button data-v="${v}" class="${v === view ? "act" : ""}">${this._t(`sv_${v}`)}</button>`).join("")}</div>` : "";
      const body = view === "sig" ? (d && d.signature ? this._statsHtml(d.signature) : this._statusHtml(d && d.status)) : view === "cost" ? this._costHtml(d) : view === "deliv" ? this._delivHtml(d) : this._useHtml(d);
      box.innerHTML = `${nav}<div class="stbody">${body}</div>`;
      box.querySelectorAll(".stnav button").forEach((b) => b.addEventListener("click", () => {
        this._statsView = b.dataset.v;
        this._renderStats(box);
      }));
      if (view === "deliv") this._bindCost(box);
      this._bindTips(box);
    },

    // why there is no energy signature yet, and what to do
    _statusHtml(st) {
      const fill = (txt, map) => txt.replace(/\{(\w+)\}/g, (m, k) => (k in map ? map[k] : m));
      if (!st) return `<div class="stmsg">${this._t("st_none")}</div>`;
      if (st.state === "missing") {
        const list = st.missing
          .map((m) => `<li><b>${esc(this._t(`r_${m.role}`))}</b>${m.name ? `: ${esc(m.name)}` : ""}</li>`).join("");
        return `<div class="stmsg left">${this._t("s_missing")}<ul>${list}</ul>${this._t("s_pick")}</div>`;
      }
      if (st.state === "no_source") return `<div class="stmsg">${this._t("s_nosource")}</div>`;
      if (st.state === "low_fit") return `<div class="stmsg">${this._t("s_lowfit")}</div>`;
      const days = fill(this._t("s_collect"), { days: st.days || 0, heat: st.heating_days || 0 });
      const when = st.ready ? fill(this._t("s_ready"), { date: this._date(st.ready) }) : this._t("s_summer");
      return `<div class="stmsg">${days}<br>${when}</div>`;
    },

    // tooltips in the charts: drawn into the SVG at once (the browser's own title
    // tooltip waits a few seconds and does not show on touch)
    _bindTips(box) {
      box.querySelectorAll(".stc svg").forEach((svg) => {
        const NS = "http://www.w3.org/2000/svg";
        const tip = document.createElementNS(NS, "g");
        tip.setAttribute("class", "tip");
        const bg = document.createElementNS(NS, "rect");
        const tx = document.createElementNS(NS, "text");
        tip.append(bg, tx);
        const vb = svg.viewBox.baseVal;
        const show = (el) => {
          if (!el || !el.dataset || !el.dataset.tip) { tip.remove(); return; }
          svg.appendChild(tip);
          tx.textContent = el.dataset.tip;
          const r = el.getBBox();
          const w = tx.getComputedTextLength() + 24;
          let x = r.x + r.width / 2 - w / 2;
          x = Math.max(4, Math.min(vb.width - w - 4, x));
          const y = r.y > 60 ? r.y - 46 : r.y + r.height + 10;
          bg.setAttribute("x", x); bg.setAttribute("y", y); bg.setAttribute("width", w); bg.setAttribute("height", 36); bg.setAttribute("rx", 8);
          tx.setAttribute("x", x + 12); tx.setAttribute("y", y + 25);
        };
        svg.addEventListener("pointerover", (e) => show(e.target.closest("[data-tip]")));
        svg.addEventListener("pointerleave", () => tip.remove());
      });
    },

    _num(v, dec) {
      return Number(v).toLocaleString(this._lang(), { minimumFractionDigits: dec, maximumFractionDigits: dec });
    },

    _date(iso, opts) {
      return new Date(`${iso}T12:00:00`).toLocaleDateString(this._lang(), opts || { day: "numeric", month: "long", year: "numeric" });
    },

    // extra canvas height in the sidebar panel (taller window than 1600:860)
    _extra() {
      return Math.max(0, (this._ch || H) - H);
    },

    // whole amounts for chart axes ("250 €")
    _money0(v, cur) {
      try {
        return Number(v).toLocaleString(this._lang(), { style: "currency", currency: cur || "EUR", maximumFractionDigits: 0 });
      } catch (err) {
        return `${this._num(v, 0)} ${cur || ""}`;
      }
    },

    _money(v, cur) {
      try {
        return Number(v).toLocaleString(this._lang(), { style: "currency", currency: cur || "EUR", maximumFractionDigits: v >= 1000 ? 0 : 2 });
      } catch (err) {
        return `${this._num(v, 2)} ${cur || ""}`;
      }
    },

    // bars per month (SVG); bars: [{label, v, ref, prev, cls}]: optional reference mark
    // (expected from weather) and last year as a line
    _bars(bars, fmt, W = 1000, Hh = 560, axisFmt = fmt) {
      const L = 110, R = 20, T = 24, B = 70;
      const maxRaw = Math.max(1, ...bars.map((b) => Math.max(b.v || 0, b.ref || 0, b.prev || 0)));
      const step = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000].find((s) => maxRaw / s <= 6) || 5000;
      const max = Math.ceil(maxRaw / step) * step;
      const Y = (v) => T + (1 - v / max) * (Hh - T - B);
      const bw = (W - L - R) / bars.length;
      let g = "";
      for (let y = 0; y <= max; y += step) g += `<line x1="${L}" x2="${W - R}" y1="${Y(y)}" y2="${Y(y)}" class="gl"/><text x="${L - 12}" y="${Y(y) + 7}" class="ax" text-anchor="end">${axisFmt(y)}</text>`;
      bars.forEach((b, i) => {
        const x = L + i * bw;
        if (b.v != null) g += `<rect x="${x + bw * 0.18}" y="${Y(b.v)}" width="${bw * 0.64}" height="${Y(0) - Y(b.v)}" rx="5" class="${b.cls || "bar"}" data-tip="${esc(`${b.label}: ${fmt(b.v)}${b.tip || ""}`)}"></rect>`;
        if (b.ref != null) g += `<line x1="${x + bw * 0.1}" x2="${x + bw * 0.9}" y1="${Y(b.ref)}" y2="${Y(b.ref)}" class="ref"/>`;
        g += `<text x="${x + bw / 2}" y="${Hh - B + 30}" class="ax" text-anchor="middle">${b.label}</text>`;
      });
      // last year: line through the months that have a value, broken at gaps
      let seg = [];
      const flush = () => {
        if (seg.length > 1) g += `<polyline class="pv" points="${seg.join(" ")}"/>`;
        seg = [];
      };
      bars.forEach((b, i) => {
        if (b.prev == null) { flush(); return; }
        const cx = L + i * bw + bw / 2;
        seg.push(`${cx.toFixed(1)},${Y(b.prev).toFixed(1)}`);
        g += `<circle cx="${cx.toFixed(1)}" cy="${Y(b.prev).toFixed(1)}" r="6" class="pvd" data-tip="${esc(`${this._t("u_prev")} ${b.label}: ${fmt(b.prev)}${b.unit ? ` ${b.unit}` : ""}`)}"></circle>`;
      });
      flush();
      return `<svg viewBox="0 0 ${W} ${Hh}" width="${W}" height="${Hh}">${g}</svg>`;
    },

    // unit of deliveries and costs: kg (prices per t) or rm of log wood (prices per rm)
    _fuel(d) {
      const rm = d.fuel_unit === "rm";
      return {
        unit: rm ? "rm" : "kg",
        price: (perUnit) => (rm ? perUnit : perUnit * 1000),
        priceUnit: rm ? "/rm" : "/t",
        total: (amount) => (rm ? `${this._num(amount, 1)} rm` : `${this._num(amount / 1000, 1)} t`),
      };
    },

    // amount of a delivery as entered: "40 srm (10.000 kg)", "3,5 rm", "3.800 kg"
    _amount(x, d) {
      const f = this._fuel(d);
      const short = (v) => Number(v).toLocaleString(this._lang(), { maximumFractionDigits: 1 });
      if (x.unit === "srm" && x.amount) return `${short(x.amount)} srm (${this._num(x.kg, 0)} kg)`;
      return `${short(x.kg)} ${f.unit}`;
    },

    _costHtml(d) {
      const plant = this._topo.plant || {};
      const st = (k) => (this._valid(plant[k]) ? Number(this._hass.states[plant[k]].state) : null);
      const cur = d.currency;
      const tile = (h, v, x) => `<div class="stt"><div class="h">${h}</div><div class="v">${v}</div>${x ? `<div class="x">${x}</div>` : ""}</div>`;
      const priced = [...(d.deliveries || [])].filter((x) => x.source !== "ignored" && x.price_per_kg).sort((a, b) => (a.day < b.day ? 1 : -1));
      const last = priced[0];
      const avg = st("price_avg");
      const f = this._fuel(d);
      const now = new Date();
      const tiles = [
        st("cost_month") != null ? tile(now.toLocaleDateString(this._lang(), { month: "long", year: "numeric" }), this._money(st("cost_month"), cur)) : "",
        st("cost_year") != null ? tile(String(now.getFullYear()), this._money(st("cost_year"), cur)) : "",
        avg != null ? tile(this._t("c_avg"), `${this._money(f.price(avg), cur)}${f.priceUnit}`, this._t("c_avg_txt").replace("{n}", priced.length)) : "",
        priced.length ? tile(this._t("c_total"), this._money(priced.reduce((a, x) => a + x.price, 0), cur),
          `${this._t("c_avg_txt").replace("{n}", priced.length)} · ${f.total(priced.reduce((a, x) => a + x.kg, 0))}`) : "",
        last ? tile(this._t("c_last"), `${this._money(f.price(last.price_per_kg), cur)}${f.priceUnit}`, `${this._date(last.day)} · ${this._amount(last, d)}`) : "",
        st("stock_value") != null ? tile(this._t("c_value"), this._money(st("stock_value"), cur)) : "",
      ].join("");
      const months = (d.months || []).filter((m) => m.cost != null);
      const chart = months.length
        ? this._bars(months.map((m) => ({ label: this._date(`${m.month}-15`, { month: "short" }), v: m.cost, prev: m.prev_cost })), (v) => this._money(v, cur), 1000, 560 + this._extra(), (v) => this._money0(v, cur))
          + (months.some((m) => m.prev_cost != null) ? `<div class="stlg"><span><i class="lb"></i>${this._t("sv_cost")}</span><span><i class="lp"></i>${this._t("u_prev")}</span></div>` : "")
        : `<div class="stmsg sm">${this._t("c_none")}</div>`;
      const noStock = ((d.status && d.status.missing) || []).find((m) => m.role === "stock");
      const stockHint = noStock ? `<div class="stnote">${this._t("s_stock").replace("{name}", esc(noStock.name || ""))}</div>` : "";
      return `<div class="stc">${chart}${d.costs_estimated ? `<div class="stnote">${this._t("c_est")}</div>` : ""}${stockHint}</div>
        <div class="sts"><div class="ctiles">${tiles}</div></div>`;
    },

    // deliveries: list, change amount and price, add older ones (admins only)
    _delivHtml(d) {
      const cur = d.currency;
      const f = this._fuel(d);
      const admin = !!(this._hass.user && this._hass.user.is_admin);
      const step = f.unit === "rm" ? "0.1" : "1";
      const list = [...d.deliveries].filter((x) => x.source !== "ignored").sort((a, b) => (a.day < b.day ? 1 : -1));
      const rows = list.map((x) => `
        <div class="drow" data-id="${x.id}"><span class="dd">${this._date(x.day)}</span>
        ${admin ? `<label>${f.unit}<input class="dkg" type="number" min="0.1" step="${step}" value="${x.kg}"></label><label>${this._t("c_eur")}<input class="dp" type="number" min="0" step="0.01" value="${x.price ?? ""}" placeholder="${this._t("c_missing")}"></label>`
          : `<span class="dk">${this._amount(x, d)}</span><span class="dk">${x.price != null ? this._money(x.price, cur) : this._t("c_missing")}</span>`}
        <span class="dt">${x.price_per_kg ? `${this._money(f.price(x.price_per_kg), cur)}${f.priceUnit}` : `<i class="miss">${this._t("c_missing")}</i>`}${x.unit === "srm" && x.amount ? `<br>${Number(x.amount).toLocaleString(this._lang(), { maximumFractionDigits: 1 })} srm` : ""}${x.source === "detected" ? `<br>${this._t("c_detected")}` : ""}</span>
        ${admin ? `<button class="dsave">${this._t("c_save")}</button><button class="ddel" title="${this._t("c_del")}">✕</button>` : ""}</div>`).join("");
      // wood chips are bought in srm: amount in srm and kg per srm (remembered)
      const chips = d.fuel_source === "ash_used";
      const perSrm = Number(localStorage.getItem("eta-kg-per-srm")) || 250;
      const unitPick = chips
        ? `<select class="na-unit"><option value="kg">kg</option><option value="srm" selected>srm</option></select><label class="na-f">${this._t("c_per_srm")}<input class="na-per" type="number" min="1" step="1" value="${perSrm}"></label>`
        : `<span>${f.unit}</span>`;
      const add = admin
        ? `<div class="stt dadd"><div class="h">${this._t("c_add")}</div><div class="x">${this._t("c_add_txt")}</div><div class="drow"><input class="na-day" type="date" value="${new Date().toISOString().slice(0, 10)}"><label>${this._t("c_amount")}<input class="na-kg" type="number" min="0.1" step="${chips ? "0.1" : step}"></label>${unitPick}<label>${this._t("c_eur")}<input class="na-eur" type="number" min="0" step="0.01"></label><button class="na-save">${this._t("c_save")}</button></div></div>`
        : `<div class="stnote">${this._t("c_admin")}</div>`;
      const scan = admin && d.fuel_unit === "kg" && !chips ? `<button class="rescan">${this._t("c_rescan")}</button>` : "";
      return `<div class="dlist">${add}<div class="stt dl"><div class="h dlh">${this._t("c_deliv")}${scan}</div>${this._scanMsg ? `<div class="x">${this._scanMsg}</div>` : ""}${rows || `<div class="x">${this._t("c_nodeliv")}</div>`}</div></div>`;
    },

    _bindCost(box) {
      const entry = this._topo.entry_id;
      const save = async (payload) => {
        try {
          const data = await this._hass.callWS({ type: "eta_webservices/delivery/save", entry_id: entry, ...payload });
          this._stats = { entry, at: Date.now(), data };
        } catch (err) {
          window.alert(err.message || err);
        }
        this._renderStats(box);
      };
      box.querySelectorAll(".drow").forEach((row) => {
        const x = this._stats.data.deliveries.find((dd) => dd.id === row.dataset.id);
        const btn = row.querySelector(".dsave");
        if (btn) btn.addEventListener("click", () => {
          const v = row.querySelector(".dp").value;
          const kg = Number(row.querySelector(".dkg").value);
          if (!(kg > 0)) return;
          // the amount in the fuel unit changed: the entered srm no longer apply
          const keep = x.unit === "srm" && x.kg === kg;
          save({ delivery_id: x.id, day: x.day, kg, price: v === "" ? null : Number(v), unit: keep ? x.unit : null, amount: keep ? x.amount : null });
        });
        const del = row.querySelector(".ddel");
        if (del) del.addEventListener("click", async () => {
          if (!window.confirm(this._t("c_del_ask"))) return;
          try {
            const data = await this._hass.callWS({ type: "eta_webservices/delivery/delete", entry_id: entry, delivery_id: x.id });
            this._stats = { entry, at: Date.now(), data };
          } catch (err) {
            window.alert(err.message || err);
          }
          this._renderStats(box);
        });
      });
      const rescan = box.querySelector(".rescan");
      if (rescan) rescan.addEventListener("click", async () => {
        rescan.disabled = true;
        try {
          const data = await this._hass.callWS({ type: "eta_webservices/delivery/rescan", entry_id: entry });
          this._stats = { entry, at: Date.now(), data };
          this._scanMsg = this._t("c_rescan_done").replace("{n}", data.found);
        } catch (err) {
          window.alert(err.message || err);
        }
        this._renderStats(box);
      });
      const pick = box.querySelector(".na-unit");
      if (pick) pick.addEventListener("change", () => { box.querySelector(".na-f").style.display = pick.value === "srm" ? "" : "none"; });
      const add = box.querySelector(".na-save");
      if (add) add.addEventListener("click", () => {
        const day = box.querySelector(".na-day").value;
        const amount = Number(box.querySelector(".na-kg").value);
        const eur = box.querySelector(".na-eur").value;
        if (!day || !(amount > 0)) return;
        const pick = box.querySelector(".na-unit");
        const price = eur === "" ? null : Number(eur);
        if (pick && pick.value === "srm") {
          const per = Number(box.querySelector(".na-per").value) || 250;
          localStorage.setItem("eta-kg-per-srm", String(per));
          save({ day, kg: Math.round(amount * per), price, unit: "srm", amount });
        } else {
          save({ day, kg: amount, price });
        }
      });
    },

    _useHtml(d) {
      const u = d.unit;
      const months = d.months || [];
      if (!months.length) return `<div class="stmsg">${this._t("u_none")}</div>`;
      const fmt = (v) => this._num(v, 0);
      const chart = this._bars(months.map((m) => {
        const full = m.days >= 28;
        const temp = m.temp != null ? ` · Ø ${this._num(m.temp, 1)} °C` : "";
        const usual = m.expected ? ` · ${this._t("u_usual_tip")}: ${fmt(m.expected)} ${u}` : "";
        const wood = d.kwh_per_rm ? ` · ≈ ${this._num(m.used / d.kwh_per_rm, 1)} rm` : "";
        return { label: this._date(`${m.month}-15`, { month: "short" }), v: m.used, ref: m.expected, prev: m.prev_used, unit: u, cls: full ? "bar" : "bar part", tip: ` ${u}${wood}${temp}${usual}${full ? "" : ` · ${this._t("u_partial")}`}` };
      }), fmt, 1000, 600 + this._extra());
      const legend = `<div class="stlg"><span><i class="lb"></i>${this._t("u_used")} (${u})</span>${months.some((m) => m.expected) ? `<span><i class="lc"></i>${this._t("u_usual")}</span>` : ""}${months.some((m) => m.prev_used != null) ? `<span><i class="lp"></i>${this._t("u_prev")}</span>` : ""}</div>`;
      // does the consumption fit the outside temperature of the month?
      const rows = months.filter((m) => m.expected && m.days >= 28).slice(-6).reverse().map((m) => {
        const pct = Math.round((m.used / m.expected - 1) * 100);
        const verdict = Math.abs(pct) <= 5 ? this._t("u_normal") : this._t(pct > 0 ? "u_more" : "u_less").replace("{p}", Math.abs(pct));
        return `<div class="urow"><span>${this._date(`${m.month}-15`, { month: "long" })}${m.temp != null ? ` <i>Ø ${this._num(m.temp, 1)} °C</i>` : ""}</span><b class="${pct > 5 ? "up" : pct < -5 ? "dn" : ""}">${verdict}</b></div>`;
      }).join("");
      const fit = rows ? `<div class="stt"><div class="h big">${this._t("u_fit_q")}</div><div class="x">${this._t("u_fit_txt")}</div>${rows}<div class="x how">${this._t("u_how")}</div></div>` : "";
      return `<div class="stc">${chart}${legend}</div><div class="sts">${fit}</div>`;
    },

    _statsHtml(d) {
      if (!d || !d.points || !d.points.length) return `<div class="stmsg">${this._t("st_none")}</div>`;
      // chart height leaves room for the view buttons
      const lang = this._lang();
      const num = (v, dec) => Number(v).toLocaleString(lang, { minimumFractionDigits: dec, maximumFractionDigits: dec });
      const date = (iso) => new Date(`${iso}T12:00:00`).toLocaleDateString(lang, { day: "numeric", month: "long", year: "numeric" });
      const u = d.unit;
      // chart area in canvas pixels
      const CW = 1000, CH = 610 + this._extra(), L = 90, R = 30, T = 30, B = 80;
      const ts = d.points.map((p) => p[1]);
      const ys = d.points.map((p) => p[2]);
      const xmin = Math.floor(Math.min(...ts, d.balance - 20) / 5) * 5;
      const xmax = Math.ceil(Math.max(...ts, d.balance + 5) / 5) * 5;
      const curve = (t) => d.base + d.slope * Math.max(0, d.balance - t);
      const ymaxRaw = Math.max(...ys, curve(xmin));
      const step = [1, 2, 5, 10, 20, 50, 100, 200, 500].find((s) => ymaxRaw / s <= 8) || 1000;
      const ymax = Math.ceil(ymaxRaw / step) * step;
      const X = (t) => L + ((t - xmin) / (xmax - xmin)) * (CW - L - R);
      const Y = (y) => T + (1 - y / ymax) * (CH - T - B);
      const last = d.points[d.points.length - 1][0];
      const cut = new Date(new Date(`${last}T12:00:00`).getTime() - 30 * 86400000).toISOString().slice(0, 10);
      let g = "";
      for (let y = 0; y <= ymax; y += step) {
        g += `<line x1="${L}" x2="${CW - R}" y1="${Y(y)}" y2="${Y(y)}" class="gl"/><text x="${L - 12}" y="${Y(y) + 7}" class="ax" text-anchor="end">${num(y, 0)}</text>`;
      }
      for (let t = xmin; t <= xmax; t += 5) {
        g += `<line x1="${X(t)}" x2="${X(t)}" y1="${T}" y2="${CH - B}" class="gl"/><text x="${X(t)}" y="${CH - B + 32}" class="ax" text-anchor="middle">${num(t, 0)}°</text>`;
      }
      const old = d.points.filter((p) => p[0] < cut), recent = d.points.filter((p) => p[0] >= cut);
      // hovering a day shows its date and values
      const dot = (p, r, cls) => `<circle cx="${X(p[1]).toFixed(1)}" cy="${Y(p[2]).toFixed(1)}" r="${r}" class="${cls}" data-tip="${esc(`${date(p[0])} · ${num(p[1], 1)} °C · ${num(p[2], 1)} ${u}`)}"></circle>`;
      const dots = old.map((p) => dot(p, 5, "po")).join("") + recent.map((p) => dot(p, 7, "pr")).join("");
      const line = `<polyline class="cl" points="${X(xmin)},${Y(curve(xmin))} ${X(d.balance)},${Y(d.base)} ${X(xmax)},${Y(d.base)}"/>`;
      const bal = `<line x1="${X(d.balance)}" x2="${X(d.balance)}" y1="${T}" y2="${CH - B}" class="bl"/>`
        + `<text x="${X(d.balance) + 10}" y="${T + 26}" class="bt">${this._t("st_balance")} ${num(d.balance, 1)} °C</text>`;
      const svg = `<svg viewBox="0 0 ${CW} ${CH}" width="${CW}" height="${CH}">${g}${dots}${line}${bal}
        <text x="${(L + CW - R) / 2}" y="${CH - 14}" class="al" text-anchor="middle">${this._t("st_x")}</text>
        <text x="22" y="${(T + CH - B) / 2}" class="al" text-anchor="middle" transform="rotate(-90 22 ${(T + CH - B) / 2})">${u} ${this._t("st_y")}</text></svg>`;
      const legend = `<div class="stlg"><span><i class="lr"></i>${this._t("st_recent")}</span><span><i class="lo"></i>${this._t("st_older")}</span><span><i class="lc"></i>${this._t("st_curve")}</span><span class="n">${d.days} ${this._t("st_days")}</span></div>`;
      const tile = (h, v, txt) => `<div class="stt"><div class="h">${h}</div><div class="v">${v}</div>${txt ? `<div class="x">${txt}</div>` : ""}</div>`;
      const f = d.forecast;
      const store = f ? `<div class="stt fc"><div class="h">${this._t("st_store")}</div><div class="v">${date(f.date)}</div>${f.early && f.late
        ? `<div class="x">${this._t("st_between")} ${date(f.early)} ${this._t("st_and")} ${date(f.late)}</div>` : ""}</div>` : "";
      // forecast across, the four values in two columns (fits the 860 px canvas)
      return `<div class="stc">${svg}${legend}</div><div class="sts">
        ${store}
        <div class="ctiles">
        ${tile(this._t("st_balance"), `${num(d.balance, 1)} °C`, "")}
        ${tile(this._t("st_slope"), `+${num(d.slope, u === "kg" ? 2 : 1)} ${u}`, this._t("st_slope_txt"))}
        ${tile(this._t("st_base"), `${num(d.base, 1)} ${u}/d`, this._t("st_base_txt"))}
        ${tile(this._t("st_fit"), `${num(d.r2 * 100, 0)} %`, this._t("st_fit_txt"))}
        </div>
        <div class="stnote">${this._t("st_what")}${d.estimated ? `<br><br>${this._t("st_estimated")}` : ""}</div>
      </div>`;
    },
};

export function install(Card, ctx) {
  ({ esc, H } = ctx);
  for (const [lang, labels] of Object.entries(LABELS)) {
    ctx.labels[lang] = Object.assign(ctx.labels[lang] || {}, labels);
  }
  Object.assign(Card.prototype, METHODS);
  Card.prototype._analyticsCss = CSS;
}
