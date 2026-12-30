/* ETA Heating – analytics tab of the plant card: energy signature, costs,
   consumption and deliveries. Loaded by the card when the tab is opened first;
   install() adds the methods to the card class and the texts to its labels. */

const LABELS = {
  de: {
    r_wood_fullload: "Volllaststunden Stückholz",
    u_pellets: "Pellets",
    u_wood: "Stückholz als Pellets",
    st_only: "nur mit Pellets",
    tw_head: "Stückholz",
    tw_meter: "Pellets je Volllaststunde, aus dem Wärmemengenzähler",
    tw_learned: "Pellets je Volllaststunde, aus dem Verlauf gelernt",
    tw_nominal: "Pellets je Volllaststunde, aus der Nennleistung geschätzt",
    tw_help: "<b>Twin (Pellets und Stückholz):</b> Eine gemeinsame Kennlinie für das Haus. Der Verbrauch ist die Summe aus gemessenen Pellets und Stückholz, umgerechnet in die Pelletsmenge mit derselben Wärme.<br><br>Wie viel eine Volllaststunde Stückholz ersetzt, kommt aus dem Wärmemengenzähler oder wird aus dem Verlauf gelernt: Bei gleicher Außentemperatur braucht das Haus gleich viel Wärme, egal womit geheizt wird. Bis genug Daten vorliegen, gilt ein Richtwert aus der Nennleistung.<br><br>Jeder Punkt ist ein Mittel über 7 Tage, da Stückholz in Schüben brennt und der Puffer die Wärme auf die folgenden Tage verteilt.",
    st_balance: "Heizgrenze",
    st_store: "Lager reicht bis",
    st_recent: "letzte 30 Tage",
    st_older: "ältere Tage",
    st_curve: "Kennlinie",
    st_days: "Tage Historie",
    sv_sig: "Energiesignatur",
    sv_cost: "Kosten",
    sv_deliv: "Lieferungen",
    c_avg: "Durchschnittspreis",
    c_avg_txt: "aus {n} Lieferungen",
    c_total: "Alle Lieferungen",
    c_last: "Letzte Lieferung",
    c_nodeliv: "Noch keine Lieferung.",
    c_rescan: "In der Historie suchen",
    c_rescan_done: "Suche in der Historie fertig: {n} Lieferungen gefunden oder wiederhergestellt.",
    sv_use: "Verbrauch",
    c_est: "Teilweise geschätzt.",
    c_none: "Noch keine Kosten: trage bei einer Lieferung den Preis ein.",
    c_deliv: "Lieferungen",
    c_add: "Lieferung hinzufügen",
    c_eur: "Gesamtpreis", c_amount: "Menge", c_per_srm: "kg je srm",
    c_save: "Speichern",
    c_missing: "Preis fehlt",
    c_detected: "erkannt",
    c_del: "Löschen",
    c_del_ask: "Lieferung löschen?",
    c_admin: "Lieferungen kann nur ein Administrator ändern.",
    u_used: "Verbrauch",
    u_none: "Der Verbrauch erscheint nach dem ersten vollständigen Tag.",
    u_partial: "unvollständiger Monat",
    u_prev: "Vorjahr",
    u_normal: "wie erwartet",
    u_more: "{p} % über der Energiesignatur",
    u_less: "{p} % unter der Energiesignatur",
    u_usual: "Kennlinie Energiesignatur",
    u_usual_tip: "laut Energiesignatur",
    s_pick: "Unter Einstellungen → Reparaturen „Empfohlene Werte nicht ausgewählt“ bestätigen oder im Entitäten-Editor auswählen. Ab dann sammelt die Auswertung Daten.",
    s_stock: "Für Lieferungen und Kosten fehlt der Lagervorrat: {name}. Unter Einstellungen → Reparaturen bestätigen oder im Entitäten-Editor auswählen.",
    r_consumption_total: "Pelletsverbrauch gesamt", r_ash_used: "Verbrauch seit Aschebox leeren",
    r_energy_total: "Wärmemenge",
    r_outside: "Außentemperatur",
    r_stock: "Lagervorrat (für Lieferungen und Kosten)",
    h_label: "Erklärung",
    r_fullload: "Volllaststunden",
    st_x: "Außentemperatur (Tagesmittel)",
    st_y: "pro Tag",
    st_slope: "Steigung",
    st_slope_txt: "Mehrverbrauch pro Tag je °C unter der Heizgrenze",
    st_base: "Grundverbrauch",
    st_base_txt: "temperaturunabhängig: Warmwasser und Bereitschaftsverluste",
    st_fit: "Bestimmtheitsmaß R²",
    st_fit_txt: "der Streuung erklärt die Kennlinie",
    st_between: "mit ca. 90 % zwischen",
    st_and: "und",
    c_value: "Lagerwert",
    u_fit_q: "Abweichung von der Energiesignatur",
    s_none: "Die ersten Werte erscheinen nach dem ersten vollständigen Tag.",
    s_missing: "Folgende Werte sind an der Anlage vorhanden, aber nicht ausgewählt:",
    s_collect: "Für die Energiesignatur liegen {days} Tage Historie vor, davon {heat} Heiztage.",
    s_ready: "Voraussichtlich verfügbar ab {date}.",
    s_summer: "Die Energiesignatur wird berechnet, sobald genügend Heiztage vorliegen, also mit Beginn der Heizsaison.",
    s_lowfit: "Das Bestimmtheitsmaß der Energiesignatur liegt unter 50 %. Die Prognose verwendet deshalb den Vorjahresverbrauch bzw. den Mittelwert der letzten 14 Tage.",
    s_nosource: "Für die Auswertung steht kein Verbrauchswert zur Verfügung.",
    r_power_max: "Nennleistung",
    st_what: "Jeder Punkt ist ein Tag: x-Achse Tagesmittel der Außentemperatur, y-Achse Tagesverbrauch.<br><br>Die Kennlinie ist ein Knickpunktmodell:<br><b>Verbrauch = Grundverbrauch + Steigung × max(0; Heizgrenze − Außentemperatur)</b>.<br><br>Sie wird täglich per gewichteter Regression aus den letzten 12 Monaten berechnet; das Gewicht eines Tages halbiert sich alle 90 Tage, Ausreißer werden entfernt. Abweichungen einzelner Tage entstehen durch solare und innere Gewinne, Wind, Warmwasser und Pufferladungen.",
    st_tiles: "<b>Heizgrenze:</b> Tagesmittel, ab dem kein temperaturabhängiger Verbrauch mehr auftritt.<br><b>Steigung:</b> Mehrverbrauch pro Tag je °C unter der Heizgrenze, proportional zum Wärmeverlust des Gebäudes.<br><b>Grundverbrauch:</b> Warmwasser sowie Speicher-, Leitungs- und Bereitschaftsverluste.<br><b>Bestimmtheitsmaß R²:</b> Anteil der Streuung, den die Kennlinie erklärt; ab 80 % sehr gut, unter 50 % nicht verwendet.<br><b>Lager reicht bis:</b> berechnet mit den Außentemperaturen des Vorjahreszeitraums; die Bandbreite enthält Streuung und Modellfehler.",
    st_estimated: "Wärme berechnet aus Volllaststunden × Nennleistung, da kein Wärmemengenzähler ausgewählt ist. Wirkungsgrad und tatsächliche Wärmeabgabe gehen nicht ein, Absolutwerte können um mehrere zehn Prozent abweichen.<br><br>Heizgrenze, Verlauf und Monatsvergleiche bleiben aussagekräftig.",
    u_fit_txt: "Für jeden Monat wird der Sollverbrauch aus der Kennlinie und dem Tagesmittel der Außentemperatur jedes einzelnen Tages berechnet und mit dem gemessenen Verbrauch verglichen.<br><br>Eine positive Abweichung bedeutet Mehrverbrauch gegenüber dem witterungsbedingt zu erwartenden Wert, etwa durch höhere Raumtemperaturen, mehr Warmwasser, eine geänderte Heizkurve oder einen Defekt. Eine negative Abweichung bedeutet Minderverbrauch, etwa durch solare Gewinne, Abwesenheit oder einen zweiten Wärmeerzeuger.<br><br>Abweichungen bis ±5 % liegen im Rahmen der Modellgenauigkeit.",
    c_how: "Die Kosten ergeben sich aus dem täglichen Verbrauch und den Preisen der Lieferungen.<br><br>Gerechnet wird nach dem FIFO-Prinzip (first in, first out): Was zuerst geliefert wurde, wird auch zuerst verheizt. Liegt nach einer neuen Lieferung noch älterer, günstigerer Brennstoff im Lager, zählt zuerst dieser.<br><br>Der Lagerwert ist die Restmenge jeder Lieferung mal ihr Preis.",
    c_est_help: "Für einen Teil des verbrauchten Brennstoffs liegt kein Einkaufspreis vor: für den Anfangsbestand, der zu Beginn der Historie bereits im Lager war, oder für Lieferungen ohne Preis. Diese Mengen werden mit dem zeitlich nächstgelegenen bekannten Preis bewertet.<br><br>Mit den fehlenden Preisen bzw. der letzten Lieferung vor Beginn der Historie ist die Bewertung exakt.",
    c_add_txt: "Lieferungen vor Beginn der Historie können nachgetragen werden, insbesondere die letzte davor: Damit wird auch der Anfangsbestand mit seinem Einkaufspreis bewertet.<br><br>Lieferungen innerhalb der Historie werden am Anstieg des Lagerstands automatisch erkannt und müssen nur noch um den Preis ergänzt werden.",
    h_collect: "Die Energiesignatur wird per Regression aus den Tageswerten von Verbrauch und Außentemperatur berechnet.<br><br>Voraussetzungen: mindestens 21 Tage Historie, davon mindestens 14 Heiztage (Tagesmittel der Außentemperatur unter der Heizgrenze), und ein Bestimmtheitsmaß R² von mindestens 50 %.<br><br>Die Steigung lässt sich nur aus Heiztagen bestimmen; je größer die Temperaturspanne dieser Tage, desto genauer ist sie. Nach einer vollständigen Heizperiode ist die Kennlinie stabil.<br><br>Benötigt werden ein Verbrauchswert (Pelletsverbrauch, Wärmemenge, Aschebox-Zähler oder Volllaststunden mit Nennleistung) und die Außentemperatur.",
    h_missing: "Die Auswertung nutzt die Langzeitstatistik von Home Assistant. Diese wird nur für Entitäten geführt, die im Entitäten-Editor ausgewählt sind.<br><br>Die aufgeführten Werte sind an der Anlage vorhanden, aber nicht ausgewählt. Nach der Auswahl (Listen-Schaltfläche in der Karte, nur für Administratoren) beginnt die Aufzeichnung; die Energiesignatur steht nach etwa drei Wochen Heizbetrieb zur Verfügung.",
    h_nosource: "Die Auswertung benötigt einen fortlaufenden Zählerwert, aus dem sich der Tagesverbrauch ergibt. Verwendet wird der erste verfügbare in dieser Reihenfolge: Pelletsverbrauch gesamt (kg), Wärmemenge eines Wärmemengenzählers (kWh), Aschebox-Zähler bei Hackgut (kg) oder Volllaststunden × Nennleistung (kWh, berechnet).<br><br>Volllaststunden und Nennleistung stellt jeder ETA-Kessel bereit; beide im Entitäten-Editor auswählen.",
    h_lowfit: "Das Bestimmtheitsmaß R² gibt an, welcher Anteil der Streuung der Tagesverbräuche durch die Kennlinie erklärt wird. Unter 50 % wird die Energiesignatur nicht für die Prognose verwendet.<br><br>Typische Ursachen: solare Heizungsunterstützung, ein zweiter Wärmeerzeuger (Kaminofen, Wärmepumpe), stark schwankender Warmwasserbedarf, ein ungünstig platzierter Außenfühler (Sonneneinstrahlung, Wärmeabgabe der Hauswand) oder bauliche bzw. regelungstechnische Änderungen innerhalb der letzten 12 Monate.<br><br>Die Kennlinie wird täglich neu berechnet und wieder verwendet, sobald R² 50 % erreicht.",
    d_ign: "Zündungen",
    d_avg: "Zündungen pro Tag",
    d_help: "<b>Balken:</b> Verbrauch je Tag des gewählten Monats; mit den Pfeilen lässt sich monatsweise durch die Historie blättern.<ul><li><b>Gelbe Linie:</b> gleitender Mittelwert der letzten 7 Tage. Er glättet den Wechsel zwischen Tagen mit und ohne Brennerbetrieb.</li><li><b>Orange Linie:</b> Sollwert laut Energiesignatur, ebenfalls als 7-Tage-Mittel.</li><li><b>Gelb über Orange:</b> mehr verbraucht, als die Außentemperatur erklärt.</li><li><b>Grauer Strich bei 0:</b> Tag ohne Brennerbetrieb. Im Sommer heizt der Kessel oft nur alle zwei bis drei Tage (Warmwasserladung über den Puffer).</li><li><b>Brennertage:</b> Tage mit Verbrauch im gewählten Monat.</li></ul>",
    d_help_ign: "<b>Zündungen</b> (im Tooltip und als Kachel): Jede Zündung bringt Anfahrverluste und erhöhte Emissionen in der Startphase.<ul><li><b>Wenige Zündungen, lange Brennphasen:</b> passend eingestellte Leistung und ausreichend Puffervolumen.</li><li><b>Viele kurze Brennphasen (Takten):</b> Hinweis auf zu hohe Leistung, zu kleine Schaltdifferenzen oder zu wenig Pufferkapazität.</li></ul>",
    u_months: "Monate",
    u_days: "Tage",
    u_sum: "Verbrauch im Monat",
    u_per_day: "pro Tag",
    u_temp: "Ø Außentemperatur",
    u_in_month: "im Monat",
    sv_boiler: "Kessel",
    k_load: "Auslastung",
    k_heat: "Wärme",
    k_burn_days: "Brenntage",
    kt_heat: "Wärme laut Wärmezähler je Monat (kWh)",
    kt_heat_calc: "Wärme je Monat (kWh), berechnet",
    kt_heat_pellets: "Wärme aus Pellets je Monat (kWh), berechnet",
    kt_heat_wood: "Wärme aus Stückholz je Monat (kWh), berechnet",
    k_share: "Holzanteil",
    kt_share: "Anteil des Stückholzes an der Wärme je Monat (%)",
    k_heat_wood_t: "Wärme aus Stückholz",
    k_heat_pellets_t: "Wärme aus Pellets",
    k_saved: "≈ {kg} kg Pellets gespart",
    k_per_day_t: "Wärme je Brenntag",
    k_burnt: "{n} Brenntage in 12 Monaten",
    k_burnt_since: "{n} Brenntage",
    kt_burn_days: "Tage mit Brennerbetrieb je Monat",
    k_heat_t: "Wärme",
    k_heat_y: "in 12 Monaten",
    k_est: "geschätzt",
    k_flue: "Abgas",
    k_o2: "Restsauerstoff",
    k_ignitions: "Zündungen",
    k_electric: "Strom",
    kt_load: "Auslastung je Monat (%)",
    kt_flue: "Abgastemperatur im Betrieb je Monat (°C)",
    kt_o2: "Restsauerstoff im Betrieb je Monat (%)",
    kt_ignitions: "Zündungen pro Tag, Monatsmittel",
    kt_electric: "Hilfsstrom des Kessels je Monat (kWh)",
    k_load_t: "Auslastung",
    k_flue_t: "Abgastemperatur im Betrieb",
    k_o2_t: "Restsauerstoff im Betrieb",
    k_el_t: "Hilfsstrom",
    k_maint: "Seit Wartung",
    k_clean: "Seit Reinigung",
    k_30d: "Ø 30 Tage",
    k_year_h: "Volllaststunden in 12 Monaten",
    k_vs_prev: "Ø 30 Tage · {d} °C zum Vorjahr",
    k_per_ign: "Volllaststunden je Zündung",
    k_since: "seit",
    k_fullload_since: "Volllaststunden",
    k_fullload_h: "Volllaststunden",
    k_help: "<b>Auslastung:</b> Volllaststunden je Stunde des Zeitraums, also die mittlere Leistung bezogen auf die Nennleistung. Bleibt sie auch im Winter dauerhaft niedrig, ist der Kessel für den Wärmebedarf groß ausgelegt; lange Brennphasen über ausreichend Puffervolumen gleichen das aus.<br><br><b>Abgastemperatur und Restsauerstoff:</b> Mittelwerte nur über Stunden mit Brennerbetrieb, gewichtet mit dem Volllastanteil der Stunde; Stillstand zählt nicht. Liegt die Abgastemperatur bei vergleichbarer Auslastung höher als im Vorjahr, gibt der Wärmetauscher durch Belag weniger Wärme ab; eine Reinigung senkt Abgastemperatur und Abgasverlust. Der Restsauerstoff zeigt den Luftüberschuss der Verbrennung, die Lambdasonde regelt ihn lastabhängig.<br><br><b>Wartung und Reinigung:</b> Volllaststunden seit dem letzten Zurücksetzen der Zähler am Kessel; ein Datum erscheint, wenn das Zurücksetzen in der Historie liegt.<br><br><b>Brenntage:</b> Tage mit mindestens einer halben Volllaststunde.<br><br><b>Wärme:</b> vom Wärmezähler, ohne Wärmezähler aus Volllaststunden und Nennleistung berechnet. Bei einem Twin misst er beide Kesselteile zusammen; der Anteil der Pellets wird aus ihrem Verbrauch berechnet, der Rest ist Stückholz. Holzanteil und gesparte Pellets folgen daraus.<br><br><b>Geschätzt:</b> Für Zeiten ohne aufgezeichnete Volllaststunden werden sie aus dem Pelletsverbrauch berechnet, beim Stückholz eines Twins aus dem Wärmezähler.<br><br><b>Hilfsstrom:</b> elektrische Energie des Kessels für Gebläse, Austragung, Zündung und Regelung.<br><br><b>Volllaststunden gesamt:</b> Zählerstand des Kessels seit Inbetriebnahme. Eine Volllaststunde entspricht einer Stunde Betrieb mit Nennleistung; zwei Stunden mit halber Leistung zählen ebenfalls als eine Volllaststunde. Die Anzeige in Tagen ist die Summe geteilt durch 24.<br><br><b>Volllaststunden je Zündung:</b> Volllaststunden geteilt durch die Zündungen, also die mittlere auf Nennleistung umgerechnete Betriebsdauer pro Brennphase.",
    u_avg7: "Ø 7 Tage (gleitend)",
    u_fire_days: "Brennertage",
    u_fire_txt: "Ø {v} je Brennertag",
    k_total: "Volllaststunden gesamt",
    k_days: "Tage",
    u_ref7: "Sollwert Energiesignatur, Ø 7 Tage",
    s_head: "Die Auswertung sammelt Daten.",
    s_head_missing: "Die Auswertung ist aktiv, es fehlen aber Werte.",
    k_none: "Die Kesselwerte erscheinen nach dem ersten vollständigen Tag.",
  },
  en: {
    r_wood_fullload: "Full-load hours log wood",
    u_pellets: "Pellets",
    u_wood: "Log wood as pellets",
    st_only: "with pellets only",
    tw_head: "Log wood",
    tw_meter: "Pellets per full-load hour, from the heat meter",
    tw_learned: "Pellets per full-load hour, learned from the history",
    tw_nominal: "Pellets per full-load hour, estimated from the nominal power",
    tw_help: "<b>Twin (pellets and log wood):</b> One shared curve for the house. The consumption is the sum of the measured pellets and the log wood, converted to the amount of pellets with the same heat.<br><br>How much one full-load hour of log wood replaces comes from the heat meter or is learned from the history: at the same outside temperature the house needs the same heat, whichever fuel is burnt. Until there is enough data, a guide value from the nominal power is used.<br><br>Every point is a mean over 7 days, because log wood burns in bursts and the buffer spreads the heat over the following days.",
    st_balance: "Heating limit",
    st_store: "Store lasts until",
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
    c_nodeliv: "No delivery yet.",
    c_rescan: "Search history",
    c_rescan_done: "History searched: {n} deliveries found or restored.",
    sv_use: "Consumption",
    c_est: "Partly estimated.",
    c_none: "No costs yet: enter the price of a delivery.",
    c_deliv: "Deliveries",
    c_add: "Add delivery",
    c_eur: "Total price", c_amount: "Amount", c_per_srm: "kg per srm",
    c_save: "Save",
    c_missing: "price missing",
    c_detected: "detected",
    c_del: "Delete",
    c_del_ask: "Delete delivery?",
    c_admin: "Only an administrator can change deliveries.",
    u_used: "Consumption",
    u_none: "The consumption appears after the first complete day.",
    u_partial: "incomplete month",
    u_prev: "last year",
    u_normal: "as expected",
    u_more: "{p} % above the energy signature",
    u_less: "{p} % below the energy signature",
    u_usual: "energy signature curve",
    u_usual_tip: "by the energy signature",
    s_pick: "Confirm “Recommended values not selected” under Settings → Repairs or select them in the entity editor. From then on the analytics collect data.",
    s_stock: "Deliveries and costs need the store level: {name}. Confirm it under Settings → Repairs or select it in the entity editor.",
    r_consumption_total: "Total pellet consumption", r_ash_used: "Consumption since emptying the ash box",
    r_energy_total: "Heat amount",
    r_outside: "Outside temperature",
    r_stock: "Store level (for deliveries and costs)",
    h_label: "Explanation",
    r_fullload: "Full-load hours",
    st_x: "Outside temperature (daily mean)",
    st_y: "per day",
    st_slope: "Slope",
    st_slope_txt: "extra consumption per day per °C below the heating limit",
    st_base: "Base consumption",
    st_base_txt: "independent of temperature: hot water and standby losses",
    st_fit: "Coefficient of determination R²",
    st_fit_txt: "of the variance explained by the curve",
    st_between: "with approx. 90 % between",
    st_and: "and",
    c_value: "Stock value",
    u_fit_q: "Deviation from the energy signature",
    s_none: "The first values appear after the first complete day.",
    s_missing: "The following values exist at the plant but are not selected:",
    s_collect: "{days} days of history are available for the energy signature, {heat} of them heating days.",
    s_ready: "Expected to be available from {date}.",
    s_summer: "The energy signature is computed as soon as there are enough heating days, i.e. when the heating season starts.",
    s_lowfit: "The coefficient of determination of the energy signature is below 50 %. The forecast therefore uses last year's consumption or the mean of the last 14 days.",
    s_nosource: "No consumption value is available for the analytics.",
    r_power_max: "Nominal power",
    st_what: "Each dot is a day: x-axis daily mean outside temperature, y-axis daily consumption.<br><br>The curve is a change-point model:<br><b>consumption = base consumption + slope × max(0; heating limit − outside temperature)</b>.<br><br>It is computed daily by weighted regression from the last 12 months; the weight of a day halves every 90 days, outliers are removed. Deviations of single days result from solar and internal gains, wind, hot water and buffer charging.",
    st_tiles: "<b>Heating limit:</b> daily mean above which no temperature-dependent consumption occurs.<br><b>Slope:</b> extra consumption per day per °C below the heating limit, proportional to the heat loss of the building.<br><b>Base consumption:</b> hot water plus storage, distribution and standby losses.<br><b>Coefficient of determination R²:</b> share of the variance explained by the curve; from 80 % very good, below 50 % not used.<br><b>Store lasts until:</b> computed with the outside temperatures of the same period last year; the range includes scatter and model error.",
    st_estimated: "Heat computed from full-load hours × nominal power, because no heat meter is selected. Efficiency and actual heat output are not included, absolute values may deviate by several tens of percent.<br><br>Heating limit, course and monthly comparisons remain meaningful.",
    u_fit_txt: "For each month the expected consumption is computed from the curve and the daily mean outside temperature of every single day and compared with the measured consumption.<br><br>A positive deviation means higher consumption than expected from the weather, e.g. due to higher room temperatures, more hot water, a changed heating curve or a defect. A negative deviation means lower consumption, e.g. due to solar gains, absence or a second heat source.<br><br>Deviations up to ±5 % are within the accuracy of the model.",
    c_how: "The costs come from the daily consumption and the prices of the deliveries.<br><br>They follow the FIFO principle (first in, first out): what was delivered first is burnt first. If older, cheaper fuel is still in the store after a new delivery, it counts first.<br><br>The stock value is the rest of each delivery times its price.",
    c_est_help: "No purchase price is known for part of the fuel consumed: for the initial stock that was already in the store when the history starts, or for deliveries without a price. These quantities are valued at the nearest known price in time.<br><br>With the missing prices or the last delivery before the history starts, the valuation is exact.",
    c_add_txt: "Deliveries before the history starts can be added, above all the last one before it: then the initial stock is valued at its purchase price as well.<br><br>Deliveries within the history are detected automatically from the rise of the stock level and only need their price.",
    h_collect: "The energy signature is computed by regression from the daily values of consumption and outside temperature.<br><br>Requirements: at least 21 days of history, at least 14 of them heating days (daily mean outside temperature below the heating limit), and a coefficient of determination R² of at least 50 %.<br><br>The slope can only be determined from heating days; the wider the temperature range of these days, the more accurate it is. After a full heating season the curve is stable.<br><br>It needs a consumption value (pellet consumption, heat amount, ash box counter or full-load hours with nominal power) and the outside temperature.",
    h_missing: "The analytics use Home Assistant's long-term statistics. These are only kept for entities selected in the entity editor.<br><br>The values listed exist at the plant but are not selected. After selecting them (list button in the card, administrators only) recording starts; the energy signature is available after about three weeks of heating.",
    h_nosource: "The analytics need a continuous counter from which the daily consumption results. The first available one in this order is used: total pellet consumption (kg), heat amount of a heat meter (kWh), ash box counter for wood chips (kg) or full-load hours × nominal power (kWh, computed).<br><br>Every ETA boiler provides full-load hours and nominal power; select both in the entity editor.",
    h_lowfit: "The coefficient of determination R² states which share of the variance of daily consumption is explained by the curve. Below 50 % the energy signature is not used for the forecast.<br><br>Typical causes: solar heating support, a second heat source (wood stove, heat pump), strongly varying hot water demand, a poorly placed outside sensor (sunlight, heat from the house wall) or structural or control changes within the last 12 months.<br><br>The curve is computed daily and used again as soon as R² reaches 50 %.",
    d_ign: "ignitions",
    d_avg: "Ignitions per day",
    d_help: "<b>Bars:</b> consumption per day of the selected month; the arrows step through the history month by month.<ul><li><b>Yellow line:</b> moving average of the last 7 days. It smooths the alternation between days with and without burner operation.</li><li><b>Orange line:</b> expected value from the energy signature, also as a 7-day average.</li><li><b>Yellow above orange:</b> more used than the outside temperature explains.</li><li><b>Grey line at 0:</b> day without burner operation. In summer the boiler often runs only every two to three days (hot water charged via the buffer).</li><li><b>Burner days:</b> days with consumption in the selected month.</li></ul>",
    d_help_ign: "<b>Ignitions</b> (in the tooltip and as a tile): every ignition causes start-up losses and higher emissions during the start phase.<ul><li><b>Few ignitions, long burn phases:</b> suitable power setting and sufficient buffer volume.</li><li><b>Many short burn phases (cycling):</b> indicates too high power, too small switching differentials or too little buffer capacity.</li></ul>",
    u_months: "Months",
    u_days: "Days",
    u_sum: "Consumption in the month",
    u_per_day: "per day",
    u_temp: "Mean outside temperature",
    u_in_month: "in the month",
    sv_boiler: "Boiler",
    k_load: "Utilisation",
    k_heat: "Heat",
    k_burn_days: "Burning days",
    kt_heat: "Heat per month from the heat meter (kWh)",
    kt_heat_calc: "Heat per month (kWh), calculated",
    kt_heat_pellets: "Heat from pellets per month (kWh), calculated",
    kt_heat_wood: "Heat from log wood per month (kWh), calculated",
    k_share: "Wood share",
    kt_share: "Share of the log wood in the heat per month (%)",
    k_heat_wood_t: "Heat from log wood",
    k_heat_pellets_t: "Heat from pellets",
    k_saved: "≈ {kg} kg of pellets saved",
    k_per_day_t: "Heat per burning day",
    k_burnt: "{n} burning days in 12 months",
    k_burnt_since: "{n} burning days",
    kt_burn_days: "Days with burner operation per month",
    k_heat_t: "Heat",
    k_heat_y: "in 12 months",
    k_est: "estimated",
    k_flue: "Flue gas",
    k_o2: "Residual oxygen",
    k_ignitions: "Ignitions",
    k_electric: "Electricity",
    kt_load: "Utilisation per month (%)",
    kt_flue: "Flue gas temperature while firing per month (°C)",
    kt_o2: "Residual oxygen while firing per month (%)",
    kt_ignitions: "Ignitions per day, monthly mean",
    kt_electric: "Auxiliary power of the boiler per month (kWh)",
    k_load_t: "Utilisation",
    k_flue_t: "Flue gas temperature while firing",
    k_o2_t: "Residual oxygen while firing",
    k_el_t: "Auxiliary power",
    k_maint: "Since service",
    k_clean: "Since cleaning",
    k_30d: "30-day average",
    k_year_h: "full-load hours in 12 months",
    k_vs_prev: "30-day average · {d} °C vs. last year",
    k_per_ign: "full-load hours per ignition",
    k_since: "since",
    k_fullload_since: "full-load hours",
    k_fullload_h: "full-load hours",
    k_help: "<b>Utilisation:</b> full-load hours per hour of the period, i.e. the mean output relative to the nominal power. If it stays low even in winter, the boiler is generously sized for the heat demand; long burn phases with sufficient buffer volume compensate for this.<br><br><b>Flue gas temperature and residual oxygen:</b> means over hours with burner operation only, weighted by the full-load share of the hour; stand-by does not count. If the flue gas temperature is higher than last year at comparable utilisation, deposits reduce the heat transfer of the heat exchanger; cleaning lowers flue gas temperature and flue gas loss. Residual oxygen shows the excess air of the combustion, controlled by the lambda probe depending on the load.<br><br><b>Service and cleaning:</b> full-load hours since the counters were last reset at the boiler; a date appears when the reset lies within the history.<br><br><b>Burning days:</b> days with at least half a full-load hour.<br><br><b>Heat:</b> from the heat meter, without one calculated from full-load hours and nominal power. For a Twin it measures both boiler parts together; the part of the pellets is calculated from their consumption, the rest is log wood. Wood share and saved pellets follow from it.<br><br><b>Estimated:</b> for times without recorded full-load hours they are calculated from the pellet consumption, for the log wood of a Twin from the heat meter.<br><br><b>Auxiliary power:</b> electrical energy of the boiler for fans, feed system, ignition and control.<br><br><b>Full-load hours in total:</b> counter of the boiler since commissioning. One full-load hour equals one hour of operation at nominal power; two hours at half power also count as one full-load hour. The value in days is the total divided by 24.<br><br><b>Full-load hours per ignition:</b> full-load hours divided by the ignitions, i.e. the mean operating time per burn phase converted to nominal power.",
    u_avg7: "7-day average (moving)",
    u_fire_days: "Burner days",
    u_fire_txt: "avg. {v} per burner day",
    k_total: "Full-load hours in total",
    k_days: "days",
    u_ref7: "expected by energy signature, 7-day average",
    s_head: "The analytics are collecting data.",
    s_head_missing: "The analytics are active, but values are missing.",
    k_none: "The boiler values appear after the first complete day.",
  },
  it: {
    r_wood_fullload: "Ore a pieno carico legna",
    u_pellets: "Pellet",
    u_wood: "Legna come pellet",
    st_only: "solo con pellet",
    tw_head: "Legna",
    tw_meter: "Pellet per ora a pieno carico, dal contatore di calore",
    tw_learned: "Pellet per ora a pieno carico, appreso dallo storico",
    tw_nominal: "Pellet per ora a pieno carico, stimato dalla potenza nominale",
    tw_help: "<b>Twin (pellet e legna):</b> Un'unica curva per la casa. Il consumo è la somma dei pellet misurati e della legna, convertita nella quantità di pellet con lo stesso calore.<br><br>Quanto sostituisce un'ora a pieno carico di legna viene dal contatore di calore o si apprende dallo storico: alla stessa temperatura esterna la casa richiede lo stesso calore, qualunque sia il combustibile. Finché non ci sono abbastanza dati vale un valore indicativo dalla potenza nominale.<br><br>Ogni punto è una media su 7 giorni, perché la legna brucia a intervalli e il puffer distribuisce il calore sui giorni successivi.",
    st_balance: "Limite di riscaldamento",
    st_store: "Deposito basta fino al",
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
    c_nodeliv: "Ancora nessuna consegna.",
    c_rescan: "Cerca nella cronologia",
    c_rescan_done: "Ricerca completata: {n} consegne trovate o ripristinate.",
    sv_use: "Consumo",
    c_est: "In parte stimato.",
    c_none: "Nessun costo ancora: inserisci il prezzo di una consegna.",
    c_deliv: "Consegne",
    c_add: "Aggiungi consegna",
    c_eur: "Prezzo totale", c_amount: "Quantità", c_per_srm: "kg per msr",
    c_save: "Salva",
    c_missing: "prezzo mancante",
    c_detected: "rilevata",
    c_del: "Elimina",
    c_del_ask: "Eliminare la consegna?",
    c_admin: "Solo un amministratore può modificare le consegne.",
    u_used: "Consumo",
    u_none: "Il consumo compare dopo il primo giorno completo.",
    u_partial: "mese incompleto",
    u_prev: "anno precedente",
    u_normal: "come previsto",
    u_more: "{p} % sopra la firma energetica",
    u_less: "{p} % sotto la firma energetica",
    u_usual: "curva firma energetica",
    u_usual_tip: "secondo la firma energetica",
    s_pick: "Conferma «Valori consigliati non selezionati» in Impostazioni → Riparazioni oppure selezionali nell'editor delle entità. Da allora l'analisi raccoglie dati.",
    s_stock: "Per consegne e costi manca il livello del deposito: {name}. Confermalo in Impostazioni → Riparazioni oppure selezionalo nell'editor delle entità.",
    r_consumption_total: "Consumo pellet totale", r_ash_used: "Consumo dallo svuotamento del cassetto cenere",
    r_energy_total: "Quantità di calore",
    r_outside: "Temperatura esterna",
    r_stock: "Livello deposito (per consegne e costi)",
    h_label: "Spiegazione",
    r_fullload: "Ore a pieno carico",
    st_x: "Temperatura esterna (media giornaliera)",
    st_y: "al giorno",
    st_slope: "Pendenza",
    st_slope_txt: "consumo aggiuntivo al giorno per °C sotto il limite di riscaldamento",
    st_base: "Consumo di base",
    st_base_txt: "indipendente dalla temperatura: acqua calda e perdite di stand-by",
    st_fit: "Coefficiente di determinazione R²",
    st_fit_txt: "della varianza spiegata dalla curva",
    st_between: "con ca. 90 % tra",
    st_and: "e",
    c_value: "Valore del deposito",
    u_fit_q: "Scostamento dalla firma energetica",
    s_none: "I primi valori compaiono dopo il primo giorno completo.",
    s_missing: "I seguenti valori sono presenti nell'impianto ma non selezionati:",
    s_collect: "Per la firma energetica sono disponibili {days} giorni di cronologia, di cui {heat} giorni di riscaldamento.",
    s_ready: "Disponibile presumibilmente dal {date}.",
    s_summer: "La firma energetica viene calcolata appena ci sono abbastanza giorni di riscaldamento, cioè all'inizio della stagione di riscaldamento.",
    s_lowfit: "Il coefficiente di determinazione della firma energetica è inferiore al 50 %. La previsione usa quindi il consumo dell'anno precedente o la media degli ultimi 14 giorni.",
    s_nosource: "Per l'analisi non è disponibile alcun valore di consumo.",
    r_power_max: "Potenza nominale",
    st_what: "Ogni punto è un giorno: asse x media giornaliera della temperatura esterna, asse y consumo giornaliero.<br><br>La curva è un modello a punto di cambio:<br><b>consumo = consumo di base + pendenza × max(0; limite di riscaldamento − temperatura esterna)</b>.<br><br>Viene calcolata ogni giorno con una regressione ponderata sugli ultimi 12 mesi; il peso di un giorno si dimezza ogni 90 giorni, i valori anomali vengono rimossi. Gli scostamenti dei singoli giorni derivano da apporti solari e interni, vento, acqua calda e cariche del puffer.",
    st_tiles: "<b>Limite di riscaldamento:</b> media giornaliera oltre la quale non c'è consumo dipendente dalla temperatura.<br><b>Pendenza:</b> consumo aggiuntivo al giorno per °C sotto il limite di riscaldamento, proporzionale alla dispersione termica dell'edificio.<br><b>Consumo di base:</b> acqua calda e perdite di accumulo, distribuzione e stand-by.<br><b>Coefficiente di determinazione R²:</b> quota della varianza spiegata dalla curva; da 80 % molto buona, sotto 50 % non usata.<br><b>Il deposito basta fino a:</b> calcolato con le temperature esterne dello stesso periodo dell'anno precedente; l'intervallo include dispersione ed errore del modello.",
    st_estimated: "Calore calcolato da ore a pieno carico × potenza nominale, perché non è selezionato un contatore di calore. Rendimento e calore effettivamente ceduto non sono considerati, i valori assoluti possono scostarsi di diverse decine di percento.<br><br>Limite di riscaldamento, andamento e confronti mensili restano significativi.",
    u_fit_txt: "Per ogni mese il consumo atteso viene calcolato dalla curva e dalla media giornaliera della temperatura esterna di ogni singolo giorno e confrontato con il consumo misurato.<br><br>Uno scostamento positivo indica un consumo superiore a quello atteso in base al clima, ad es. per temperature ambiente più alte, più acqua calda, una curva di riscaldamento modificata o un guasto. Uno scostamento negativo indica un consumo inferiore, ad es. per apporti solari, assenza o un secondo generatore di calore.<br><br>Scostamenti fino a ±5 % rientrano nella precisione del modello.",
    c_how: "I costi derivano dal consumo giornaliero e dai prezzi delle consegne.<br><br>Si segue il principio FIFO (first in, first out): ciò che è stato consegnato per primo viene bruciato per primo. Se dopo una nuova consegna c'è ancora combustibile più vecchio e più economico nel deposito, conta prima questo.<br><br>Il valore del deposito è il resto di ogni consegna per il suo prezzo.",
    c_est_help: "Per una parte del combustibile consumato non è noto il prezzo d'acquisto: per la scorta iniziale già presente nel deposito all'inizio della cronologia o per consegne senza prezzo. Queste quantità sono valutate al prezzo noto più vicino nel tempo.<br><br>Con i prezzi mancanti o l'ultima consegna prima dell'inizio della cronologia la valutazione è esatta.",
    c_add_txt: "Le consegne precedenti all'inizio della cronologia possono essere aggiunte, soprattutto l'ultima: così anche la scorta iniziale viene valutata al suo prezzo d'acquisto.<br><br>Le consegne all'interno della cronologia vengono rilevate automaticamente dall'aumento del livello del deposito e vanno solo completate con il prezzo.",
    h_collect: "La firma energetica viene calcolata con una regressione dai valori giornalieri di consumo e temperatura esterna.<br><br>Requisiti: almeno 21 giorni di cronologia, di cui almeno 14 giorni di riscaldamento (media giornaliera della temperatura esterna sotto il limite di riscaldamento), e un coefficiente di determinazione R² di almeno il 50 %.<br><br>La pendenza si può determinare solo dai giorni di riscaldamento; più ampio è l'intervallo di temperatura di questi giorni, più è precisa. Dopo un'intera stagione di riscaldamento la curva è stabile.<br><br>Servono un valore di consumo (consumo di pellet, quantità di calore, contatore del cassetto cenere o ore a pieno carico con potenza nominale) e la temperatura esterna.",
    h_missing: "L'analisi usa le statistiche a lungo termine di Home Assistant. Queste vengono registrate solo per le entità selezionate nell'editor delle entità.<br><br>I valori elencati sono presenti nell'impianto ma non selezionati. Dopo la selezione (pulsante elenco nella scheda, solo amministratori) inizia la registrazione; la firma energetica è disponibile dopo circa tre settimane di riscaldamento.",
    h_nosource: "L'analisi richiede un contatore continuo da cui risulta il consumo giornaliero. Si usa il primo disponibile in questo ordine: consumo totale di pellet (kg), quantità di calore di un contatore di calore (kWh), contatore del cassetto cenere per il cippato (kg) oppure ore a pieno carico × potenza nominale (kWh, calcolato).<br><br>Ogni caldaia ETA fornisce ore a pieno carico e potenza nominale; selezionarle entrambe nell'editor delle entità.",
    h_lowfit: "Il coefficiente di determinazione R² indica quale quota della varianza dei consumi giornalieri è spiegata dalla curva. Sotto il 50 % la firma energetica non viene usata per la previsione.<br><br>Cause tipiche: integrazione solare al riscaldamento, un secondo generatore di calore (stufa, pompa di calore), fabbisogno di acqua calda molto variabile, un sensore esterno mal posizionato (irraggiamento solare, calore della parete) o modifiche edilizie o di regolazione negli ultimi 12 mesi.<br><br>La curva viene ricalcolata ogni giorno e riutilizzata appena R² raggiunge il 50 %.",
    d_ign: "accensioni",
    d_avg: "Accensioni al giorno",
    d_help: "<b>Barre:</b> consumo per giorno del mese selezionato; con le frecce si scorre la cronologia mese per mese.<ul><li><b>Linea gialla:</b> media mobile degli ultimi 7 giorni. Attenua l'alternanza tra giorni con e senza funzionamento del bruciatore.</li><li><b>Linea arancione:</b> valore atteso dalla firma energetica, anch'esso come media di 7 giorni.</li><li><b>Giallo sopra arancione:</b> consumo superiore a quanto spiega la temperatura esterna.</li><li><b>Linea grigia a 0:</b> giorno senza funzionamento del bruciatore. In estate la caldaia spesso funziona solo ogni due o tre giorni (carica dell'acqua calda tramite il puffer).</li><li><b>Giorni di funzionamento:</b> giorni con consumo nel mese selezionato.</li></ul>",
    d_help_ign: "<b>Accensioni</b> (nel tooltip e come riquadro): ogni accensione comporta perdite di avviamento ed emissioni più elevate nella fase di avvio.<ul><li><b>Poche accensioni, lunghe fasi di combustione:</b> potenza ben impostata e volume di accumulo sufficiente.</li><li><b>Molte fasi brevi (funzionamento intermittente):</b> indica potenza troppo alta, differenziali di commutazione troppo piccoli o capacità di accumulo insufficiente.</li></ul>",
    u_months: "Mesi",
    u_days: "Giorni",
    u_sum: "Consumo nel mese",
    u_per_day: "al giorno",
    u_temp: "Temperatura esterna media",
    u_in_month: "nel mese",
    sv_boiler: "Caldaia",
    k_load: "Utilizzo",
    k_heat: "Calore",
    k_burn_days: "Giorni di combustione",
    kt_heat: "Calore per mese dal contatore di calore (kWh)",
    kt_heat_calc: "Calore per mese (kWh), calcolato",
    kt_heat_pellets: "Calore da pellet per mese (kWh), calcolato",
    kt_heat_wood: "Calore da legna per mese (kWh), calcolato",
    k_share: "Quota legna",
    kt_share: "Quota della legna sul calore per mese (%)",
    k_heat_wood_t: "Calore da legna",
    k_heat_pellets_t: "Calore da pellet",
    k_saved: "≈ {kg} kg di pellet risparmiati",
    k_per_day_t: "Calore per giorno di combustione",
    k_burnt: "{n} giorni di combustione in 12 mesi",
    k_burnt_since: "{n} giorni di combustione",
    kt_burn_days: "Giorni con bruciatore in funzione per mese",
    k_heat_t: "Calore",
    k_heat_y: "in 12 mesi",
    k_est: "stimato",
    k_flue: "Fumi",
    k_o2: "Ossigeno residuo",
    k_ignitions: "Accensioni",
    k_electric: "Elettricità",
    kt_load: "Utilizzo per mese (%)",
    kt_flue: "Temperatura fumi in funzionamento per mese (°C)",
    kt_o2: "Ossigeno residuo in funzionamento per mese (%)",
    kt_ignitions: "Accensioni al giorno, media mensile",
    kt_electric: "Energia ausiliaria della caldaia per mese (kWh)",
    k_load_t: "Utilizzo",
    k_flue_t: "Temperatura fumi in funzionamento",
    k_o2_t: "Ossigeno residuo in funzionamento",
    k_el_t: "Energia ausiliaria",
    k_maint: "Dalla manutenzione",
    k_clean: "Dalla pulizia",
    k_30d: "media 30 giorni",
    k_year_h: "ore a pieno carico in 12 mesi",
    k_vs_prev: "media 30 giorni · {d} °C rispetto all'anno precedente",
    k_per_ign: "ore a pieno carico per accensione",
    k_since: "dal",
    k_fullload_since: "ore a pieno carico",
    k_fullload_h: "ore a pieno carico",
    k_help: "<b>Utilizzo:</b> ore a pieno carico per ora del periodo, cioè la potenza media rispetto alla potenza nominale. Se resta bassa anche in inverno, la caldaia è dimensionata in abbondanza rispetto al fabbisogno; lunghe fasi di combustione con un volume di accumulo sufficiente compensano.<br><br><b>Temperatura fumi e ossigeno residuo:</b> medie solo sulle ore con bruciatore in funzione, ponderate con la quota di pieno carico dell'ora; il fermo non conta. Se la temperatura fumi è più alta dell'anno precedente a parità di utilizzo, i depositi riducono lo scambio termico; la pulizia abbassa temperatura e perdita dei fumi. L'ossigeno residuo indica l'eccesso d'aria della combustione, regolato dalla sonda lambda in base al carico.<br><br><b>Manutenzione e pulizia:</b> ore a pieno carico dall'ultimo azzeramento dei contatori in caldaia; la data compare se l'azzeramento rientra nella cronologia.<br><br><b>Giorni di combustione:</b> giorni con almeno mezz'ora a pieno carico.<br><br><b>Calore:</b> dal contatore di calore, altrimenti calcolato da ore a pieno carico e potenza nominale. In un Twin misura entrambe le parti della caldaia insieme; la quota dei pellet è calcolata dal loro consumo, il resto è legna. Quota legna e pellet risparmiati ne derivano.<br><br><b>Stimato:</b> per i periodi senza ore a pieno carico registrate, queste sono calcolate dal consumo di pellet, per la legna di un Twin dal contatore di calore.<br><br><b>Energia ausiliaria:</b> energia elettrica della caldaia per ventilatori, alimentazione, accensione e regolazione.<br><br><b>Ore a pieno carico totali:</b> contatore della caldaia dalla messa in servizio. Un'ora a pieno carico corrisponde a un'ora di funzionamento alla potenza nominale; anche due ore a metà potenza contano come un'ora a pieno carico. Il valore in giorni è il totale diviso per 24.<br><br><b>Ore a pieno carico per accensione:</b> ore a pieno carico divise per le accensioni, cioè la durata media di funzionamento per fase di combustione riportata alla potenza nominale.",
    u_avg7: "media 7 giorni (mobile)",
    u_fire_days: "Giorni di funzionamento",
    u_fire_txt: "media {v} per giorno di funzionamento",
    k_total: "Ore a pieno carico totali",
    k_days: "giorni",
    u_ref7: "valore atteso firma energetica, media 7 giorni",
    s_head: "L'analisi sta raccogliendo dati.",
    s_head_missing: "L'analisi è attiva, ma mancano dei valori.",
    k_none: "I valori della caldaia compaiono dopo il primo giorno completo.",
  },
};

const CSS = `
  .stc{flex:none;display:flex;flex-direction:column;gap:8px}
  .stc svg:not(.chev){background:#1b1b1b;border:1px solid #3b3b3b;border-radius:14px}
  .stc .gl{stroke:#2e2e2e;stroke-width:1}.stc .ax{fill:#999;font-size:20px}.stc .al{fill:#bbb;font-size:20px}
  .stc .po{fill:#8a8a8a;opacity:.45}.stc .pr{fill:#ffc400;stroke:#111;stroke-width:1.5}
  .stc circle{cursor:default}.stc circle:hover{opacity:1;stroke:#fff;stroke-width:2}
  .stc [data-tip]:hover{filter:brightness(1.25)}
  .stc rect.on{opacity:1;filter:none;stroke:#fff;stroke-width:2.5}.stc .bar.dim.on{opacity:1;stroke:none}.stc circle.on{opacity:1;filter:none;stroke:#fff;stroke-width:4}
  /* sliding sideways picks the values, up and down still scrolls the page */
  .stc svg:not(.chev){touch-action:pan-y;-webkit-user-select:none;user-select:none;-webkit-touch-callout:none}
  .stc .tip{pointer-events:none}.stc .tip rect{fill:#0d0d0d;stroke:#ffc400;stroke-width:1.5;opacity:.96}
  .stc .tip text{fill:#f2f2f2;font-size:19px}
  .stc .cl{fill:none;stroke:#ff7a1a;stroke-width:5;stroke-linejoin:round;stroke-linecap:round}
  .stc .bl{stroke:#ff7a1a;stroke-width:2;stroke-dasharray:8 7;opacity:.8}.stc .bt{fill:#ff9a4a;font-size:21px;font-weight:600}
  .stlg{display:flex;gap:26px;font-size:18px;color:#bbb;padding-left:6px}.stlg span{display:flex;align-items:center;gap:8px}
  .stlg .n{margin-left:auto;color:#888}
  .stlg i{display:inline-block;width:14px;height:14px;border-radius:50%}.stlg .lr{background:#ffc400}.stlg .lo{background:#8a8a8a}
  .stlg .lc{width:26px;height:5px;border-radius:3px;background:#ff7a1a}
  .sts{flex:1;display:flex;flex-direction:column;gap:16px;min-width:0;min-height:0}
  .stt{background:#1b1b1b;border:1px solid #3b3b3b;border-radius:14px;padding:14px 20px;
    box-shadow:inset 0 1px 0 rgba(255,255,255,.05),0 6px 16px rgba(0,0,0,.5)}
  .stt .h{font-size:18px;color:#aaa}.stt .v{font-size:34px;font-weight:600;color:#ffc400;margin:4px 0}
  .stt .x{font-size:17px;color:#bbb;line-height:1.35}
  .stt.fc{border-color:#ffc400}
  .hrow{display:flex;align-items:center;gap:10px}.hrow .hq{margin-left:auto}
  .hlink{margin-top:4px;font-size:17px;color:#aaa}.hlink .hq{margin-left:0}
  .hq{flex:none;width:30px;height:30px;border-radius:50%;border:1px solid #666;background:#222;color:#ffc400;
    font:inherit;font-size:17px;font-weight:700;line-height:1;cursor:pointer;padding:0}
  .hq:hover{border-color:#ffc400}
  .stmsg .hlink{justify-content:center;margin-top:18px}.stmsg.left .hlink{justify-content:flex-start}
  .stmsg .hb{text-align:left;max-width:900px;margin:10px auto 0}
  .hov{position:absolute;inset:0;z-index:30;display:flex;align-items:center;justify-content:center;
    background:rgba(0,0,0,.5);backdrop-filter:blur(7px);-webkit-backdrop-filter:blur(7px)}
  .hpanel{position:relative;width:min(920px,88%);max-height:86%;overflow-y:auto;box-sizing:border-box;
    background:#1b1b1b;border:1px solid #555;border-radius:16px;padding:30px 38px;box-shadow:0 12px 48px rgba(0,0,0,.65)}
  .hh{font-size:22px;font-weight:600;color:#ffc400;margin-bottom:14px}
  .hpanel:has(.hgrid){width:min(1280px,94%)}
  .hgrid{display:grid;grid-template-columns:minmax(0,470px) 1fr;gap:34px;align-items:start}
  .hfig svg{width:100%;height:auto;display:block;background:#141414;border:1px solid #333;border-radius:12px}
  .htxt ul{margin:8px 0 0;padding-left:22px}.htxt li{margin:5px 0}
  .htxt{font-size:18px;line-height:1.5;color:#ddd}.htxt b{color:#fff;font-weight:600}
  .hx{position:absolute;top:14px;right:14px;width:36px;height:36px;border-radius:50%;border:1px solid #666;
    background:#2a2a2a;color:#ddd;font-size:18px;cursor:pointer;padding:0}.hx:hover{border-color:#ffc400;color:#ffc400}
  .hb{font-size:16px;line-height:1.45;color:#bbb;margin:8px 0 4px}.hb[hidden]{display:none}
  .stw{flex-wrap:wrap;align-content:flex-start}
  .stnav{flex:0 0 100%;display:flex;gap:8px;margin-bottom:-8px}
  .stnav button{font:inherit;font-size:20px;font-weight:600;color:#ddd;background:#1b1b1b;border:1px solid #444;border-radius:9px;padding:7px 20px;cursor:pointer}
  .stnav .hnav{margin-left:auto;width:46px;height:46px;border-radius:50%;padding:0;font-size:26px;font-weight:700;color:#ffc400;border-color:#777}
  .stnav .hnav:hover{border-color:#ffc400}
  .stnav button.act{color:#ffc400;border-color:#ffc400;background:#2b2610}
  .stbody{flex:0 0 100%;display:flex;gap:26px;min-height:0}
  .stmsg .sth{display:inline-block;margin-bottom:10px;color:#eee}
  .stmsg.sm{margin:40px auto;font-size:20px}
  .stmsg.left{text-align:left}.stmsg ul{margin:14px 0;padding-left:28px}.stmsg li{margin:6px 0}.stmsg b{color:#ffc400;font-weight:600}
  .stnote{font-size:16px;color:#aaa;max-width:980px}
  .stc .bar{fill:#ffc400}.stc .bar.part{fill:#ffc400;opacity:.45}.stc .bar.wood{fill:#a5673f}.stc .ref{stroke:#ff7a1a;stroke-width:5;stroke-linecap:round}
  .stlg .lb{border-radius:3px;background:#ffc400}.stlg .lb.wd{background:#a5673f}
  .stc .pv{fill:none;stroke:#5aa9ff;stroke-width:3;stroke-dasharray:9 6;stroke-linejoin:round}
  .stc .pvd{fill:#5aa9ff;stroke:#111;stroke-width:1.5}
  .useh{display:flex;align-items:center;gap:14px;margin-bottom:4px}
  .seg{display:inline-flex;border:1px solid #444;border-radius:9px;overflow:hidden}
  .seg button{font:inherit;font-size:17px;font-weight:600;color:#ccc;background:#1b1b1b;border:0;padding:6px 16px;cursor:pointer}
  .seg button.act{color:#111;background:#ffc400}
  /* values of a chart: text tabs, unlike the switches */
  .vtabs{display:flex;flex-wrap:wrap;gap:0 20px}
  .useh .seg+.vtabs{padding-left:18px;border-left:1px solid #444}
  .vtabs button{font:inherit;font-size:17px;font-weight:500;color:#aaa;background:none;border:0;border-bottom:3px solid transparent;padding:5px 1px 4px;cursor:pointer}
  .vtabs button:hover{color:#eee}
  .vtabs button.act{color:#ffc400;font-weight:600;border-bottom-color:#ffc400}
  .mnav{display:inline-flex;align-items:center;gap:10px;font-size:19px;font-weight:600;color:#eee}
  .mnav button{flex:none;display:flex;align-items:center;justify-content:center;width:36px;height:36px;border-radius:50%;border:1px solid #555;background:#222;color:#ffc400;cursor:pointer;padding:0}
  .mnav button:not(:disabled):hover{border-color:#ffc400}
  .mnav button:disabled{opacity:.3;cursor:default}
  .mnav span{min-width:240px;text-align:center}
  .stlg .lp{width:26px;height:4px;border-radius:2px;background:#5aa9ff}
  .ctiles{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.ctiles .stt{min-width:0;overflow-wrap:anywhere}
  .dlist{flex:1;display:flex;flex-direction:column;gap:16px;min-width:0}
  .dlist .stt.dl{max-height:none;overflow-y:auto;flex:1}
  .drow label{display:flex;align-items:center;gap:6px;font-size:14px;color:#999}
  .drow .miss{font-style:normal;color:#ff9a4a}
  .dlh{display:flex;align-items:center;justify-content:space-between}
  .stw .rescan{font:inherit;font-size:15px;color:#ddd;background:#2a2a2a;border:1px solid #555;border-radius:7px;padding:5px 12px;cursor:pointer}
  .ctiles .stt .v{font-size:28px}.ctiles .stt .v.sm{font-size:21px;line-height:1.25}
  .stc .zero{fill:#777}.stc .bar.dim{opacity:.4}
  .stc .av{fill:none;stroke:#ffc400;stroke-width:3;stroke-linecap:round}
  .stc .rv{fill:none;stroke:#ff7a1a;stroke-width:3;stroke-linecap:round}
  .stc .hit{fill:transparent;stroke:none}
  .stlg .lr7{width:26px;height:4px;border-radius:2px;background:#ff7a1a}
  .stlg .lb.dim{opacity:.4}.stlg .la{width:26px;height:4px;border-radius:2px;background:#ffc400}
  .stc .kl{fill:none;stroke:#ffc400;stroke-width:4;stroke-linejoin:round}.stc .kld{fill:#ffc400;stroke:#111;stroke-width:1.5}
  .stc .kl.es{opacity:.55;stroke-dasharray:4 9;stroke-linecap:round}.stc .kld.es{fill:#1b1b1b;stroke:#ffc400;stroke-width:2.5}
  .stlg .le{width:26px;height:0;border-top:4px dotted #ffc400;opacity:.7}
  .stlg .lk{width:26px;height:5px;border-radius:3px;background:#ffc400}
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
  /* phone held upright: one column, the forecast first */
  .phone .stnav{flex-wrap:wrap;gap:6px;margin:0 0 10px}.phone .stnav button{font-size:14px;padding:7px 11px}
  .phone .stnav .hnav{width:36px;height:36px;padding:0;font-size:18px}
  .phone .stbody{flex-direction:column;gap:10px}.phone .sts{display:contents}.phone .stt.fc{order:-1}
  .phone .stc svg:not(.chev){width:100%;height:auto;box-sizing:border-box}
  .phone .stlg{flex-wrap:wrap;gap:4px 14px;font-size:13px}.phone .stlg .n{margin-left:0}
  .phone .stt{padding:10px 12px}.phone .stt .h{font-size:14px}.phone .stt .x,.phone .hlink{font-size:13px}
  .phone .stt .v{font-size:23px;margin:2px 0}.phone .ctiles{gap:8px}.phone .ctiles .stt .v{font-size:20px}.phone .ctiles .stt .v.sm{font-size:16px}
  .phone .useh{flex-wrap:wrap;gap:8px 12px}.phone .seg button,.phone .vtabs button{font-size:14px}.phone .vtabs{gap:0 14px}
  .phone .useh .seg+.vtabs{padding-left:0;border-left:0}
  .phone .mnav{flex:1;justify-content:space-between;font-size:14px;gap:6px}.phone .mnav span{min-width:0;white-space:nowrap}
  .phone .stt .h.big{font-size:16px}.phone .urow{font-size:15px;gap:10px}.phone .urow b{text-align:right}.phone .urow i{font-size:13px}
  .phone .dlist{gap:10px}.phone .drow{flex-wrap:wrap;font-size:15px}.phone .drow .dd{width:auto;flex:1 0 100%}.phone .drow .dk{width:auto}
  .phone .drow input{width:84px}.phone .drow input[type=date]{width:150px}.phone .dlh{gap:8px;flex-wrap:wrap}
  .phone .hov{position:fixed}.phone .hpanel,.phone .hpanel:has(.hgrid){width:94%;padding:20px 16px}
  .phone .hh{font-size:18px}.phone .htxt{font-size:15px}.phone .hgrid{grid-template-columns:minmax(0,1fr);gap:14px}
  .stt .h.big{font-size:21px;color:#eee;font-weight:600}
`;

// arrows of the page buttons, drawn so that they sit in the middle of the circle
const chevron = (d) => `<svg class="chev" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"><path d="${d}"/></svg>`;
const PREV = chevron("M15 5l-7 7 7 7");
const NEXT = chevron("M9 5l7 7-7 7");

// smooth path through points [[x, y], ...] without overshoot (monotone cubic)
const smooth = (pts) => {
  const n = pts.length;
  const d = [], m = [];
  for (let i = 0; i < n - 1; i++) d.push((pts[i + 1][1] - pts[i][1]) / (pts[i + 1][0] - pts[i][0]));
  for (let i = 0; i < n; i++) {
    if (i === 0) m.push(d[0]);
    else if (i === n - 1) m.push(d[n - 2]);
    else m.push(d[i - 1] * d[i] <= 0 ? 0 : (d[i - 1] + d[i]) / 2);
  }
  let s = `M${pts[0][0].toFixed(1)},${pts[0][1].toFixed(1)}`;
  for (let i = 0; i < n - 1; i++) {
    const [x0, y0] = pts[i], [x1, y1] = pts[i + 1], h = (x1 - x0) / 3;
    s += ` C${(x0 + h).toFixed(1)},${(y0 + m[i] * h).toFixed(1)} ${(x1 - h).toFixed(1)},${(y1 - m[i + 1] * h).toFixed(1)} ${x1.toFixed(1)},${y1.toFixed(1)}`;
  }
  return s;
};

// YYYY-MM-DD of a date in local time (toISOString would give the UTC day)
const localDay = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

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
      // consumption and boiler show up as soon as their values are selected
      if (d && ((d.months && d.months.length) || d.has_use)) views.push("use");
      if (d && ((d.boiler && d.boiler.months && d.boiler.months.length) || d.has_boiler)) views.push("boiler");
      if (d && d.deliveries) views.push("deliv");
      const view = views.includes(this._statsView) ? this._statsView : views[0];
      const body = view === "sig" ? (d && d.signature ? this._statsHtml(d.signature) : this._statusHtml(d && d.status)) : view === "cost" ? this._costHtml(d) : view === "deliv" ? this._delivHtml(d) : view === "boiler" ? this._boilerHtml(d) : this._useHtml(d);
      // one "?" per view, at the right end of the view buttons
      const help = body.includes('data-hb="') ? `<button class="hq hnav" data-help="view" title="${this._t("h_label")}">?</button>` : "";
      const tabs = views.length > 1 ? views.map((v) => `<button data-v="${v}" class="${v === view ? "act" : ""}">${this._t(`sv_${v}`)}</button>`).join("") : "";
      const nav = tabs || help ? `<div class="stnav">${tabs}${help}</div>` : "";
      box.innerHTML = `${nav}<div class="stbody">${body}</div>`;
      box.querySelectorAll(".stnav button[data-v]").forEach((b) => b.addEventListener("click", () => {
        this._statsView = b.dataset.v;
        this._helpModal = null;
        this._renderStats(box);
      }));
      if (view === "deliv") this._bindCost(box);
      box.querySelectorAll("[data-bp]").forEach((b) => b.addEventListener("click", () => {
        this._boilerPart = b.dataset.bp;
        this._renderStats(box);
      }));
      box.querySelectorAll("[data-bm]").forEach((b) => b.addEventListener("click", () => {
        this._boilerMetric = b.dataset.bm;
        this._renderStats(box);
      }));
      box.querySelectorAll("[data-ym]").forEach((b) => b.addEventListener("click", () => {
        this._useYearOff = Math.max(0, (this._useYearOff || 0) + Number(b.dataset.ym));
        this._renderStats(box);
      }));
      box.querySelectorAll("[data-um]").forEach((b) => b.addEventListener("click", () => {
        this._useMode = b.dataset.um;
        this._renderStats(box);
      }));
      box.querySelectorAll("[data-mm]").forEach((b) => b.addEventListener("click", () => {
        const months = [...new Set((d.days || []).map((r) => r[0].slice(0, 7)))];
        const cur = months.includes(this._useMonth) ? this._useMonth : months[months.length - 1];
        const next = months[months.indexOf(cur) + Number(b.dataset.mm)];
        if (next) { this._useMonth = next; this._renderStats(box); }
      }));
      box.querySelectorAll(".hq").forEach((b) => b.addEventListener("click", () => {
        this._helpModal = b.dataset.help;
        this._showHelp(box);
      }));
      // an open explanation stays open when the values refresh
      this._showHelp(box);
      this._bindTips(box);
    },

    // why there is no energy signature yet, and what to do
    _statusHtml(st) {
      const fill = (txt, map) => txt.replace(/\{(\w+)\}/g, (m, k) => (k in map ? map[k] : m));
      const msg = (cls, html, help) => `<div class="stmsg${cls}">${html}${this._help("st", this._t(help))}</div>`;
      // first line in bold: it works, it only needs time (or values)
      const head = (key) => `<b class="sth">${this._t(key)}</b><br>`;
      if (!st) return msg("", head("s_head") + this._t("s_none"), "h_collect");
      if (st.state === "missing") {
        const list = st.missing
          .map((m) => `<li><b>${esc(this._t(`r_${m.role}`))}</b>${m.name ? `: ${esc(m.name)}` : ""}</li>`).join("");
        return msg(" left", `${head("s_head_missing")}${this._t("s_missing")}<ul>${list}</ul>${this._t("s_pick")}`, "h_missing");
      }
      if (st.state === "no_source") return msg("", this._t("s_nosource"), "h_nosource");
      if (st.state === "low_fit") return msg("", this._t("s_lowfit"), "h_lowfit");
      if (!st.days) return msg("", head("s_head") + this._t("s_none"), "h_collect");
      const days = fill(this._t("s_collect"), { days: st.days, heat: st.heating_days || 0 });
      const when = st.ready ? fill(this._t("s_ready"), { date: this._date(st.ready) }) : this._t("s_summer");
      return msg("", `${head("s_head")}${days}<br>${when}`, "h_collect");
    },

    // tooltips in the charts: drawn into the SVG at once (the browser's own title
    // tooltip waits a few seconds and does not show on touch)
    _bindTips(box) {
      box.querySelectorAll(".stc svg:not(.chev)").forEach((svg) => {
        const NS = "http://www.w3.org/2000/svg";
        const tip = document.createElementNS(NS, "g");
        tip.setAttribute("class", "tip");
        const bg = document.createElementNS(NS, "rect");
        const tx = document.createElementNS(NS, "text");
        tip.append(bg, tx);
        const vb = svg.viewBox.baseVal;
        const mark = (text) => svg.querySelectorAll("[data-tip]").forEach((el) => el.classList.toggle("on", el.dataset.tip === text));
        const hide = () => { tip.remove(); mark(null); };
        const show = (el, touch) => {
          if (!el || !el.dataset || !el.dataset.tip) { hide(); return; }
          svg.appendChild(tip);
          tx.textContent = el.dataset.tip;
          const r = el.getBBox();
          let w = tx.getComputedTextLength() + 24;
          // too long for the chart (phone): one line per value
          const lines = w > vb.width - 8 ? el.dataset.tip.split(/ · | (?=\()/) : [];
          if (lines.length) {
            tx.textContent = "";
            const spans = lines.map((s) => {
              const sp = document.createElementNS(NS, "tspan");
              sp.textContent = s;
              tx.append(sp);
              return sp;
            });
            w = Math.min(vb.width - 8, Math.max(...spans.map((sp) => sp.getComputedTextLength())) + 24);
          }
          const h = 36 + 24 * Math.max(0, lines.length - 1);
          let x = r.x + r.width / 2 - w / 2;
          x = Math.max(4, Math.min(vb.width - w - 4, x));
          // under a sliding finger it stays at the top instead of jumping with the height of the bars
          const y = touch ? 4 : r.y > h + 24 ? r.y - h - 10 : Math.min(r.y + r.height + 10, vb.height - h - 4);
          bg.setAttribute("x", x); bg.setAttribute("y", y); bg.setAttribute("width", w); bg.setAttribute("height", h); bg.setAttribute("rx", 8);
          tx.setAttribute("x", x + 12); tx.setAttribute("y", y + 25);
          [...tx.children].forEach((sp, i) => { sp.setAttribute("x", x + 12); sp.setAttribute("y", y + 25 + 24 * i); });
        };
        svg.addEventListener("pointerover", (e) => { if (e.pointerType !== "touch") show(e.target.closest("[data-tip]")); });
        svg.addEventListener("pointerleave", (e) => { if (e.pointerType !== "touch") hide(); });

        // touch: the value next to the finger, also while it slides across the chart; each new
        // value is felt in the Home Assistant app. The last one stays until the next touch.
        let spots = null, from = null;
        const open = (el) => { show(el, true); mark(el.dataset.tip); };
        const nearest = (e) => {
          let best = null, min = Infinity;
          for (const s of spots) {
            // the points of the energy signature lie anywhere, all other values side by side
            const d = Math.hypot((e.clientX - s.x) * (s.free ? 1 : 20), e.clientY - s.y);
            if (d < min) { min = d; best = s.el; }
          }
          return best;
        };
        svg.addEventListener("pointerdown", (e) => {
          if (e.pointerType !== "touch" || !e.isPrimary) return;
          const bars = svg.querySelectorAll("rect[data-tip]");
          const free = "free" in svg.dataset;
          spots = [...(bars.length ? bars : svg.querySelectorAll("[data-tip]"))].map((el) => {
            const b = el.getBoundingClientRect();
            return { el, free, x: b.x + b.width / 2, y: b.y + b.height / 2 };
          });
          from = e.clientX;
          const el = e.target.closest("[data-tip]") || nearest(e);
          if (el) open(el);
        });
        svg.addEventListener("pointermove", (e) => {
          if (!spots || e.pointerType !== "touch" || !e.isPrimary) return;
          if (from !== null && Math.abs(e.clientX - from) < 6) return; // still a tap
          from = null;
          const el = nearest(e);
          if (!el || el.classList.contains("on")) return;
          open(el);
          window.dispatchEvent(new CustomEvent("haptic", { detail: "selection" }));
        });
        svg.addEventListener("pointerup", () => { spots = null; });
        svg.addEventListener("pointercancel", () => { spots = null; hide(); }); // the page scrolls
        svg._hideTip = hide;
      });
      // a touch elsewhere closes the open value
      box.onpointerdown = (e) => box.querySelectorAll(".stc svg:not(.chev)").forEach((svg) => {
        if (svg._hideTip && !svg.contains(e.target)) svg._hideTip();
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

    // size of a chart: on a phone smaller and less wide, so its text stays readable there
    _chartSize(h) {
      return this._small ? [560, 430] : [1000, h + this._extra()];
    },

    // labels of the x axis that fit: counted from the right, the latest one always shows
    _labelFits(i, n) {
      return !this._small || (n - 1 - i) % Math.ceil(n / 8) === 0;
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
    _bars(bars, fmt, W = 1000, Hh = 560, axisFmt = fmt, axisUnit = "") {
      const L = this._small ? 74 : 110, R = 20, T = 24, B = this._small ? 48 : 70;
      const maxRaw = Math.max(1, ...bars.map((b) => Math.max(b.v || 0, b.ref || 0, b.prev || 0, b.avg || 0, b.refAvg || 0)));
      const step = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000].find((s) => maxRaw / s <= 6) || 50000;
      const max = Math.ceil(maxRaw / step) * step;
      const Y = (v) => T + (1 - v / max) * (Hh - T - B);
      const bw = (W - L - R) / bars.length;
      // the unit once, below the axis
      let g = axisUnit ? `<text x="${L - 12}" y="${Hh - B + 30}" class="ax" text-anchor="end">${axisUnit}</text>` : "";
      for (let y = 0; y <= max; y += step) g += `<line x1="${L}" x2="${W - R}" y1="${Y(y)}" y2="${Y(y)}" class="gl"/><text x="${L - 12}" y="${Y(y) + 7}" class="ax" text-anchor="end">${axisFmt(y)}</text>`;
      bars.forEach((b, i) => {
        const x = L + i * bw;
        const wood = Math.min(b.wood || 0, b.v || 0);
        if (b.v === 0) g += `<rect x="${x + bw * 0.18}" y="${Y(0) - 4}" width="${bw * 0.64}" height="4" rx="2" class="zero" data-tip="${esc(`${b.tipLabel || b.label}: ${fmt(0)}${b.tip || ""}`)}"></rect>`;
        else if (b.v != null) g += `<rect x="${x + bw * 0.18}" y="${Y(b.v - wood)}" width="${bw * 0.64}" height="${Y(0) - Y(b.v - wood)}" rx="${wood ? 0 : 5}" class="${b.cls || "bar"}" data-tip="${esc(`${b.tipLabel || b.label}: ${fmt(b.v)}${b.tip || ""}`)}"></rect>`;
        // Twin: the converted log wood on top of the pellets
        if (wood) g += `<rect x="${x + bw * 0.18}" y="${Y(b.v)}" width="${bw * 0.64}" height="${Y(0) - Y(wood)}" rx="0" class="wood ${b.cls || "bar"}" data-tip="${esc(`${b.tipLabel || b.label}: ${fmt(b.v)}${b.tip || ""}`)}"></rect>`;
        if (b.ref != null) g += `<line x1="${x + bw * 0.1}" x2="${x + bw * 0.9}" y1="${Y(b.ref)}" y2="${Y(b.ref)}" class="ref"/>`;
        g += `<text x="${x + bw / 2}" y="${Hh - B + 30}" class="ax" text-anchor="middle">${b.days || this._labelFits(i, bars.length) ? b.label : ""}</text>`;
      });
      // moving averages (use and expected): thin smooth curves over the dimmed bars;
      // invisible wide dots carry the tooltips
      const curve = (key, cls, label) => {
        const pts = [];
        bars.forEach((b, i) => { if (b[key] != null) pts.push([L + i * bw + bw / 2, Y(b[key]), b]); });
        if (pts.length > 1) g += `<path class="${cls}" d="${smooth(pts)}"/>`;
        pts.forEach(([x, y, b]) => {
          g += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="11" class="hit" data-tip="${esc(`${b.tipLabel || b.label}: ${label} ${fmt(b[key])}${b.unit ? ` ${b.unit}` : ""}`)}"></circle>`;
        });
      };
      curve("refAvg", "rv", this._t("u_ref7"));
      curve("avg", "av", this._t("u_avg7"));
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

    // explanations behind a "?": hidden until clicked, open ones stay open on re-render
    _helpBody(key, html) {
      return `<div class="hb" data-hb="${key}" hidden>${html}</div>`;
    },

    // schematic energy signature for the explanation: heating limit, slope, base consumption
    _sigFigure() {
      const X0 = 60, Y0 = 270, XB = 330, YB = 215, X1 = 440;
      const lineY = (x) => (x >= XB ? YB : YB - (XB - x) * 0.62);
      // fixed pseudo-random scatter around the curve
      const dots = [];
      for (let i = 0; i < 34; i++) {
        const x = 75 + ((i * 53) % 355);
        const y = lineY(x) + (((i * 37) % 23) - 11) * (x < XB ? 1.25 : 0.55);
        dots.push(`<circle cx="${x}" cy="${y.toFixed(1)}" r="3.6" fill="${i % 3 ? "#8a8a8a" : "#ffc400"}" opacity=".85"/>`);
      }
      const ax = 205, ay = lineY(ax), bx = ax + 50, by = lineY(bx);
      const t = (k) => esc(this._t(k));
      return `<svg viewBox="0 0 470 320" xmlns="http://www.w3.org/2000/svg" font-family="inherit">
        <defs><marker id="ha" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0L10,5L0,10z" fill="#999"/></marker><marker id="hb" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0L10,5L0,10z" fill="#fff"/></marker></defs>
        <line x1="${X0}" y1="${Y0}" x2="${X1 + 15}" y2="${Y0}" stroke="#999" stroke-width="1.5" marker-end="url(#ha)"/>
        <line x1="${X0}" y1="${Y0}" x2="${X0}" y2="22" stroke="#999" stroke-width="1.5" marker-end="url(#ha)"/>
        <text x="${X1 + 10}" y="${Y0 + 26}" fill="#bbb" font-size="14" text-anchor="end">${t("st_x")}</text>
        <text x="${X0 - 12}" y="${(Y0 + 22) / 2}" fill="#bbb" font-size="14" text-anchor="middle" transform="rotate(-90 ${X0 - 12} ${(Y0 + 22) / 2})">${t("u_used")} ${t("st_y")}</text>
        ${dots.join("")}
        <line x1="${XB}" y1="${Y0}" x2="${XB}" y2="40" stroke="#ddd" stroke-width="1.5" stroke-dasharray="6 5" opacity=".7"/>
        <text x="${XB}" y="34" fill="#eee" font-size="15" font-weight="600" text-anchor="middle">${t("st_balance")}</text>
        <polyline points="70,${lineY(70).toFixed(1)} ${XB},${YB} ${X1},${YB}" fill="none" stroke="#ff7a1a" stroke-width="3.5" stroke-linejoin="round"/>
        <path d="M${ax},${ay.toFixed(1)} L${bx},${ay.toFixed(1)} L${bx},${by.toFixed(1)}" fill="none" stroke="#fff" stroke-width="1.6"/>
        <text x="${(ax + bx) / 2}" y="${(ay - 7).toFixed(1)}" fill="#fff" font-size="13" text-anchor="middle">1 °C</text>
        <text x="${bx + 8}" y="${((ay + by) / 2 + 5).toFixed(1)}" fill="#fff" font-size="14" font-weight="600">${t("st_slope")}</text>
        <line x1="${X1 - 22}" y1="${Y0 - 2}" x2="${X1 - 22}" y2="${YB + 4}" stroke="#fff" stroke-width="1.6" marker-end="url(#hb)" marker-start="url(#hb)"/>
        <text x="${X1 - 30}" y="${(Y0 + YB) / 2 + 5}" fill="#fff" font-size="14" font-weight="600" text-anchor="end">${t("st_base")}</text>
      </svg>`;
    },

    // the explanation over the whole tab, the rest blurred behind it
    _showHelp(box) {
      box.querySelectorAll(".hov").forEach((o) => o.remove());
      if (this._helpKey) document.removeEventListener("keydown", this._helpKey);
      const parts = this._helpModal ? [...box.querySelectorAll("[data-hb]")].map((b) => b.innerHTML) : [];
      if (!parts.length) return;
      // the overlay needs a positioned box; the card's box already fills the tab
      if (getComputedStyle(box).position === "static") box.style.position = "relative";
      const ov = document.createElement("div");
      ov.className = "hov";
      ov.innerHTML = `<div class="hpanel"><button class="hx" title="✕">✕</button><div class="hh">${this._t("h_label")}</div><div class="htxt">${parts.join("<br><br>")}</div></div>`;
      const close = () => {
        this._helpModal = null;
        this._showHelp(box);
      };
      ov.addEventListener("click", (e) => { if (e.target === ov) close(); });
      ov.querySelector(".hx").addEventListener("click", close);
      this._helpKey = (e) => { if (e.key === "Escape") close(); };
      document.addEventListener("keydown", this._helpKey);
      box.appendChild(ov);
    },

    // "?" with a label and the text below it (right column of a view)
    _help(key, html) {
      return this._helpBody(key, html);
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
      const months = (d.months || []).slice(-12).filter((m) => m.cost != null);
      const chart = months.length
        ? this._bars(months.map((m) => ({ label: this._date(`${m.month}-15`, { month: "short" }), v: m.cost, prev: m.prev_cost })), (v) => this._money(v, cur), ...this._chartSize(560), (v) => this._money0(v, cur))
          + (months.some((m) => m.prev_cost != null) ? `<div class="stlg"><span><i class="lb"></i>${this._t("sv_cost")}</span><span><i class="lp"></i>${this._t("u_prev")}</span></div>` : "")
        : `<div class="stmsg sm">${this._t("c_none")}</div>`;
      const noStock = ((d.status && d.status.missing) || []).find((m) => m.role === "stock");
      const stockHint = noStock ? `<div class="stnote">${this._t("s_stock").replace("{name}", esc(noStock.name || ""))}</div>` : "";
      const est = d.costs_estimated ? `<div class="stnote">${this._t("c_est")}</div>` : "";
      return `<div class="stc">${chart}${est}${stockHint}</div>
        <div class="sts"><div class="ctiles">${tiles}</div>${this._help("cost", `${this._t("c_how")}${d.costs_estimated ? `<br><br>${this._t("c_est_help")}` : ""}`)}</div>`;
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
        ? `<div class="stt dadd"><div class="h hrow">${this._t("c_add")}</div>${this._helpBody("add", this._t("c_add_txt"))}<div class="drow"><input class="na-day" type="date" value="${localDay(new Date())}"><label>${this._t("c_amount")}<input class="na-kg" type="number" min="0.1" step="${chips ? "0.1" : step}"></label>${unitPick}<label>${this._t("c_eur")}<input class="na-eur" type="number" min="0" step="0.01"></label><button class="na-save">${this._t("c_save")}</button></div></div>`
        : `<div class="stnote">${this._t("c_admin")}</div>`;
      const scan = admin && d.fuel_unit === "kg" && !chips ? `<button class="rescan">${this._t("c_rescan")}</button>` : "";
      return `<div class="dlist">${add}<div class="stt dl"><div class="h dlh">${this._t("c_deliv")}${scan}</div>${this._scanMsg ? `<div class="x">${this._scanMsg}</div>` : ""}${rows || `<div class="x">${this._t("c_nodeliv")}</div>`}</div></div>`;
    },

    _bindCost(box) {
      const entry = this._topo.entry_id;
      const save = async (payload) => {
        try {
          const data = await this._hass.callWS({ type: "eta_webservices/delivery/save", entry_id: entry, ...payload });
          if (!this.shadowRoot.contains(box)) return;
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
            if (!this.shadowRoot.contains(box)) return;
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
          if (!this.shadowRoot.contains(box)) return;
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

    // Twin: how a consumption is made up, for the tooltip
    _mix(fmt, u) {
      return (used, wood) => (wood ? ` (${this._t("u_pellets")} ${fmt(used - wood)} ${u}, ${this._t("u_wood")} ${fmt(wood)} ${u})` : "");
    },

    _usedLegend(d, dim) {
      return d.twin
        ? `<span><i class="lb${dim}"></i>${this._t("u_pellets")} (${d.unit})</span><span><i class="lb wd${dim}"></i>${this._t("u_wood")} (${d.unit})</span>`
        : `<span><i class="lb${dim}"></i>${this._t("u_used")} (${d.unit})</span>`;
    },

    _useHtml(d) {
      const u = d.unit;
      const months = d.months || [];
      if (!months.length) return `<div class="stmsg"><b class="sth">${this._t("s_head")}</b><br>${this._t("u_none")}</div>`;
      const days = d.days || [];
      // months or the days of one month, switched above the chart
      const mode = this._useMode === "day" && days.length ? "day" : "month";
      const seg = days.length ? `<div class="seg"><button data-um="month" class="${mode === "month" ? "act" : ""}">${this._t("u_months")}</button><button data-um="day" class="${mode === "day" ? "act" : ""}">${this._t("u_days")}</button></div>` : "";
      if (mode === "day") return this._useDaysHtml(d, seg);
      // twelve months at a time (six on a phone); the arrows page back by as many
      const per = this._small ? 6 : 12;
      const all = months;
      const pages = Math.max(1, Math.ceil(all.length / per));
      const off = Math.min(this._useYearOff || 0, pages - 1);
      const end = all.length - per * off;
      // the oldest page is filled up as well
      const win = all.slice(Math.max(0, end - per), Math.max(end, Math.min(per, all.length)));
      const span = (m) => this._date(`${m.month}-15`, { month: "short", year: "numeric" });
      // the year only once when both ends are in the same one
      const [from, to] = [win[0], win[win.length - 1]];
      const range = `${from.month.slice(0, 4) === to.month.slice(0, 4) ? this._date(`${from.month}-15`, { month: "short" }) : span(from)} – ${span(to)}`;
      const ynav = pages > 1 ? `<div class="mnav"><button data-ym="1"${off < pages - 1 ? "" : " disabled"}>${PREV}</button><span>${range}</span><button data-ym="-1"${off > 0 ? "" : " disabled"}>${NEXT}</button></div>` : "";
      const fmt = (v) => this._num(v, 0);
      const mix = this._mix(fmt, u);
      const chart = this._bars(win.map((m) => {
        const full = m.days >= 28;
        const temp = m.temp != null ? ` · Ø ${this._num(m.temp, 1)} °C` : "";
        const usual = m.expected ? ` · ${this._t("u_usual_tip")}: ${fmt(m.expected)} ${u}` : "";
        const wood = d.kwh_per_rm ? ` · ≈ ${this._num(m.used / d.kwh_per_rm, 1)} rm` : "";
        return { label: this._date(`${m.month}-15`, { month: "short" }), v: m.used, ref: m.expected, prev: m.prev_used, unit: u, wood: m.wood, cls: full ? "bar" : "bar part", tip: ` ${u}${mix(m.used, m.wood)}${wood}${temp}${usual}${full ? "" : ` · ${this._t("u_partial")}`}` };
      }), fmt, ...this._chartSize(550), fmt, u);
      const legend = `<div class="stlg">${this._usedLegend(d, "")}${win.some((m) => m.expected) ? `<span><i class="lc"></i>${this._t("u_usual")}</span>` : ""}${win.some((m) => m.prev_used != null) ? `<span><i class="lp"></i>${this._t("u_prev")}</span>` : ""}</div>`;
      // does the consumption fit the outside temperature of the month?
      const rows = win.filter((m) => m.expected && m.days >= 28).slice(-6).reverse().map((m) => {
        const pct = Math.round((m.used / m.expected - 1) * 100);
        const verdict = Math.abs(pct) <= 5 ? this._t("u_normal") : this._t(pct > 0 ? "u_more" : "u_less").replace("{p}", Math.abs(pct));
        return `<div class="urow"><span>${this._date(`${m.month}-15`, { month: "long" })}${m.temp != null ? ` <i>Ø ${this._num(m.temp, 1)} °C</i>` : ""}</span><b class="${pct > 5 ? "up" : pct < -5 ? "dn" : ""}">${verdict}</b></div>`;
      }).join("");
      const fit = rows ? `<div class="stt"><div class="h big hrow">${this._t("u_fit_q")}</div>${this._helpBody("use", this._t("u_fit_txt"))}${rows}</div>` : "";
      return `<div class="stc">${seg || ynav ? `<div class="useh">${seg}${ynav}</div>` : ""}${chart}${legend}</div><div class="sts">${fit}</div>`;
    },

    // the days of one month: use per day, expected from the signature, ignitions
    _useDaysHtml(d, seg) {
      const u = d.unit;
      const rows = d.days;
      const monthsAvail = [...new Set(rows.map((r) => r[0].slice(0, 7)))];
      const month = monthsAvail.includes(this._useMonth) ? this._useMonth : monthsAvail[monthsAvail.length - 1];
      const at = monthsAvail.indexOf(month);
      const [y, m] = month.split("-").map(Number);
      const n = new Date(y, m, 0).getDate();
      const byDay = Object.fromEntries(rows.filter((r) => r[0].startsWith(month)).map((r) => [Number(r[0].slice(8)), r]));
      const fmt = (v) => this._num(v, u === "kg" ? 1 : 0);
      const mix = this._mix(fmt, u);
      // mean of the last 7 calendar days (the boiler may fire only every second day)
      const useBy = Object.fromEntries(rows.filter((r) => r[1] != null).map((r) => [r[0], r[1]]));
      const refBy = Object.fromEntries(rows.filter((r) => r[2] != null).map((r) => [r[0], r[2]]));
      const avg7 = (iso, by = useBy) => {
        const end = new Date(`${iso}T12:00:00`);
        const vals = [];
        for (let j = 0; j < 7; j++) {
          const day = localDay(new Date(end.getFullYear(), end.getMonth(), end.getDate() - j));
          if (by[day] != null) vals.push(by[day]);
        }
        return vals.length >= 4 ? vals.reduce((s, v) => s + v, 0) / vals.length : null;
      };
      const bars = [];
      for (let k = 1; k <= n; k++) {
        const r = byDay[k];
        const iso = `${month}-${String(k).padStart(2, "0")}`;
        const temp = r && r[3] != null ? ` · Ø ${this._num(r[3], 1)} °C` : "";
        const exp = r && r[2] != null ? ` · ${this._t("u_usual_tip")}: ${fmt(r[2])} ${u}` : "";
        const ign = r && r[4] != null ? ` · ${this._num(r[4], 0)} ${this._t("d_ign")}` : "";
        bars.push({ days: true, label: (this._small ? k === 1 || k % 5 === 0 : k % 2 || n < 20) ? String(k) : "", v: r ? r[1] : null, ref: null, unit: u, wood: r ? r[5] : null, cls: "bar dim", avg: r ? avg7(iso) : null, refAvg: r && r[2] != null ? avg7(iso, refBy) : null,
          tipLabel: this._date(iso, { weekday: "short", day: "numeric", month: "long" }), tip: ` ${u}${r ? mix(r[1], r[5]) : ""}${temp}${exp}${ign}` });
      }
      const chart = this._bars(bars, fmt, ...this._chartSize(510), (v) => this._num(v, 0), u);
      const title = this._date(`${month}-15`, { month: "long", year: "numeric" });
      const nav = `<div class="mnav"><button data-mm="-1"${at > 0 ? "" : " disabled"}>${PREV}</button><span>${title}</span><button data-mm="1"${at < monthsAvail.length - 1 ? "" : " disabled"}>${NEXT}</button></div>`;
      const has = (i) => rows.some((r) => r[0].startsWith(month) && r[i] != null);
      const legend = `<div class="stlg">${this._usedLegend(d, " dim")}<span><i class="la"></i>${this._t("u_avg7")}</span>${has(2) ? `<span><i class="lr7"></i>${this._t("u_ref7")}</span>` : ""}</div>`;
      // the month in numbers
      const inMonth = Object.values(byDay);
      const vals = (i) => inMonth.map((r) => r[i]).filter((v) => v != null);
      const sum = (a) => a.reduce((s, v) => s + v, 0);
      const used = vals(1), temps = vals(3), ign = vals(4), exp = inMonth.filter((r) => r[1] != null && r[2] != null);
      const tile = (h, v, x, sm) => `<div class="stt"><div class="h">${h}</div><div class="v${sm ? " sm" : ""}">${v}</div>${x ? `<div class="x">${x}</div>` : ""}</div>`;
      const dev = exp.length ? Math.round((sum(exp.map((r) => r[1])) / sum(exp.map((r) => r[2])) - 1) * 100) : null;
      const tiles = [
        used.length ? tile(this._t("u_sum"), `${this._num(sum(used), 0)} ${u}`, `${this._num(sum(used) / used.length, u === "kg" ? 1 : 0)} ${u} ${this._t("u_per_day")}`) : "",
        used.length ? (() => {
          const fire = used.filter((v) => v > 0);
          return tile(this._t("u_fire_days"), `${fire.length} / ${used.length}`, fire.length ? this._t("u_fire_txt").replace("{v}", `${fmt(sum(fire) / fire.length)} ${u}`) : "");
        })() : "",
        temps.length ? tile(this._t("u_temp"), `${this._num(sum(temps) / temps.length, 1)} °C`, "") : "",
        dev != null ? tile(this._t("u_fit_q"), Math.abs(dev) <= 5 ? this._t("u_normal") : this._t(dev > 0 ? "u_more" : "u_less").replace("{p}", Math.abs(dev)), "", true) : "",
        ign.length ? tile(this._t("d_avg"), this._num(sum(ign) / ign.length, 1), `${this._num(sum(ign), 0)} ${this._t("d_ign")} ${this._t("u_in_month")}`) : "",
      ].join("");
      const help = this._helpBody("days", `${this._t("d_help")}${ign.length ? `<br>${this._t("d_help_ign")}` : ""}`);
      return `<div class="stc"><div class="useh">${seg}${nav}</div>${chart}${legend}</div><div class="sts"><div class="ctiles">${tiles}</div>${help}</div>`;
    },

    // line per month (SVG) with last year dashed; points: [{label, v, prev, tip}]
    _lines(points, fmt, W, Hh, zero, axisUnit = "") {
      const L = this._small ? 74 : 110, R = 20, T = 24, B = this._small ? 48 : 70;
      const all = points.flatMap((p) => [p.v, p.prev]).filter((v) => v != null);
      if (!all.length) return "";
      // nothing but zeros: the axis still needs a height
      const lo = Math.min(...all), hi = Math.max(...all) || (zero ? 1 : 0);
      const span = Math.max(hi - (zero ? 0 : lo), 1e-6);
      const step = [0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500].find((s) => span / s <= 6) || 1000;
      const min = zero ? 0 : Math.floor(lo / step) * step - step;
      const max = Math.ceil(hi / step) * step + (zero ? 0 : step);
      const Y = (v) => T + (1 - (v - min) / (max - min)) * (Hh - T - B);
      const bw = (W - L - R) / points.length;
      const X = (i) => L + i * bw + bw / 2;
      const dec = step < 1 ? 1 : 0;
      // the unit once, below the axis
      let g = axisUnit ? `<text x="${L - 12}" y="${Hh - B + 30}" class="ax" text-anchor="end">${axisUnit}</text>` : "";
      for (let y = min; y <= max + 1e-9; y += step) g += `<line x1="${L}" x2="${W - R}" y1="${Y(y)}" y2="${Y(y)}" class="gl"/><text x="${L - 12}" y="${Y(y) + 7}" class="ax" text-anchor="end">${this._num(y, dec)}</text>`;
      points.forEach((p, i) => { g += `<text x="${X(i)}" y="${Hh - B + 30}" class="ax" text-anchor="middle">${this._labelFits(i, points.length) ? p.label : ""}</text>`; });
      const line = (key, cls, dot) => {
        let seg = [];
        // to and from estimated months the line is dotted
        let dotted = false;
        const flush = () => { if (seg.length > 1) g += `<polyline class="${cls}${dotted ? " es" : ""}" points="${seg.join(" ")}"/>`; seg = []; };
        points.forEach((p, i) => {
          if (p[key] == null) { flush(); return; }
          const est = key === "v" && !!(p.est || (i && points[i - 1].est));
          if (seg.length && est !== dotted) { const at = seg[seg.length - 1]; flush(); seg = [at]; }
          dotted = est;
          seg.push(`${X(i).toFixed(1)},${Y(p[key]).toFixed(1)}`);
        });
        flush();
        points.forEach((p, i) => {
          if (p[key] == null) return;
          const tip = key === "prev" ? `${this._t("u_prev")} ${p.label}: ${fmt(p.prev)}` : `${p.label}: ${fmt(p.v)}${p.tip || ""}`;
          g += `<circle cx="${X(i).toFixed(1)}" cy="${Y(p[key]).toFixed(1)}" r="${dot}" class="${cls}d${key === "v" && p.est ? " es" : ""}" data-tip="${esc(tip)}"></circle>`;
        });
      };
      line("prev", "pv", 6);
      line("v", "kl", 8);
      return `<svg viewBox="0 0 ${W} ${Hh}" width="${W}" height="${Hh}">${g}</svg>`;
    },

    // boiler insights: one value per month, the current figures as tiles
    _boilerHtml(d) {
      // Twin: pellets and log wood have their own counters
      const part = d.boiler_wood ? (this._boilerPart || (d.boiler ? "pellets" : "wood")) : null;
      const b = part === "wood" ? d.boiler_wood : d.boiler;
      const parts = part ? `<div class="seg">${["pellets", "wood"].map((p) => `<button data-bp="${p}" class="${p === part ? "act" : ""}">${this._t(p === "wood" ? "tw_head" : "u_pellets")}</button>`).join("")}</div>` : "";
      const collecting = `${parts ? `<div class="useh">${parts}</div>` : ""}<div class="stmsg"><b class="sth">${this._t("s_head")}</b><br>${this._t("k_none")}</div>`;
      if (!b || !b.months || !b.months.length) return collecting;
      // stoked by hand it matters what the wood brings, an automatic boiler shall run evenly
      const all = {
        load: ["load", "%", true, 1], burn_days: ["burn_days", "", true, 0], heat: ["heat", "kWh", true, 0], share: ["share", "%", true, 0],
        flue: ["flue", "°C", false, 0], o2: ["o2", "%", false, 1], ignitions: ["ignitions", "", true, 1], electric: ["electric", "kWh", true, 1],
      };
      const metrics = (b.wood ? ["heat", "share", "burn_days", "flue", "o2", "electric"] : ["load", "ignitions", "flue", "o2", "heat", "electric"]).map((k) => all[k]).filter(([k]) => b.months.some((m) => m[k] != null));
      if (!metrics.length) return collecting;
      const cur = metrics.find(([k]) => k === this._boilerMetric) || metrics[0];
      const [key, unit, zero, dec] = cur;
      const seg = metrics.length > 1 ? `<div class="vtabs">${metrics.map(([k]) => `<button data-bm="${k}" class="${k === key ? "act" : ""}">${this._t(`k_${k}`)}</button>`).join("")}</div>` : "";
      const byMonth = Object.fromEntries(b.months.map((m) => [m.month, m]));
      const last = b.months.slice(-12);
      const fmt = (v) => `${this._num(v, dec)}${unit ? ` ${unit}` : ""}`;
      const prevKey = (month) => `${Number(month.slice(0, 4)) - 1}${month.slice(4)}`;
      // sums per month: the first recorded month is rarely complete
      if (["burn_days", "heat", "electric"].includes(key)) delete byMonth[b.months[0].month];
      const points = last.map((m) => ({
        label: this._date(`${m.month}-15`, { month: "short" }),
        v: m[key],
        prev: (byMonth[prevKey(m.month)] || {})[key],
        // flue gas and oxygen are measured, but weighted with the full-load hours
        est: m.estimated && ["load", "burn_days", "flue", "o2"].includes(key) && m[key] != null,
        wood: key === "heat" && b.wood ? m.heat : null,
        tip: `${key === "load" && m.hours != null ? ` · ${this._num(m.hours, 0)} ${this._t("k_fullload_h")}` : ""}`,
      }));
      points.forEach((p) => { if (p.est) p.tip += ` · ${this._t("k_est")}`; });
      const chart = key === "heat"
        ? this._bars(points, fmt, ...this._chartSize(560), (v) => this._num(v, 0), unit)
        : this._lines(points, fmt, ...this._chartSize(560), zero, unit);
      const title = key !== "heat" ? key : part ? `heat_${part}` : b.heat_calculated ? "heat_calc" : "heat";
      const legend = `<div class="stlg"><span><i class="${key === "heat" ? `lb${b.wood ? " wd" : ""}` : "lk"}"></i>${this._t(`kt_${title}`)}</span>${points.some((p) => p.est) ? `<span><i class="le"></i>${this._t("k_est")}</span>` : ""}${points.some((p) => p.prev != null) ? `<span><i class="lp"></i>${this._t("u_prev")}</span>` : ""}</div>`;
      const tile = (h, v, x) => `<div class="stt"><div class="h">${h}</div><div class="v">${v}</div>${x ? `<div class="x">${x}</div>` : ""}</div>`;
      const day = (iso) => this._date(iso, { day: "numeric", month: "long", year: "numeric" });
      const diff = b.flue != null && b.flue_prev != null ? Math.round(b.flue - b.flue_prev) : null;
      const calc = b.heat_calculated ? "≈ " : "";
      const kg = b.saved_kg;
      const tile1 = {
        total: b.fullload_total != null ? tile(this._t("k_total"), `${this._num(b.fullload_total / 24, 0)} ${this._t("k_days")}`, `${this._num(b.fullload_total, 0)} h`) : "",
        load: b.load != null ? tile(this._t("k_load_t"), `${b.load_estimated ? "≈ " : ""}${this._num(b.load, 1)} %`, b.year_hours != null ? `${b.year_estimated ? "≈ " : ""}${this._num(b.year_hours, 0)} ${b.hours_since ? `${this._t("k_fullload_h")} ${this._t("k_since")} ${day(b.hours_since)}` : this._t("k_year_h")}` : this._t("k_30d")) : "",
        flue: b.flue != null ? tile(this._t("k_flue_t"), `${this._num(b.flue, 0)} °C`, diff != null ? this._t("k_vs_prev").replace("{d}", `${diff > 0 ? "+" : ""}${diff}`) : this._t("k_30d")) : "",
        o2: b.o2 != null ? tile(this._t("k_o2_t"), `${this._num(b.o2, 1)} %`, this._t("k_30d")) : "",
        ignitions: b.ignitions != null ? tile(this._t("d_avg"), this._num(b.ignitions, 1), b.per_ignition != null ? `${this._num(b.per_ignition, 1)} ${this._t("k_per_ign")}` : "") : "",
        maint: b.maint_hours != null ? tile(this._t("k_maint"), `${this._num(b.maint_hours, 0)} h`, [b.maint_since ? `${this._t("k_since")} ${day(b.maint_since)}` : this._t("k_fullload_since"), b.maint_used != null ? `${this._num(b.maint_used, 0)} kg` : ""].filter(Boolean).join(" · ")) : "",
        clean: b.clean_hours != null ? tile(this._t("k_clean"), `${this._num(b.clean_hours, 0)} h`, b.clean_since ? `${this._t("k_since")} ${day(b.clean_since)}` : this._t("k_fullload_since")) : "",
        electric: b.electric != null ? tile(this._t("k_el_t"), `${this._num(b.electric, 0)} kWh`, this._t("k_30d")) : "",
        heat: b.year_heat != null ? tile(this._t(part ? `k_heat_${part}_t` : "k_heat_t"), `${calc}${this._num(b.year_heat, 0)} kWh`, b.heat_since ? `${this._t("k_since")} ${day(b.heat_since)}` : this._t("k_heat_y")) : "",
        share: b.year_share != null ? tile(this._t("k_share"), `≈ ${this._num(b.year_share, 0)} %`, kg ? `${this._t("k_saved").replace("{kg}", this._num(Math.round(kg / 10) * 10, 0))}${d.pellet_price ? ` · ${this._money0(kg * d.pellet_price, d.currency)}` : ""}` : "") : "",
        fire: b.heat_per_day != null ? tile(this._t("k_per_day_t"), `${calc}${this._num(b.heat_per_day, 0)} kWh`, this._t(b.heat_since ? "k_burnt_since" : "k_burnt").replace("{n}", b.year_burn_days)) : "",
      };
      // at most eight fit next to the chart
      const tiles = (b.wood ? ["heat", "share", "fire", "flue", "o2", "total", "maint", "clean", "electric"]
        : ["total", "load", "flue", "o2", "ignitions", "maint", "clean", "electric", "heat"]).map((k) => tile1[k]).filter(Boolean).slice(0, 8).join("");
      const help = this._helpBody("boiler", this._t("k_help"));
      return `<div class="stc">${parts || seg ? `<div class="useh">${parts}${seg}</div>` : ""}${chart}${legend}</div><div class="sts"><div class="ctiles">${tiles}</div>${help}</div>`;
    },

    _statsHtml(d) {
      if (!d || !d.points || !d.points.length) return `<div class="stmsg">${this._t("st_none")}</div>`;
      // chart height leaves room for the view buttons
      const lang = this._lang();
      const num = (v, dec) => Number(v).toLocaleString(lang, { minimumFractionDigits: dec, maximumFractionDigits: dec });
      const date = (iso) => new Date(`${iso}T12:00:00`).toLocaleDateString(lang, { day: "numeric", month: "long", year: "numeric" });
      const u = d.unit;
      // chart area in canvas pixels
      const [CW, CH] = this._chartSize(610);
      const L = this._small ? 80 : 90, R = 30, T = 30, B = 80;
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
      const lastDay = new Date(`${last}T12:00:00`);
      const cut = localDay(new Date(lastDay.getFullYear(), lastDay.getMonth(), lastDay.getDate() - 30));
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
        + `<text x="${X(d.balance) + (this._small ? -10 : 10)}" y="${T + 26}" class="bt"${this._small ? ' text-anchor="end"' : ""}>${this._t("st_balance")} ${num(d.balance, 1)} °C</text>`;
      const svg = `<svg data-free viewBox="0 0 ${CW} ${CH}" width="${CW}" height="${CH}">${g}${dots}${line}${bal}
        <text x="${(L + CW - R) / 2}" y="${CH - 14}" class="al" text-anchor="middle">${this._t("st_x")}</text>
        <text x="22" y="${(T + CH - B) / 2}" class="al" text-anchor="middle" transform="rotate(-90 22 ${(T + CH - B) / 2})">${u} ${this._t("st_y")}</text></svg>`;
      const legend = `<div class="stlg"><span><i class="lr"></i>${this._t("st_recent")}</span><span><i class="lo"></i>${this._t("st_older")}</span><span><i class="lc"></i>${this._t("st_curve")}</span><span class="n">${d.days} ${this._t("st_days")}</span></div>`;
      const tile = (h, v, txt) => `<div class="stt"><div class="h">${h}</div><div class="v">${v}</div>${txt ? `<div class="x">${txt}</div>` : ""}</div>`;
      const f = d.forecast;
      const store = f ? `<div class="stt fc"><div class="h">${this._t("st_store")}</div><div class="v">${date(f.date)}</div>${f.early && f.late
        ? `<div class="x">${this._t("st_between")} ${date(f.early)} ${this._t("st_and")} ${date(f.late)}</div>` : ""}${f.only_pellets ? `<div class="x">${this._t("st_only")}: ${date(f.only_pellets)}</div>` : ""}</div>` : "";
      const tw = d.twin;
      // forecast across, the four values in two columns (fits the 860 px canvas)
      return `<div class="stc">${svg}${legend}</div><div class="sts">
        ${store}
        <div class="ctiles">
        ${tile(this._t("st_balance"), `${num(d.balance, 1)} °C`, "")}
        ${tile(this._t("st_slope"), `+${num(d.slope, u === "kg" ? 2 : 1)} ${u}`, this._t("st_slope_txt"))}
        ${tile(this._t("st_base"), `${num(d.base, 1)} ${u}/d`, this._t("st_base_txt"))}
        ${tile(this._t("st_fit"), `${num(d.r2 * 100, 0)} %`, this._t("st_fit_txt"))}
        ${tw ? tile(this._t("tw_head"), `${num(tw.factor, 1)} kg/h`, this._t(`tw_${tw.source}`)) : ""}
        </div>
        ${this._help("sig", `<div class="hgrid"><div class="hfig">${this._sigFigure()}</div><div>${this._t("st_what")}<br><br>${this._t("st_tiles")}${d.estimated ? `<br><br>${this._t("st_estimated")}` : ""}${tw ? `<br><br>${this._t("tw_help")}` : ""}</div></div>`)}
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
