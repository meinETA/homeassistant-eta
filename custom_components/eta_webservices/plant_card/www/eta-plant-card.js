/* ETA Heating – plant overview card (prototype). */
(() => {
  const W = 1600;
  const PHONE_W = 600; // below this screen width: list instead of the drawing
  const TABLET_W = 1024; // tablets held upright, up to this screen width: the list as well
  const H = 860;
  const FLOOR = 610;
  // bump when icon files change, so browsers do not keep stale images
  const ICON_REV = "2026-11-24a";

  // type -> [icon file, icon width on the 1600px canvas, aspect w/h]
  const ICONS = {
    silo: ["Austragungen_Befuellungen/Pelletslager/Pelletslager.webp", 290, 1.4206],
    chip_store: ["Austragungen_Befuellungen/Hack_Austragung/Ruehrwerk.webp", 290, 1],
    boiler: ["Kessel/Pellets/PU_PC_neu.webp", 290, 904 / 924],
    buffer: ["FUBs/PufferFlex/Puffer.webp", 230, 720 / 1040],
    heating_circuit: ["FUBs/Heizkreise/Radiator_ein.webp", 230, 640 / 400],
    fwm: ["FUBs/FWM/FWM.webp", 250, 1080 / 860],
    dhw: ["FUBs/Warmwasser/WW.webp", 200, 720 / 1040],
    external_demand: ["FUBs/Externe_Waermeanforderung/Externe_Waermeanforderung.webp", 220, 1000 / 684],
    solar: ["FUBs/Solar/Solar.webp", 240, 1],
    pool: ["FUBs/Pool/Pool.webp", 260, 988 / 872],
    unknown: ["FUBs/System/System.webp", 170, 1200 / 1000],
    external_heat: ["FUBs/System/System.webp", 170, 1200 / 1000],
  };
  // selectable icons per block type: [label, file, aspect w/h]
  const STORE_CHOICES = [
      ["Pelletslager", "Austragungen_Befuellungen/Pelletslager/Pelletslager.webp", 1557 / 1096],
      // drawn by storeSvg(), the names are kept for icon choices saved earlier
      ["Saugsystem 3-fach", "Austragungen_Befuellungen/Pellets_Umschalteinheit/3fach.webp", 300 / 185],
      ["Saugsystem 4-fach", "Austragungen_Befuellungen/Pellets_Umschalteinheit/4fach.webp", 300 / 185],
      ["Saugsystem 8-fach", "Austragungen_Befuellungen/Pellets_Umschalteinheit/8fach.webp", 300 / 185],
      ["Hackgut Rührwerk", "Austragungen_Befuellungen/Hack_Austragung/Ruehrwerk.webp", 1200 / 1200],
      ["Hackgut Schnecke", "Austragungen_Befuellungen/Hack_Austragung/Schnecke.webp", 300 / 300],
      ["Rührer", "Austragungen_Befuellungen/Ruehrer/Ruehrer.webp", 300 / 300],
      ["Pendelschnecke", "Austragungen_Befuellungen/Pendelschnecke/Grundbild_1er.webp", 300 / 300],
      ["Pendelschnecke 2-fach", "Austragungen_Befuellungen/Pendelschnecke/Grundbild_2er.webp", 300 / 300],
      ["Schubboden", "Austragungen_Befuellungen/Schubboden/Schubboden_1er.webp", 300 / 300],
      ["Schubboden 2-fach", "Austragungen_Befuellungen/Schubboden/Schubboden_2er.webp", 300 / 300],
      ["Schubboden 3-fach", "Austragungen_Befuellungen/Schubboden/Schubboden_3er.webp", 300 / 300],
  ];
  // other heat sources the ETA controls (object 10281 "Brenner") or parts the card does not know
  const HEAT_CHOICES = [
    ["Modul", "FUBs/System/System.webp", 1200 / 1000],
    ["Wärmepumpe", "Kessel/Brenner/Waermepumpe_ein.webp", 540 / 440],
    ["Öl-/Gasbrenner", "Kessel/Brenner/Brenner_ein.webp", 540 / 440],
    ["Biomasse", "Kessel/Brenner/Biomasse_ein.webp", 540 / 440],
  ];
  const ICON_CHOICES = {
    unknown: HEAT_CHOICES,
    external_heat: HEAT_CHOICES,
    silo: STORE_CHOICES,
    chip_store: STORE_CHOICES,
    boiler: [
      ["PU / PC", "Kessel/Pellets/PU_PC_neu.webp", 904 / 924],
      ["PU / PC grau", "Kessel/Pellets/PU_PC_grau.webp", 904 / 924],
      ["PE-K", "Kessel/Pellets/PEK.webp", 840 / 1000],
      ["ePE-K", "Kessel/Pellets/ePEK.webp", 884 / 932],
      ["ePE (gelb)", "Kessel/ePE/ePE_HW.webp", 904 / 924],
      ["ePE (Einblick)", "Kessel/ePE/ePE_einblick.webp", 904 / 924],
      ["ePE BW (weiß)", "Kessel/ePE_BW/ePE_BW.webp", 560 / 880],
      ["SH", "Kessel/SH/SH_neu.webp", 780 / 980],
      ["SH alt", "Kessel/SH/SH.webp", 780 / 980],
      ["SH-TWIN", "Kessel/TWIN/SH_TWIN_neu.webp", 1020 / 920],
      ["SH-TWIN alt", "Kessel/TWIN/SH_TWIN.webp", 1020 / 920],
      ["eSH (P3)", "Kessel/eSH/FUB_eSH_BE-P3.webp", 904 / 900],
      ["eSH (P4)", "Kessel/eSH/FUB_eSH_BE-P4.webp", 1132 / 1124],
      ["eSH-TWIN (P3)", "Kessel/eSH_eTWIN/FUB_eSH-eTWIN_BE-P3.webp", 904 / 900],
      ["eSH-TWIN (P4)", "Kessel/eSH_eTWIN/FUB_eSH-eTWIN_BE-P4.webp", 1132 / 1124],
      ["eTWIN (P3)", "Kessel/eTWIN/FUB_eTWIN_BE-P3.webp", 904 / 900],
      ["eTWIN (P4)", "Kessel/eTWIN/FUB_eTWIN_BE-P4.webp", 1132 / 1124],
      ["eHACK", "Kessel/eHack/eHack.webp", 1000 / 1000],
      ["HACK", "Kessel/Hack/Hack.webp", 1000 / 1000],
      ["HACK VR (gelb)", "Kessel/HackVR/HackVR_gelb.webp", 1180 / 900],
      ["HACK VR (grau)", "Kessel/HackVR/HackVR_grau.webp", 1180 / 900],
    ],
    buffer: [
      ["Puffer", "FUBs/PufferFlex/Puffer.webp", 720 / 1040],
      ["Puffer mit Wendel", "FUBs/PufferFlex/Puffer_Wendel.webp", 720 / 1040],
      ["Kombispeicher", "FUBs/PufferFlex/Kombi.webp", 300 / 300],
    ],
    heating_circuit: [
      ["Heizkörper", "FUBs/Heizkreise/Radiator_ein.webp", 640 / 400],
      ["Fußbodenheizung", "FUBs/Heizkreise/FBH_ein.webp", 640 / 400],
    ],
    fwm: [
      ["Frischwassermodul", "FUBs/FWM/FWM.webp", 1080 / 860],
      ["FWM Brauchwasser", "FUBs/FWM/FWM_Brauchwasser.webp", 1080 / 860],
    ],
  };
  // visible bounds of each icon (fractions of the image), from the PNG alpha
  const BBOX = {
    "Austragungen_Befuellungen/Hack_Austragung/Schnecke.webp": [0.007,0.023,0.980,0.993],
    "Austragungen_Befuellungen/Ruehrer/Ruehrer.webp": [0.000,0.080,1.000,0.910],
    "Austragungen_Befuellungen/Pendelschnecke/Grundbild_1er.webp": [0.150,0.160,0.850,0.847],
    "Austragungen_Befuellungen/Pendelschnecke/Grundbild_2er.webp": [0.150,0.160,0.850,0.847],
    "Austragungen_Befuellungen/Schubboden/Schubboden_1er.webp": [0.000,0.220,1.000,0.843],
    "Austragungen_Befuellungen/Schubboden/Schubboden_2er.webp": [0.000,0.220,1.000,0.843],
    "Austragungen_Befuellungen/Schubboden/Schubboden_3er.webp": [0.000,0.220,1.000,0.843],

    "Austragungen_Befuellungen/Pelletslager/Pelletslager.webp": [0.008,0.011,0.992,0.989],
    "Kessel/Pellets/PU_PC_neu.webp": [0.059,0.057,0.852,0.921],
    "Kessel/Pellets/PU_PC_grau.webp": [0.059,0.057,0.927,0.924],
    "Kessel/Pellets/PEK.webp": [0.068,0.069,0.921,0.91],
    "Kessel/Pellets/ePEK.webp": [0.063,0.06,0.921,0.926],
    "Kessel/ePE/ePE_HW.webp": [0.231,0.079,0.715,0.903],
    "Kessel/ePE/ePE_einblick.webp": [0.231,0.079,0.715,0.903],
    "Kessel/ePE_BW/ePE_BW.webp": [0.095,0.06,0.875,0.925],
    "Kessel/SH/SH_neu.webp": [0.078,0.07,0.736,0.92],
    "Kessel/SH/SH.webp": [0.068,0.07,0.777,0.934],
    "Kessel/TWIN/SH_TWIN_neu.webp": [0.087,0.032,0.876,0.927],
    "Kessel/TWIN/SH_TWIN.webp": [0.087,0.027,0.9,0.952],
    "Kessel/eSH/FUB_eSH_BE-P3.webp": [0.16,0.046,0.772,0.931],
    "Kessel/eSH/FUB_eSH_BE-P4.webp": [0.161,0.045,0.773,0.931],
    "Kessel/eSH_eTWIN/FUB_eSH-eTWIN_BE-P3.webp": [0.024,0.019,0.892,0.958],
    "Kessel/eSH_eTWIN/FUB_eSH-eTWIN_BE-P4.webp": [0.024,0.019,0.892,0.958],
    "Kessel/eTWIN/FUB_eTWIN_BE-P3.webp": [0.019,0.026,0.884,0.964],
    "Kessel/eTWIN/FUB_eTWIN_BE-P4.webp": [0.019,0.025,0.885,0.964],
    "Kessel/eHack/eHack.webp": [0.061,0.092,0.934,0.892],
    "Kessel/Hack/Hack.webp": [0.061,0.069,0.918,0.918],
    "Kessel/HackVR/HackVR_gelb.webp": [0.042,0.046,0.942,0.958],
    "Kessel/HackVR/HackVR_grau.webp": [0.042,0.046,0.941,0.958],
    "FUBs/PufferFlex/Puffer.webp": [0.156,0.071,0.836,0.929],
    "FUBs/PufferFlex/Puffer_Wendel.webp": [0.157,0.073,0.838,0.93],
    "FUBs/PufferFlex/Kombi.webp": [0.103,0.033,0.923,0.933],
    "FUBs/Heizkreise/Radiator_ein.webp": [0.212,0.133,0.967,0.89],
    "FUBs/Heizkreise/Radiator_aus.webp": [0.212,0.133,0.967,0.89],
    "FUBs/Heizkreise/FBH_ein.webp": [0.0,0.18,0.956,0.95],
    "FUBs/Heizkreise/FBH_aus.webp": [0.0,0.18,0.956,0.95],
    "FUBs/FWM/FWM.webp": [0.234,0.131,0.469,0.803],
    "FUBs/FWM/FWM_Brauchwasser.webp": [0.056,0.131,0.913,0.916],
    "FUBs/Warmwasser/WW.webp": [0.139,0.078,0.858,0.906],
    "FUBs/Solar/Solar.webp": [0.09,0.053,0.898,0.894],
    "FUBs/Pool/Pool.webp": [0.035,0.038,0.94,0.937],
    "FUBs/Externe_Waermeanforderung/Externe_Waermeanforderung.webp": [0.013,0.089,0.958,0.909],
    "Austragungen_Befuellungen/Hack_Austragung/Ruehrwerk.webp": [0.045,0.194,0.999,0.867],
    "FUBs/System/System.webp": [0.08,0.068,0.916,0.927],
    "Kessel/Brenner/Waermepumpe_ein.webp": [0.098,0.066,0.902,0.948],
    "Kessel/Brenner/Waermepumpe_aus.webp": [0.098,0.066,0.902,0.948],
    "Kessel/Brenner/Brenner_ein.webp": [0.072,0.066,0.928,0.957],
    "Kessel/Brenner/Brenner_aus.webp": [0.072,0.066,0.928,0.957],
    "Kessel/Brenner/Biomasse_ein.webp": [0.046,0.066,0.946,0.961],
    "Kessel/Brenner/Biomasse_aus.webp": [0.046,0.066,0.946,0.961],
  };
  // pipe connections inside the icon: [x, y, dir] as image fractions; dir "h" leaves sideways,
  // "v" downwards, "u" straight up (behind the image) to the return line
  const ANCHORS = {
    "FUBs/Heizkreise/Radiator_ein.webp": { in: [0.212, 0.239, "h"], out: [0.212, 0.783, "h"] },
    "FUBs/Heizkreise/Radiator_aus.webp": { in: [0.212, 0.239, "h"], out: [0.212, 0.783, "h"] },
    "FUBs/Heizkreise/FBH_ein.webp": { in: [0.0, 0.72, "h"], out: [0.805, 0.44, "u"] },
    "FUBs/Heizkreise/FBH_aus.webp": { in: [0.0, 0.72, "h"], out: [0.805, 0.44, "u"] },
    "FUBs/Externe_Waermeanforderung/Externe_Waermeanforderung.webp": { in: [0.03, 0.184, "h"], out: [0.013, 0.827, "h"] },
    "FUBs/FWM/FWM_Brauchwasser.webp": { in: [0.07, 0.719, "h"], out: [0.056, 0.207, "h"] },
    "FUBs/Pool/Pool.webp": { in: [0.155, 0.44, "h"], out: [0.155, 0.62, "h"] },
  };
  // tank body inside images with parts beside it (x fractions): sensors sit on it, pipes leave it
  const BODY = {
    "FUBs/PufferFlex/Kombi.webp": [0.08, 0.62],
  };
  // pellet hose entry per boiler image (fraction of the image): first solid pixel from the left
  const FEED = {
    "Kessel/Pellets/PU_PC_neu.webp": [0.056, 0.298],
    "Kessel/Pellets/PU_PC_grau.webp": [0.056, 0.299],
    "Kessel/Pellets/PEK.webp": [0.065, 0.303],
    "Kessel/Pellets/ePEK.webp": [0.062, 0.303],
    "Kessel/ePE/ePE_HW.webp": [0.257, 0.308],
    "Kessel/ePE/ePE_einblick.webp": [0.257, 0.308],
    "Kessel/ePE_BW/ePE_BW.webp": [0.136, 0.301],
    "Kessel/SH/SH_neu.webp": [0.077, 0.307],
    "Kessel/SH/SH.webp": [0.086, 0.311],
    "Kessel/TWIN/SH_TWIN_neu.webp": [0.086, 0.282],
    "Kessel/TWIN/SH_TWIN.webp": [0.086, 0.285],
    "Kessel/eSH/FUB_eSH_BE-P3.webp": [0.159, 0.293],
    "Kessel/eSH/FUB_eSH_BE-P4.webp": [0.159, 0.293],
    "Kessel/eSH_eTWIN/FUB_eSH-eTWIN_BE-P3.webp": [0.020, 0.281],
    "Kessel/eSH_eTWIN/FUB_eSH-eTWIN_BE-P4.webp": [0.020, 0.281],
    "Kessel/eTWIN/FUB_eTWIN_BE-P3.webp": [0.018, 0.284],
    "Kessel/eTWIN/FUB_eTWIN_BE-P4.webp": [0.018, 0.284],
    "Kessel/eHack/eHack.webp": [0.427, 0.315],
    "Kessel/Hack/Hack.webp": [0.424, 0.306],
    "Kessel/HackVR/HackVR_gelb.webp": [0.211, 0.300],
    "Kessel/HackVR/HackVR_grau.webp": [0.211, 0.300],
  };
  // hose stubs on the boiler roof (image fractions): [suction x, return-air x, stub top y];
  // the stub nearer to the store takes the suction hose
  const STUBS = {
    "Kessel/Pellets/PU_PC_neu.webp": [0.128, 0.190, 0.069],
    "Kessel/Pellets/PU_PC_grau.webp": [0.128, 0.190, 0.069],
    "Kessel/ePE/ePE_HW.webp": [0.305, 0.367, 0.078],
    "Kessel/ePE/ePE_einblick.webp": [0.305, 0.367, 0.078],
    "Kessel/ePE_BW/ePE_BW.webp": [0.214, 0.313, 0.059],
  };
  // boilers without pellet hoses: log and wood chip boilers (the chip store keeps its auger)
  const NO_HOSE = /^Kessel\/(SH|eSH|Hack|eHack|HackVR)\//;
  // free space between pellet store and boiler for the hoses
  const HOSE_GAP = 64;
  // visible height of the device on the 1600px canvas, per block type
  const TARGET_H = {
    silo: 220, chip_store: 200, boiler: 300, buffer: 330, heating_circuit: 140, fwm: 170,
    dhw: 290, solar: 220, pool: 170, unknown: 150, external_demand: 150, external_heat: 150,
  };
  // default icon per ETA object id where the type alone is ambiguous
  const DEFAULT_BY_OBJECT = {
    "10561": ["Kessel/Hack/Hack.webp", 1],
    "10261": ["Kessel/Pellets/PEK.webp", 840 / 1000],
    // SH-TWIN: log wood boiler (10391) with pellet unit (10401)
    "10391": ["Kessel/SH/SH_neu.webp", 780 / 980],
    "10401": ["Kessel/TWIN/SH_TWIN_neu.webp", 1020 / 920],
    "10921": ["Kessel/eSH/FUB_eSH_BE-P3.webp", 904 / 900],
    // other heat source controlled by the ETA (oil / gas burner, heat pump, ...)
    "10281": ["Kessel/Brenner/Brenner_ein.webp", 540 / 440],
  };
  // tap of the combi tank (x, y fractions of the image): its hot water value stands above
  const TAP = { "FUBs/PufferFlex/Kombi.webp": [0.84, 0.1] };
  // heating circuit pictures with an "off" variant (…_aus.webp)
  const HK_OFF = /^FUBs\/Heizkreise\/(Radiator|FBH)_ein\.webp$/;
  // SH-TWIN: the pellet unit (key) is built onto the wood boiler (value). ETA controls them as two
  // function blocks, but it is one boiler with one water side: the plant view draws one block
  // with the SH-TWIN icon, the control tab keeps both (each has its own on/off).
  const TWIN_PAIRS = { "10401": "10391" };
  const mergeTwins = (list) => {
    const out = [...list];
    out.filter((b) => b.type === "boiler" && TWIN_PAIRS[b.object]).forEach((b) => {
      const partner = out.find((x) => x.type === "boiler" && x.object === TWIN_PAIRS[b.object]);
      if (!partner) return;
      const merged = { ...b, roles: { ...partner.roles, ...b.roles }, entities: [...b.entities, ...partner.entities], partner };
      out.splice(out.indexOf(b), 1, merged);
      out.splice(out.indexOf(partner), 1);
    });
    return out;
  };
  // parts beside the heat flow (particle separator, condensing heat exchanger): control tab only
  const SIDE_ICONS = {
    particle_separator: { off: "Kessel/EP_Abscheider/EP.webp", on: "Kessel/EP_Abscheider/EP_aktiv.webp" },
    condenser: { off: "Kessel/Brennwert_WT/Brennwert_WT.webp", on: "Kessel/Brennwert_WT/Brennwert_WT.webp" },
    switch_valve: { off: "FUBs/Umschaltventil/Umschaltventil.webp", on: "FUBs/Umschaltventil/Umschaltventil.webp" },
    heat_meter: { off: "FUBs/System/Messwert.webp", on: "FUBs/System/Messwert.webp" },
    // electric heating rod in the buffer (e.g. PV surplus), values of any integration
    heating_rod: { off: "FUBs/PVM/pvModul_aus.webp", on: "FUBs/PVM/pvModul_ein.webp" },
  };
  // heat meter tile: [role, label key] per row
  const METER_ROWS = [
    [["power", null], ["today", "lbl_today"], ["yesterday", "lbl_yesterday"], ["energy", null]],
    [["flow", "lbl_flow"], ["return", "lbl_return"], ["spread", "lbl_spread"], ["flow_rate", null]],
  ];
  const LABELS = {
    de: {
      silo: "Silo", chip_store: "Hackgutlager", boiler: "Kessel", buffer: "Puffer", heating_circuit: "Heizkreis",
      fwm: "Frischwasser", dhw: "Warmwasser", solar: "Solar", pool: "Pool", unknown: "Modul", particle_separator: "Partikelabscheider", condenser: "Brennwertwärmetauscher", switch_valve: "Umschaltventil", heat_meter: "Wärmemengenzähler", heating_rod: "Heizstab",
      source_1: "Erzeuger 1", source_2: "Erzeuger 2",
      external_demand: "Ext. Anforderung", external_heat: "Fremdwärme",
      no_blocks: "Keine Anlagenteile erkannt. Wähle die Entitäten von Kessel, Heizkreis usw. im Entitäten-Editor aus (Listen-Schaltfläche im ETA-Seitenleisten-Panel, nur Admins) oder melde deine Anlage: „Anlagendaten hochladen“ am ETA-Gerät drücken und ein GitHub-Issue mit der Instanz-UUID eröffnen.", outside: "Außen", tab_plant: "Anlage", tab_ctl: "Bedienung", tab_ops: "Betrieb", tab_stats: "Auswertung", st_none: "Keine Energiesignatur verfügbar.", st_loading: "Lade Auswertung …", ro_mode: "Nur-Lese-Modus: keine Steuerung verfügbar.",
      heat: "Heizen", lower: "Absenken", auto: "Zeitautomatik", ask_off: "wirklich ausschalten?",
      load: "Sofort laden", load_dhw: "WW laden", ask_load: "jetzt laden? Dafür kann der Kessel starten.",
      no_ctl: "Keine Schalter gefunden. Die Schalter (z. B. Ein/Aus Taste) im Entitäten-Editor auswählen: die Listen-Schaltfläche im ETA-Seitenleisten-Panel (nur Admins).",
      times: "Heizzeiten", times_dhw: "Ladezeiten", times_fwm: "Bereitschaftszeiten", setback_t: "Absenktemperatur", days: ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"], from: "von", to: "bis",
      apply: "Übernehmen für", only_day: "nur diesen Tag", workdays: "Mo–Fr", weekend: "Sa–So", all_days: "alle Tage",
      save: "Speichern", cancel: "Abbrechen", saving: "Wird geschrieben …", ro: "Nur lesbar. Zum Bearbeiten im Entitäten-Editor (Listen-Schaltfläche im ETA-Seitenleisten-Panel, nur Admins) bei den Zeitfenstern „Schreibbar“ auswählen.",
      bad_slot: "Ungültiges Zeitfenster: Beginn muss vor dem Ende liegen.",
      ash: "Aschebox", hopper: "Tagesbehälter", pellets: "Pellets", wood: "Holz", empty_now: "jetzt leeren", d_unit: "Tage",
      fc_seasonal: "Prognose aus Vorjahr", fc_average: "Prognose aus Ø 14 Tagen",
      in_days: (n) => `leeren in ca. ${n} ${n === 1 ? "Tag" : "Tagen"}`,
      in_weeks: (n) => `leeren in ca. ${n} Wochen`, in_months: (n) => `leeren in ca. ${n} Monaten`,
      not_selected: "nicht ausgewählt",
      setup: "Anlage wird gescannt und eingerichtet",
      lbl_flue_gas: "Abgas", lbl_return: "RL", lbl_room: "Raum", lbl_spread: "Δ",
      lbl_today: "heute", lbl_yesterday: "gestern", lbl_flow: "VL",
      lbl_primary_flow: "VL", lbl_primary_return: "RL", lbl_pump: "Pumpe", lbl_mix_pump: "Beimischpumpe",
      lbl_top: "oben", lbl_middle: "Mitte", lbl_bottom: "unten", lbl_target: "Soll", lbl_storage: "Speicher", on: "Ein", off: "Aus",
      shift: "Temperaturschieber", warmer: "wärmer", colder: "kälter",
      hint_selected: "Dieser Wert ist am Terminal vorhanden, aber in der Integration nicht ausgewählt. Im Entitäten-Editor auswählen: die Listen-Schaltfläche im ETA-Seitenleisten-Panel (nur Admins). Soll er nicht angezeigt werden: Zahnrad → Werte manuell zuordnen → „nicht anzeigen“.",
    },
    en: {
      silo: "Storage", chip_store: "Chip store", boiler: "Boiler", buffer: "Buffer", heating_circuit: "Heating circuit",
      fwm: "Fresh water", dhw: "Hot water", solar: "Solar", pool: "Pool", unknown: "Module", particle_separator: "Particle separator", condenser: "Condensing heat exchanger", switch_valve: "Switch valve", heat_meter: "Heat meter", heating_rod: "Heating rod",
      source_1: "Source 1", source_2: "Source 2",
      external_demand: "Ext. demand", external_heat: "External heat",
      no_blocks: "No plant parts detected. Select the boiler, heating circuit, ... entities in the entity editor (list button in the ETA sidebar panel, admins only) or report your plant: press \u201cUpload Plant Data\u201d on the ETA device and open a GitHub issue with the instance UUID.", outside: "Outside", tab_plant: "Plant", tab_ctl: "Control", tab_ops: "Operation", tab_stats: "Analytics", st_none: "No energy signature available.", st_loading: "Loading analytics …", ro_mode: "Read-only mode: no controls available.",
      heat: "Heat", lower: "Setback", auto: "Time program", ask_off: "really switch off?",
      load: "Charge now", load_dhw: "Charge DHW", ask_load: "charge now? The boiler may start for this.",
      no_ctl: "No switches found. Select the switches (e.g. On/Off button) in the entity editor: the list button in the ETA sidebar panel (admins only).",
      times: "Heating times", times_dhw: "Charging times", times_fwm: "Availability times", setback_t: "Setback temperature", days: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], from: "from", to: "to",
      apply: "Apply to", only_day: "this day only", workdays: "Mon–Fri", weekend: "Sat–Sun", all_days: "all days",
      save: "Save", cancel: "Cancel", saving: "Writing …", ro: "Read only. To edit them, select \u201cWritable\u201d for the time slots in the entity editor (list button in the ETA sidebar panel, admins only).",
      bad_slot: "Invalid time slot: start must be before end.",
      ash: "Ash box", hopper: "Hopper", pellets: "Pellets", wood: "Wood", empty_now: "empty now", d_unit: "days",
      fc_seasonal: "forecast from last year", fc_average: "forecast from 14-day average",
      in_days: (n) => `empty in approx. ${n} ${n === 1 ? "day" : "days"}`,
      in_weeks: (n) => `empty in approx. ${n} weeks`, in_months: (n) => `empty in approx. ${n} months`,
      not_selected: "not selected",
      setup: "Scanning and setting up the plant",
      lbl_flue_gas: "Flue", lbl_return: "Ret", lbl_room: "Room", lbl_spread: "Δ",
      lbl_today: "today", lbl_yesterday: "yesterday", lbl_flow: "Flow",
      lbl_primary_flow: "Flow", lbl_primary_return: "Ret", lbl_pump: "Pump", lbl_mix_pump: "Mixing pump",
      lbl_top: "top", lbl_middle: "middle", lbl_bottom: "bottom", lbl_target: "Target", lbl_storage: "Storage", on: "On", off: "Off",
      shift: "Temperature slider", warmer: "warmer", colder: "colder",
      hint_selected: "This value exists on the terminal but is not selected in the integration. Select it in the entity editor: the list button in the ETA sidebar panel (admins only). To hide it: gear → Assign values manually → \u201cdo not show\u201d.",
    },
    it: {
      silo: "Deposito", chip_store: "Deposito cippato", boiler: "Caldaia", buffer: "Puffer", heating_circuit: "Circuito riscaldamento",
      fwm: "Acqua fresca", dhw: "Acqua calda", solar: "Solare", pool: "Piscina", unknown: "Modulo", particle_separator: "Separatore particelle", condenser: "Scambiatore a condensazione", switch_valve: "Valvola deviatrice", heat_meter: "Contatore di calore", heating_rod: "Resistenza elettrica",
      source_1: "Generatore 1", source_2: "Generatore 2",
      external_demand: "Richiesta est.", external_heat: "Calore esterno",
      no_blocks: "Nessun componente rilevato. Seleziona le entità di caldaia, circuito ecc. nell'editor delle entità (pulsante elenco nel pannello ETA della barra laterale, solo amministratori) oppure segnala il tuo impianto: premi «Carica dati impianto» sul dispositivo ETA e apri una segnalazione su GitHub con l'UUID istanza.", outside: "Esterno", tab_plant: "Impianto", tab_ctl: "Controllo", tab_ops: "Funzionamento", tab_stats: "Analisi", st_none: "Nessuna firma energetica disponibile.", st_loading: "Caricamento analisi …", ro_mode: "Modalità sola lettura: nessun comando disponibile.",
      heat: "Riscalda", lower: "Ridotto", auto: "Automatico", ask_off: "spegnere davvero?",
      load: "Carica subito", load_dhw: "Carica ACS", ask_load: "caricare subito? La caldaia potrebbe avviarsi.",
      no_ctl: "Nessun interruttore trovato. Seleziona gli interruttori (ad es. pulsante On/Off) nell'editor delle entità: il pulsante elenco nel pannello ETA della barra laterale (solo amministratori).",
      times: "Fasce orarie", times_dhw: "Fasce di carica", times_fwm: "Periodi di disponibilità", setback_t: "Temperatura ridotta", days: ["Lun", "Mar", "Mer", "Gio", "Ven", "Sab", "Dom"], from: "dalle", to: "alle",
      apply: "Applica a", only_day: "solo questo giorno", workdays: "Lun–Ven", weekend: "Sab–Dom", all_days: "tutti i giorni",
      save: "Salva", cancel: "Annulla", saving: "Salvataggio …", ro: "Sola lettura. Per modificarle, seleziona «Scrivibile» per le fasce orarie nell'editor delle entità (pulsante elenco nel pannello ETA della barra laterale, solo amministratori).",
      bad_slot: "Fascia oraria non valida: l'inizio deve precedere la fine.",
      ash: "Cassetto cenere", hopper: "Serbatoio giornaliero", pellets: "Pellet", wood: "Legna", empty_now: "svuotare ora", d_unit: "giorni",
      fc_seasonal: "previsione dall'anno scorso", fc_average: "previsione media 14 giorni",
      in_days: (n) => `svuotare tra circa ${n} ${n === 1 ? "giorno" : "giorni"}`,
      in_weeks: (n) => `svuotare tra circa ${n} settimane`, in_months: (n) => `svuotare tra circa ${n} mesi`,
      not_selected: "non selezionato",
      setup: "Scansione e configurazione dell'impianto",
      lbl_flue_gas: "Fumi", lbl_return: "Rit", lbl_room: "Amb", lbl_spread: "Δ",
      lbl_today: "oggi", lbl_yesterday: "ieri", lbl_flow: "Mand",
      lbl_primary_flow: "Mand", lbl_primary_return: "Rit", lbl_pump: "Pompa", lbl_mix_pump: "Pompa di miscelazione",
      lbl_top: "alto", lbl_middle: "centro", lbl_bottom: "basso", lbl_target: "Nominale", lbl_storage: "Accumulo", on: "On", off: "Off",
      shift: "Cursore temperatura", warmer: "più caldo", colder: "più freddo",
      hint_selected: "Questo valore è presente sul terminale ma non è selezionato nell'integrazione. Selezionalo nell'editor delle entità: il pulsante elenco nel pannello ETA della barra laterale (solo amministratori). Per nasconderlo: ingranaggio → Assegna valori manualmente → «non mostrare».",
    },
  };
  // value roles shown above the icon
  const TOP_VALUES = {
    silo: ["stock"],
    chip_store: ["discharge"],
    boiler: ["temperature", "hopper", "pressure", "oxygen", "flue_gas", "return"],
    buffer: ["hot_water", "charge"],
    heating_circuit: ["flow", "room", "return"],
    fwm: ["hot_water", "flow", "primary_flow"],
    dhw: ["temperature"],
    solar: ["collector"],
    pool: ["temperature", "flow"],
    external_heat: ["temperature", "return", "spread", "power", "energy"],
  };
  // temperature slider (ETA "Schieber Position"): -100 ... +100 % = -5 ... +5 °C wanted room
  // temperature (ETA manual), 10 % per click like on the terminal; like on the terminal only
  // shown for heating circuits without a room sensor
  const SHIFT_STEP = 10;
  const SHIFT_K_PER_PCT = 0.05;
  // value roles shown with a short label (same unit as the main value)
  const LABELLED = ["flue_gas", "return", "room", "spread"];
  // control tab: every value of the part, so more of them need a label
  const CTL_LABELLED = [...LABELLED, "primary_flow", "primary_return", "top", "middle", "bottom", "target", "storage", "pump", "mix_pump"];
  const IDLE = ["bereit", "aus", "ready", "off", "standby", "abgeschaltet", "ausgeschaltet", "pronto", "spento", "unavailable", "unknown"];
  const ON = ["ein", "an", "on", "true", "läuft", "running"];
  const COLLECTOR_COLD = /^(kollektor|collector|collettore)\S* .*(zu niedrig|too low|troppo bass)/;
  const CONSUMERS = ["heating_circuit", "external_demand", "fwm", "dhw", "pool", "unknown"];
  // picture of an other heat source by the name given on the terminal (German, English and Italian)
  const HEAT_BY_NAME = [
    [/holz|ofen|kamin|kachel|biomass|wood|stove|fireplace|legna|stufa|camino/i, "Kessel/Brenner/Biomasse_ein.webp"],
    [/w(ä|ae)rmepumpe|\bwp\b|heat ?pump|pompa di calore/i, "Kessel/Brenner/Waermepumpe_ein.webp"],
    [/(ö|oe)l|gas|brenner|therme|burner|bruciatore/i, "Kessel/Brenner/Brenner_ein.webp"],
  ];
  // other heat sources (heat pump, oil / gas burner, ...) feed the buffer like a boiler:
  // parts of type "Fremdwärme", the ETA burner object 10281 and parts shown with such an image
  const HEAT_IMG = /^Kessel\/Brenner\//;
  // height of the lines at a heat source (image fraction): the heat pump's outdoor unit sits low
  const HEAT_PIPE_Y = { "Kessel/Brenner/Waermepumpe_ein.webp": 0.56, "Kessel/Brenner/Waermepumpe_aus.webp": 0.56 };
  const isHeat = (b, icons) => {
    const pick = (icons || {})[b.id];
    if (pick) return HEAT_IMG.test(pick);
    return b.type === "external_heat" || b.object === "10281";
  };
  // heat sources not placed by hand sit right before the buffer (without buffer: right after
  // the last boiler), so they connect like a boiler and not across the consumers
  const placeHeat = (list, order, icons) => {
    const free = list.filter((b) => !order.includes(b.id) && isHeat(b, icons));
    free.forEach((b) => {
      list.splice(list.indexOf(b), 1);
      const buf = list.findIndex((x) => x.type === "buffer");
      const boil = list.map((x) => x.type).lastIndexOf("boiler");
      const at = buf >= 0 ? buf : boil >= 0 ? boil + 1 : list.length;
      list.splice(Math.min(at, list.length), 0, b);
    });
    return list;
  };

  // roles a user can assign by hand in the editor, per block type: [role, German label, English label, kind]
  const EDIT_ROLES = {
    plant: [["outside", "Außentemperatur", "Outside temperature", "temp"]],
    boiler: [["temperature", "Kesseltemperatur", "Boiler temperature", "temp"], ["pressure", "Druck", "Pressure", "bar"],
      ["hopper", "Vorratsbehälter", "Hopper", "level"], ["oxygen", "Restsauerstoff", "Residual oxygen", "level"],
      ["flue_gas", "Abgas", "Flue gas", "temp"], ["return", "Rücklauf", "Return", "temp"],
      ["status", "Status", "Status", "text"],
      ["pump", "Pumpe", "Pump", "onoff"], ["switch", "Ein/Aus-Taste", "On/off button", "switch"],
      ["power", "Leistung", "Power", "power"]],
    silo: [["stock", "Vorrat", "Stock", "level"], ["status", "Status", "Status", "text"], ["auger", "Förderung", "Conveyor", "onoff"]],
    chip_store: [["auger", "Förderung", "Conveyor", "onoff"], ["discharge", "Austragung", "Discharge", "onoff"]],
    buffer: [["top", "Oben", "Top", "temp"], ["middle", "Mitte", "Middle", "temp"], ["bottom", "Unten", "Bottom", "temp"],
      ["hot_water", "Warmwasser", "Hot water", "temp"], ["charge", "Ladezustand", "Charge", "level"],
      ["status", "Status", "Status", "text"], ["load", "Taste Sofort laden", "Charge now button", "switch"],
      ["load_status", "Grund der Ladung", "Reason for charging", "text"],
      ["load_dhw", "Taste Warmwasser laden", "Charge hot water button", "switch"]],
    heating_circuit: [["flow", "Vorlauftemperatur", "Flow temperature", "temp"], ["room", "Raumtemperatur", "Room temperature", "temp"],
      ["return", "Rücklauf", "Return", "temp"], ["status", "Status", "Status", "text"],
      ["pump", "Pumpe", "Pump", "onoff"], ["switch", "Ein/Aus-Taste", "On/off button", "switch"],
      ["heat", "Taste Heizen", "Heat button", "switch"], ["lower", "Taste Absenken", "Setback button", "switch"],
      ["auto", "Taste Zeitautomatik", "Time program button", "switch"],
      ["shift", "Temperaturschieber", "Temperature slider", "level"]],
    dhw: [["temperature", "Warmwassertemperatur", "Hot water temperature", "temp"], ["status", "Status", "Status", "text"],
      ["pump", "Pumpe", "Pump", "onoff"], ["load", "Taste Sofort laden", "Charge now button", "switch"]],
    solar: [["collector", "Kollektor", "Collector", "temp"], ["storage_top", "Speicher oben", "Storage top", "temp"],
      ["status", "Status", "Status", "text"], ["pump", "Pumpe", "Pump", "onoff"]],
    external_heat: [["temperature", "Temperatur", "Temperature", "temp"], ["return", "Rücklauf", "Return", "temp"],
      ["spread", "Spreizung", "Spread", "temp"], ["power", "Leistung", "Power", "power"], ["energy", "Energie", "Energy", "energy"],
      ["storage", "Speicher", "Storage", "temp"],
      ["pump", "Pumpe", "Pump", "onoff"], ["status", "Status", "Status", "text"]],
    fwm: [["hot_water", "Warmwasser", "Hot water", "temp"], ["flow", "Durchfluss", "Flow rate", "flow"],
      ["primary_flow", "Vorlauf primär", "Primary flow", "temp"],
      ["primary_return", "Rücklauf primär", "Primary return", "temp"], ["status", "Status", "Status", "text"],
      ["pump", "Pufferpumpe", "Buffer pump", "onoff"], ["mix_pump", "Beimischpumpe", "Mixing pump", "onoff"], ["switch", "Ein/Aus-Taste", "On/off button", "switch"]],
    pool: [["temperature", "Pooltemperatur", "Pool temperature", "temp"], ["target", "Pool-Solltemperatur", "Pool target temperature", "temp"],
      ["flow", "Vorlauf", "Flow", "temp"], ["status", "Status", "Status", "text"],
      ["pump", "Primärpumpe", "Primary pump", "onoff"], ["switch", "Ein/Aus-Taste", "On/off button", "switch"]],
    external_demand: [["status", "Status", "Status", "text"]],
    particle_separator: [["status", "Status", "Status", "text"]],
    condenser: [["status", "Status", "Status", "text"], ["return", "Rücklauf", "Return", "temp"]],
    heat_meter: [["power", "Leistung", "Power", "power"], ["today", "Ertrag heute", "Yield today", "energy"],
      ["yesterday", "Ertrag gestern", "Yield yesterday", "energy"], ["energy", "Energie", "Energy", "energy"],
      ["flow", "Vorlauf", "Flow", "temp"], ["return", "Rücklauf", "Return", "temp"], ["spread", "Spreizung", "Spread", "temp"],
      ["flow_rate", "Durchfluss", "Flow rate", "flow"]],
    heating_rod: [["power", "Leistung", "Power", "power"], ["today", "Energie heute", "Energy today", "energy"],
      ["energy", "Energie gesamt", "Energy total", "energy"], ["status", "Status", "Status", "text"],
      ["switch", "Ein/Aus", "On/off", "onoff"]],
    switch_valve: [["status", "Status", "Status", "text"], ["source_1", "Erzeuger 1", "Source 1", "temp"],
      ["source_2", "Erzeuger 2", "Source 2", "temp"]],
    unknown: [["temperature", "Temperatur", "Temperature", "temp"], ["status", "Status", "Status", "text"]],
  };
  // Italian names of the roles in EDIT_ROLES ("type.role" before "role")
  const EDIT_ROLES_IT = {
    outside: "Temperatura esterna", temperature: "Temperatura", "boiler.temperature": "Temperatura caldaia",
    "dhw.temperature": "Temperatura acqua calda", "pool.temperature": "Temperatura piscina",
    "pool.target": "Temperatura nominale piscina", "pool.flow": "Mandata", "pool.pump": "Pompa primario", "fwm.pump": "Pompa accumulo", mix_pump: "Pompa di miscelazione", pressure: "Pressione",
    hopper: "Serbatoio giornaliero", oxygen: "Ossigeno residuo", flue_gas: "Fumi", return: "Ritorno",
    status: "Stato", pump: "Pompa", switch: "Pulsante On/Off", stock: "Scorta", auger: "Coclea / Trasporto",
    discharge: "Estrazione", top: "Alto", middle: "Centro", bottom: "Basso", hot_water: "Acqua calda",
    charge: "Stato di carica", flow: "Temperatura mandata", "fwm.flow": "Portata", "heat_meter.flow": "Mandata",
    room: "Temperatura ambiente", heat: "Pulsante Riscalda", lower: "Pulsante Ridotto", auto: "Pulsante Automatico",
    load: "Pulsante Carica subito", load_status: "Motivo della carica", load_dhw: "Pulsante Carica acqua calda",
    collector: "Collettore", storage_top: "Accumulo alto", storage: "Accumulo",
    primary_flow: "Mandata primario", primary_return: "Ritorno primario",
    spread: "Salto termico", power: "Potenza", energy: "Energia", today: "Energia oggi", yesterday: "Energia ieri",
    flow_rate: "Portata", shift: "Cursore temperatura", source_1: "Generatore 1", source_2: "Generatore 2",
  };
  const roleText = (lang, type, [role, de, en]) => tx(lang, de, en, EDIT_ROLES_IT[`${type}.${role}`] || EDIT_ROLES_IT[role]);
  // numbered buffer sensors top to bottom; by default at most 4, spread from the top to the bottom one,
  // the others can be switched on in the editor ("+" shows, "-" hides a sensor)
  const MAX_SENSORS = 4;
  const bufferSensors = (roles) => Object.keys(roles).filter((r) => /^sensor_\d+$/.test(r)).sort((x, y) => +x.slice(7) - +y.slice(7));
  const defaultSensors = (keys) => {
    if (keys.length <= MAX_SENSORS) return new Set(keys);
    return new Set(Array.from({ length: MAX_SENSORS }, (_, i) => keys[Math.round(i * (keys.length - 1) / (MAX_SENSORS - 1))]));
  };
  // values a part can show on the plant page, in this order: the default ones first (TOP_VALUES),
  // then every other measurement of the part; the editor picks which of them stand there
  const VALUE_KINDS = ["temp", "bar", "level", "flow", "power", "energy"];
  const topChoices = (type) => {
    const more = (EDIT_ROLES[type] || []).filter((r) => VALUE_KINDS.includes(r[3])).map((r) => r[0]);
    return [...new Set([...(TOP_VALUES[type] || []), ...more])];
  };
  // block types a user can add by hand
  const ADD_TYPES = ["boiler", "silo", "buffer", "heating_circuit", "dhw", "solar", "fwm", "pool", "external_heat", "heating_rod"];

  // manual settings of the editor on top of the detected topology:
  // roles {block: {role: entity | "-" (none)}}, names {block: text}, hidden [block], extra [{id, type}]
  const applyConfig = (topo, cfg) => {
    if (!topo) return topo;
    const ov = cfg.roles || {};
    const names = cfg.names || {};
    const hidden = new Set(cfg.hidden || []);
    const blocks = topo.blocks.map((b) => ({ ...b, roles: { ...b.roles }, entities: [...b.entities], unselected: { ...(b.unselected || {}) } }));
    (cfg.extra || []).forEach((x) => blocks.push({ id: x.id, type: x.type, object: "", name: null, roles: {}, entities: [], manual: true }));
    blocks.forEach((b) => {
      const o = ov[b.id] || {};
      if (b.type === "buffer") {
        const keys = bufferSensors(b.roles);
        const def = defaultSensors(keys);
        keys.filter((r) => !(o[r] === "+" || (def.has(r) && o[r] !== "-"))).forEach((r) => delete b.roles[r]);
      }
      Object.entries(o).forEach(([role, e]) => {
        if (/^sensor_\d+$/.test(role)) return;
        if (b.unselected && e) delete b.unselected[role]; // picked or hidden by hand: no hint
        if (e === "-") delete b.roles[role];
        else if (e) {
          b.roles[role] = e;
          if (!b.entities.includes(e)) b.entities.push(e);
          (b.picked = b.picked || []).push(role);
        }
      });
      // a hand-picked top / middle / bottom sensor replaces the numbered buffer sensors
      if (b.type === "buffer" && ["top", "middle", "bottom"].some((r) => r in o)) {
        Object.keys(b.roles).filter((r) => /^sensor_\d+$/.test(r)).forEach((r) => delete b.roles[r]);
      }
      if (names[b.id]) b.label = names[b.id];
    });
    const plant = { ...(topo.plant || {}) };
    Object.entries(ov.plant || {}).forEach(([role, e]) => { if (e === "-") delete plant[role]; else if (e) plant[role] = e; });
    // a part added by hand whose values all belong to a detected part of the same type is a
    // duplicate (the detection learned it later, e.g. after an update): leave it out
    const dup = (b) => {
      if (!b.manual) return false;
      const mine = Object.values(b.roles).filter((e) => e && e !== "-");
      return mine.length > 0 && blocks.some((x) => {
        const found = !x.manual && x.type === b.type && topo.blocks.find((t) => t.id === x.id);
        if (!found || !mine.every((e) => found.entities.includes(e))) return false;
        // a buffer with only some of the sensors is a tank of its own (several tanks on one ETA buffer)
        return b.type !== "buffer" || bufferSensors(found.roles).every((r) => mine.includes(found.roles[r]));
      });
    };
    const dups = new Set(blocks.filter(dup).map((b) => b.id));
    // order picked by hand (like on the ETA terminal); parts not in the list keep their place at the end
    const order = cfg.order || [];
    const pos = (b, i) => { const k = order.indexOf(b.id); return k < 0 ? order.length + i : k; };
    const sorted = blocks.map((b, i) => [pos(b, i), b]).sort((x, y) => x[0] - y[0]).map(([, b]) => b);
    placeHeat(sorted, order, cfg.icons);
    return { ...topo, plant, blocks: sorted.filter((b) => !hidden.has(b.id) && !dups.has(b.id)) };
  };

  // pellet hopper at the boiler: ETA reports its content in kg but no capacity. The boiler
  // fills it up at least once a day, so the highest value of the last 48 h counts as 100 %;
  // HOPPER_KG only until history exists.
  const HOPPER_KG = 30;
  const HOPPER_HOURS = 48;
  const hopSvg = (size) => `<svg viewBox="0 0 40 40" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M8 7h24v13l-7 9v5H15v-5l-7-9z"/><circle cx="15" cy="16" r="2.2" fill="currentColor" stroke="none"/><circle cx="21" cy="14" r="2.2" fill="currentColor" stroke="none"/><circle cx="26" cy="17" r="2.2" fill="currentColor" stroke="none"/><circle cx="19" cy="20" r="2.2" fill="currentColor" stroke="none"/></svg>`;

  // ash box symbol (plant view and control tab)
  const ashSvg = (size) => `<svg viewBox="0 0 40 40" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round"><path d="M9 13h22l-2 21H11z"/><path d="M6 13h28M16 9h8"/><path d="M12 25h16" stroke-width="5" opacity=".55"/></svg>`;

  const css = `
  :host{display:block}
  ha-card{display:block;overflow:hidden;background:#111;border:2px solid #f5b800;border-radius:14px}
  .box{position:relative;width:100%}
  .cv{position:absolute;left:0;top:0;width:${W}px;height:${H}px;transform-origin:0 0;
      font-family:"Helvetica Neue",Arial,sans-serif;color:#f2f2f2;
      background:repeating-linear-gradient(90deg,rgba(255,255,255,.012) 0 2px,rgba(0,0,0,.02) 2px 4px),
        linear-gradient(180deg,#262626,#181818 40%,#121212)}
  .hdr{position:absolute;left:0;right:0;top:0;height:64px;display:flex;align-items:center;gap:24px;padding:0 28px;
       background:linear-gradient(#2c2c2c,#1a1a1a);border-bottom:3px solid #f5b800}
  .hdr h1{font-size:28px;font-weight:600;margin:0;flex:1;display:flex;align-items:center;gap:14px}
  .beta{font-size:15px;font-weight:700;letter-spacing:1px;color:#1a1a1a;background:#ffc400;border-radius:6px;padding:3px 8px}
  .hdr .m{font-size:22px;color:#ddd}.hdr .m b{color:#ffc400;font-weight:500}
  .floor{position:absolute;left:0;right:0;top:${FLOOR - 20}px;bottom:0;
    background:linear-gradient(180deg,rgba(255,255,255,.035),rgba(0,0,0,0) 30%);border-top:1px solid rgba(255,255,255,.06)}
  .g{position:absolute;left:0;top:0}
  .p{position:absolute;border-radius:5px;overflow:hidden}
  .p.vl{background:#9c1f17;z-index:3}.p.rl{background:#1d4f9e;z-index:1}
  .gap{position:absolute;z-index:2;background:#141414;pointer-events:none}
  .ashrow{display:flex;align-items:center;gap:8px;margin:0 auto 18px;cursor:pointer;color:#ffc400;font-size:16px}
  .ashrow.warn{color:#ff8c00}.ashrow.full{color:#e53935}.ashrow .pc{color:#aaa;min-width:40px}
  .ashrow.warn .pc,.ashrow.full .pc{color:inherit}
  .rows{display:flex;flex-direction:column;align-items:flex-start;gap:8px;margin:0 auto 18px}
  .rows .ashrow{margin:0}
  .ashbar{width:120px;height:8px;border-radius:4px;background:#3a3a3a;overflow:hidden}
  .ashbar i,.ash .bar i{display:block;height:100%;width:0;background:#ffc400;transition:width .4s}
  .ashrow.warn i,.ash.warn .bar i{background:#ff8c00}.ashrow.full i,.ash.full .bar i{background:#e53935}
  .ash{display:flex;align-items:center;gap:12px;margin-top:16px;cursor:pointer;font-size:18px;color:#ddd}
  .ash svg{flex:none;color:#ffc400}.ash.warn svg{color:#ff8c00}.ash.full svg{color:#e53935}
  .ash .col{flex:1;min-width:0}.ash .fc{margin-top:6px;font-size:14px;color:#888}
  .ash .bar{height:12px;margin-top:8px;border-radius:6px;background:#3a3a3a;overflow:hidden}
  .ash .tx{min-width:0;white-space:nowrap}.ash .tx b{font-weight:600;color:#fff}.ash .tx span{color:#aaa;margin-left:8px}
  .p.pe{background:#4a4a4a;box-shadow:inset 0 0 0 1px rgba(255,255,255,.12)}
  .p.air{background:#3f4850;box-shadow:inset 0 0 0 1px rgba(255,255,255,.12)}
  .off .p{opacity:.65}
  /* moving dashes: one path per pipe run, so they follow the bends */
  .fl{position:absolute;left:0;top:0;width:1px;height:1px;overflow:visible;pointer-events:none}
  .fl.vl{z-index:3}.fl.rl{z-index:1}
  .fl path{fill:none;stroke-width:4;stroke-dasharray:7 17;stroke-linejoin:round}
  .fl.vl path{stroke:#ff8a7a}.fl.rl path{stroke:#7fb2ff}
  .fl.pe path,.fl.air path{stroke-linecap:round;stroke-dasharray:0 8}
  .fl.pe path{stroke:#ffc400;stroke-width:4.4}.fl.air path{stroke:#9fd8ff;stroke-width:3.6}
  .on .fl path{animation:fd .9s linear infinite}.on .fl.pe path,.on .fl.air path{animation-duration:.6s}
  .off .fl{display:none}
  .band{position:absolute;height:16px;border-radius:4px;overflow:hidden;background:#3a3a3a;box-shadow:inset 0 0 0 1px rgba(255,255,255,.12)}
  .band i{position:absolute;left:-20px;right:-20px;top:0;bottom:0;will-change:transform;
    background:repeating-linear-gradient(45deg,#ffc400 0 9px,#2a2400 9px 14px)}
  .on .band i{animation:mb 1.2s linear infinite}.off .band i{display:none}
  @keyframes fd{from{stroke-dashoffset:var(--o,0px)}to{stroke-dashoffset:calc(var(--o,0px) - 24px)}}
  @keyframes mb{to{transform:translateX(19.8px)}}
  .blk{position:absolute;z-index:4;top:64px;display:flex;flex-direction:column;align-items:center;cursor:pointer}
  .vals{display:flex;align-items:flex-end;gap:8px;padding-bottom:14px}
  .pill.na{display:none}
  .pill[data-lbl]::before{content:attr(data-lbl);font-size:.6em;color:#aaa;margin-right:5px;vertical-align:middle}
  .pill.ghost{border:1px dashed #888;background:transparent;box-shadow:none;color:#aaa}
  .t-silo .vals,.t-chip_store .vals{padding-bottom:34px}
  .t-silo .vals{flex-direction:column;align-items:center;gap:6px}
  .t-boiler .vals,.t-fwm .vals,.t-heating_circuit .vals,.t-external_heat .vals{flex-wrap:wrap;justify-content:center;row-gap:8px;width:100%}
  /* fresh water module: from the third value on a second row, the first row would reach into the pipes */
  .vals .br{flex-basis:100%;height:0}
  .t-boiler .stack,.t-fwm .stack{max-width:100%}
  .stack{height:${FLOOR - 64}px;display:flex;flex-direction:column;justify-content:flex-end;align-items:center}
  .icon{display:flex;align-items:flex-end;position:relative}
  .icon img{display:block;position:relative}
  .tapv{position:absolute;transform:translateX(-50%);margin-bottom:26px;z-index:4}
  .shadow{position:absolute;left:8%;right:8%;bottom:-12px;height:26px;border-radius:50%;background:radial-gradient(ellipse at center,rgba(0,0,0,.7),transparent 70%)}
  .cv{contain:layout paint}
  .name{font-size:22px;font-weight:600;margin-top:40px;text-align:center;max-width:300px}
  .chip{margin-top:8px;padding:6px 16px;border-radius:9px;font-size:19px;font-weight:600;color:#1a1a1a;
        background:linear-gradient(90deg,#ffd31a,#ffc000);max-width:300px;text-align:center}
  .chips{display:flex;flex-direction:column;align-items:center}.chips .chip{font-size:16px;padding:4px 12px;margin-top:6px}
  .chip.idle{background:linear-gradient(90deg,#8a8a8a,#6f6f6f);color:#111}
  .pill{padding:6px 12px;border-radius:10px;background:#1d1d1d;border:1px solid #3b3b3b;
        box-shadow:inset 0 1px 0 rgba(255,255,255,.06),0 4px 10px rgba(0,0,0,.5);font-size:26px;font-weight:500;white-space:nowrap}
  .pill u{text-decoration:none;color:#ffc400;font-size:22px;margin-left:3px}
  .tank{position:absolute;left:0;right:0;top:0;bottom:0;display:flex;flex-direction:column;
        justify-content:space-around;align-items:center;padding:18% 0 6%}
  .tank.many .pill{font-size:19px;padding:3px 9px}
  .empty{position:absolute;left:0;right:0;top:160px;padding:0 120px;font-size:30px;line-height:1.45;text-align:center}
  .dots i{font-style:normal}.dots i:nth-child(n+2){animation:1.5s step-end infinite}.dots i:nth-child(2){animation-name:dot2}.dots i:nth-child(3){animation-name:dot3}
  @keyframes dot2{0%{opacity:0}33.3%{opacity:1}}@keyframes dot3{0%{opacity:0}66.6%{opacity:1}}
  .pill,.chip,.hdr .m{cursor:pointer}
  .tabs{display:flex;gap:6px}
  .tabs button{font:inherit;font-size:21px;font-weight:600;color:#ddd;background:#1b1b1b;border:1px solid #444;
    border-radius:9px;padding:7px 20px;cursor:pointer}
  .tabs button.act{color:#1a1a1a;background:linear-gradient(90deg,#ffd31a,#ffc000);border-color:#ffc000}
  .pg{position:absolute;left:0;top:0;right:0;bottom:0}
  /* winter: a cold night sky behind the plant, a faint glow over the horizon; the floor stays.
     It reaches above the page: in the sidebar the plant page is shifted down, the sky must not end mid picture */
  .pg.plant.winter::before{content:"";position:absolute;left:0;right:0;top:-400px;height:${FLOOR + 380}px;pointer-events:none;z-index:0;
    background:radial-gradient(120% 30% at 50% 100%,rgba(170,195,230,.12),rgba(0,0,0,0) 70%),
      linear-gradient(to bottom,rgba(44,70,112,.34),rgba(44,70,112,.30) 50%,rgba(34,52,82,.16) 80%,rgba(0,0,0,0))}
  .stw{position:absolute;left:0;right:0;top:64px;bottom:0;padding:22px 28px;display:flex;gap:26px}
  .stmsg{margin:60px auto;max-width:900px;font-size:24px;line-height:1.5;color:#bbb;text-align:center}
  .pg.hide{display:none}
  .pg.ctl.ro .tg,.pg.ctl.ro .md{pointer-events:none;cursor:default}
  .pg.ctl.ro .tg{opacity:.7}
  .rohint{flex:0 0 100%;display:flex;align-items:center;gap:8px;font-size:18px;color:#aaa;margin:-12px 0 2px}
  .rohint svg{width:20px;height:20px}
  .tiles{position:absolute;left:0;right:0;top:64px;bottom:0;padding:30px 28px;display:flex;flex-wrap:wrap;
    gap:26px;align-content:flex-start;overflow-y:auto}
  .tile{width:490px;box-sizing:border-box;background:#1b1b1b;border:1px solid #3b3b3b;border-radius:14px;padding:18px 20px;
    box-shadow:inset 0 1px 0 rgba(255,255,255,.05),0 6px 16px rgba(0,0,0,.5)}
  .th{display:flex;align-items:center;gap:16px}
  .th img{height:96px;width:110px;object-fit:contain}
  .th .tx{flex:1;min-width:0}
  .tn{font-size:24px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .th .chip{display:inline-block;margin-top:8px;font-size:17px;padding:4px 12px}
  .tg{display:flex;align-items:center;gap:8px;font-size:22px;font-weight:700;color:#bbb;cursor:pointer;user-select:none}
  .tg b{width:76px;height:36px;border-radius:18px;background:#555;position:relative;transition:background .2s}
  .tg b:after{content:"";position:absolute;top:4px;left:4px;width:28px;height:28px;border-radius:50%;
    background:linear-gradient(#eee,#aaa);transition:left .2s}
  .tg.on b{background:linear-gradient(90deg,#ffd31a,#ffc000)}.tg.on b:after{left:44px}
  .modes{display:flex;gap:12px;margin-top:18px}
  .md{flex:1;font:inherit;font-size:18px;font-weight:600;color:#ddd;background:#232323;border:1px solid #444;border-radius:12px;
    padding:12px 6px;cursor:pointer;display:flex;flex-direction:column;align-items:center;gap:6px}
  .md i{font-style:normal;line-height:0}
  .ldr{align-items:center}.ldr .md{flex:0 0 calc((100% - 24px) / 3);box-sizing:border-box}
  .ld .ck{display:none;stroke:#ffc400}.ld.tp .ck{display:inline}.ld.tp .hd{display:none}
  .ldr .why{flex:1;min-width:0;font-size:17px;line-height:1.3;color:#aaa}
  .md.act{color:#ffc400;border-color:#ffc400;background:#2b2610}
  .tile .vrow{display:flex;gap:10px;margin-top:14px}.tile .vrow.wrap{flex-wrap:wrap;row-gap:8px}
  .tile .src{display:flex;flex-direction:column;align-items:flex-start;gap:4px}.tile .src span{font-size:13px;color:#aaa}
  .tile .pill{font-size:22px}
  .busy{opacity:.5;pointer-events:none}
  .sh{margin-top:18px}
  .sh .info{display:flex;align-items:baseline;gap:12px;margin-bottom:8px}.sh .info span{flex:1;font-size:14px;color:#aaa}
  .sh .info b{font-size:26px;font-weight:600;color:#ffc400}.sh .info i{font-style:normal;font-size:16px;color:#aaa}
  .sh .pnl{display:flex;align-items:flex-end;gap:14px;padding:10px 12px;background:#1d1d1d;border:1px solid #2c2c2c;border-radius:12px;
    box-shadow:inset 0 1px 4px rgba(0,0,0,.6)}
  .sh .sc{flex:1;display:flex;flex-direction:column;gap:9px;padding-bottom:8px}
  .sh .tk{position:relative;height:16px}
  .sh .tk i{position:absolute;top:0;left:calc(30px + (100% - 60px) * var(--f));width:2px;height:16px;margin-left:-1px;background:#ddd}
  .sh .tk i.m{top:4px;height:12px}.sh .tk i.on{background:#f2b62b}
  .sh .tr{position:relative;height:30px;box-sizing:border-box;border:2px solid #f2b62b;border-radius:7px;cursor:pointer;
    background:linear-gradient(90deg,#2f55e0,#6a3c98 40%,#8a3a6a 60%,#d63a28);box-shadow:0 0 2px rgba(242,182,43,.6)}
  .sh .tr{touch-action:pan-y;user-select:none}.sh:has(button) .tr{cursor:grab}.sh:has(button) .tr:active{cursor:grabbing}
  .sh:has(button) .info span{cursor:pointer}.sh.drag .mk{transition:none}
  .sh .mk{position:absolute;top:50%;left:calc(30px + (100% - 60px) * var(--f, .5));width:60px;height:44px;box-sizing:border-box;
    transform:translate(-50%,-50%);border:2px solid #f2b62b;border-radius:5px;box-shadow:0 0 2px rgba(242,182,43,.6);
    background:linear-gradient(135deg,#3b3b3b,#222 60%,#1c1c1c);transition:left .2s}
  .sh button{width:47px;height:47px;flex:none;padding:0;line-height:0;cursor:pointer;color:#f2b62b;box-sizing:border-box;
    border:2px solid #f2b62b;border-radius:7px;background:linear-gradient(#3a3a3a,#000);box-shadow:0 0 2px rgba(242,182,43,.6)}
  .sh button:disabled{opacity:.35;cursor:default}
  .ts{position:relative;margin-top:18px;height:52px;cursor:pointer}
  .ts .bar{position:absolute;left:0;right:0;top:0;height:28px;border-radius:6px;background:#3a3a3a;overflow:hidden;
    box-shadow:inset 0 1px 3px rgba(0,0,0,.6)}
  .ts .w{position:absolute;top:0;bottom:0;background:linear-gradient(#ffd31a,#ffb800)}
  .ts .bar::after{content:"";position:absolute;inset:0;pointer-events:none;
    background:repeating-linear-gradient(90deg,rgba(255,255,255,.8) 0 1px,transparent 1px 25%) left bottom/100% 9px no-repeat,
      repeating-linear-gradient(90deg,rgba(255,255,255,.55) 0 1px,transparent 1px calc(100% / 24)) left bottom/100% 5px no-repeat}
  .ts .w,.ts .lo{container-type:inline-size}
  .ts .lo{position:absolute;top:0;bottom:0;color:#ddd}
  .ts .bar b{position:absolute;top:2px;transform:translateX(-50%);font-size:17px;line-height:20px;color:inherit}.ts .w b{color:#222}
  @container (max-width:31px){.ts .bar b{display:none}}
  .ts .now{z-index:1;position:absolute;top:-6px;height:40px;width:3px;margin-left:-1px;background:#fff;box-shadow:0 0 4px #000}
  .ts .ax{position:absolute;left:0;right:0;top:32px;font-size:14px;color:#aaa}
  .ts .ax span{position:absolute;transform:translateX(-50%)}
  .ts .ax span:first-child{transform:none}.ts .ax span:last-child{transform:translateX(-100%)}
  .dlg{position:fixed;inset:0;z-index:10;background:rgba(0,0,0,.6);display:flex;align-items:center;justify-content:center;
    font-family:Roboto,Arial,sans-serif}
  .dlg .in{background:#1d1d1d;color:#eee;border:1px solid #ffc400;border-radius:12px;padding:18px 20px;width:min(440px,92vw);
    max-height:90vh;overflow:auto;box-sizing:border-box}
  .dlg h2{margin:0 0 12px;font-size:19px;color:#ffc400}
  .dlg .dy{display:flex;gap:4px;margin-bottom:14px}
  .dlg .dy button{flex:1;padding:7px 0;border-radius:7px;border:1px solid #444;background:#2a2a2a;color:#ddd;cursor:pointer;font-size:14px}
  .dlg .dy button.act{background:#ffc400;color:#1a1a1a;border-color:#ffc400;font-weight:700}
  .dlg .sl{display:flex;align-items:center;gap:8px;margin:8px 0;font-size:15px}
  .dlg .sb{margin-top:14px}.dlg .sb input{margin-left:auto}
  .dlg input,.dlg select{background:#2a2a2a;color:#eee;border:1px solid #555;border-radius:6px;padding:6px;font-size:15px;color-scheme:dark}
  .dlg input[type=number]{width:64px}
  .dlg .ap{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:14px;font-size:15px}
  .dlg .bt{display:flex;justify-content:flex-end;gap:8px;margin-top:18px}
  .dlg .bt button{padding:8px 16px;border-radius:8px;border:1px solid #555;background:#2a2a2a;color:#eee;cursor:pointer;font-size:15px}
  .dlg .bt .ok{background:#ffc400;color:#1a1a1a;border-color:#ffc400;font-weight:700}
  .dlg .msg{margin-top:10px;font-size:13px;color:#ffb3b3}.dlg .hint{font-size:13px;color:#aaa;margin-top:10px}
  /* phone held upright (see _isPhone): normal page flow, nothing is scaled */
  .phone .cv{position:static;width:auto;height:auto;transform:none;contain:none;display:flex;flex-direction:column}
  .phone .pg,.phone .tiles,.phone .hdr{position:static}
  .phone .hdr{order:-1;height:auto;flex-wrap:wrap;gap:8px 12px;padding:10px 12px}
  .phone .hdr h1{font-size:20px;gap:8px;min-width:0;overflow-wrap:anywhere}.phone .beta{font-size:11px;padding:2px 6px}
  .phone .hdr .m{font-size:15px}.phone .tabs{order:1;flex:0 0 100%}
  .phone .tabs button{flex:1;min-width:0;font-size:14px;padding:9px 4px}
  .phone .empty{position:static;padding:40px 20px;font-size:18px}
  .phone .list{position:relative;padding:12px 10px 6px 26px}
  .phone .list::before{content:"";position:absolute;left:11px;top:44px;bottom:46px;width:4px;border-radius:2px;background:#444}
  .phone .list.on::before{background:linear-gradient(#ff3b1f,#ff7a1f)}
  .phone .blk{position:relative;top:auto;flex-direction:row;align-items:center;gap:12px;margin-bottom:8px;padding:10px 12px;
    background:#1d1d1d;border:1px solid #333;border-radius:14px}
  .phone .blk.on{border-color:#5a4a14}
  .phone .blk::before{content:"";position:absolute;left:-12px;top:50%;width:11px;height:4px;margin-top:-2px;background:#444}
  .phone .blk.on::before{background:#ff5a1f}
  .phone .icbox{flex:0 0 84px;display:flex;justify-content:center}
  .phone .icon{display:block}.phone .icon .full{position:absolute}.phone .icon img{width:100%;height:100%}
  .phone .tank .pill{font-size:14px;padding:1px 6px;border-radius:6px}.phone .tank .pill u{font-size:12px;margin-left:1px}
  .phone .tapv{margin-bottom:4px}.phone .tapv .pill{font-size:12px;padding:1px 4px}
  .phone .info{flex:1;min-width:0}.phone .top{display:flex;flex-wrap:wrap;align-items:center;gap:6px 8px}
  .phone .name{flex:1 1 auto;margin:0;max-width:100%;font-size:17px;text-align:left;overflow-wrap:anywhere}
  .phone .chip{margin:0;max-width:100%;box-sizing:border-box;font-size:13px;padding:3px 9px;border-radius:7px}
  .phone .list .vals{padding:0;margin-top:7px;gap:6px;flex-direction:row;flex-wrap:wrap;justify-content:flex-start;align-items:center;width:auto}
  .phone .list .vals .br{display:none}.phone .pill{font-size:16px;padding:3px 8px;border-radius:8px}.phone .pill u{font-size:14px;margin-left:2px}
  .phone .rows{margin:9px 0 0;align-items:stretch}.phone .ashbar{width:auto;flex:1}.phone .ashrow{font-size:14px}
  .phone .tiles{display:block;padding:12px 10px 4px}.phone .rohint{margin:0 0 10px;font-size:14px}
  .phone .tile{width:auto;margin-bottom:10px;padding:14px}.phone .th{gap:12px}.phone .th img{width:72px;height:66px}
  .phone .tn{font-size:18px;white-space:normal;overflow-wrap:anywhere}.phone .th .chip{margin-top:6px}
  .phone .tg{font-size:17px;gap:6px}.phone .tg b{width:62px}.phone .tg.on b:after{left:30px}
  .phone .tile .pill{font-size:17px}.phone .md{font-size:14px;padding:10px 4px}.phone .modes{gap:8px}
  .phone .ash{font-size:15px}.phone .ash .tx{white-space:normal}.phone .sh .info b{font-size:21px}
  .phone .stw{position:relative;inset:auto;display:block;padding:12px 10px}.phone .stmsg{margin:24px 6px;font-size:16px}
  .phone .tank{padding:16px 0 9px}
  .wide .tiles{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;padding-bottom:12px}
  .wide .tile{margin:0}.wide .rohint{grid-column:1/-1;margin:0}
  @media (max-width:${PHONE_W - 1}px){.dlg .in{padding:16px 14px}.dlg .sl{gap:6px;white-space:nowrap}
    .dlg .sl input[type=time]{flex:1;min-width:0;box-sizing:border-box}.dlg .sl input[type=number]{width:52px;box-sizing:border-box}
    .dlg input[type=time]::-webkit-calendar-picker-indicator{display:none}}`;

  // icons ship with the integration (served by card.py under /eta_webservices_static)
  const ICON_BASE = "/eta_webservices_static/icons";
  // Pellet store with a suction probe changeover unit, drawn like on the ETAtouch: every probe with
  // its number, the active one yellow, locked ones red. Too many combinations for picture files.
  // Narrow columns get a taller store with larger numbers and probes.
  const PROBES = /Pellets_Umschalteinheit\/(\d)fach\.webp$/;
  const PROBE_LOCKED = /^(gesperrt|locked|blocked|bloccat|bloqu|verrouill)/i;
  const STORE_H = 185;
  const STORE_TALL = 320;
  const STORE_HEAP = "M13.0 211.4C15.6 210.5 23.8 208.5 28.4 206.3C33.0 204.1 36.3 200.2 40.8 198.0C45.2 195.7 50.0 195.3 55.1 192.6C60.3 189.9 66.1 184.6 71.6 181.6C77.1 178.5 83.6 176.6 88.0 174.1C92.5 171.6 93.9 170.9 98.3 166.7C102.8 162.4 108.9 153.8 114.8 148.8C120.6 143.8 126.1 140.6 133.3 136.9C140.5 133.1 150.4 127.4 157.9 126.4C165.5 125.4 172.3 128.4 178.5 130.9C184.7 133.4 189.5 138.7 195.0 141.3C200.4 144.0 205.2 145.5 211.4 146.7C217.6 147.9 225.1 146.9 232.0 148.8C238.8 150.6 243.3 152.8 252.5 157.7C261.7 162.7 281.3 175.1 287.1 178.6V270H13z";
  const storeSvg = (n, active, locked, tall) => {
    const few = n <= 4;
    const w = few ? (tall ? 40 : 25) : tall ? 27 : 22, bh = tall ? w : 25;
    const step = few ? 248 / n : 260 / n;
    const font = tall ? (few ? 32 : 26) : 15;
    const H0 = tall ? STORE_TALL : STORE_H;
    const floor = 85 + H0, k = (floor - 102) / 168;
    const text = 105 + font, top = text + 3, by = floor - 7 - bh, mid = (top + by) / 2 - 4, u = w / 25;
    const probes = Array.from({ length: n }, (_, i) => {
      const x = 150 + (i - (n - 1) / 2) * step, no = i + 1;
      const kind = locked.includes(no) ? "r" : no === active ? "y" : "g";
      const c = { r: "#e3151b", y: "#ffc400", g: "#8f8f8f" }[kind];
      const pw = (few ? 4.6 : 4) * (tall ? 1.4 : 1);
      const glow = kind === "g" ? "" : `<rect x="${x - w / 2 - 1}" y="${by - 1}" width="${w + 2}" height="${bh + 2}" rx="5" fill="${c}" opacity=".75" filter="url(#b)"/>`;
      const head = kind === "r"
        ? `<path d="M${x - 5 * u} ${by + bh / 2 - 5 * u}l${10 * u} ${10 * u}m0 ${-10 * u}l${-10 * u} ${10 * u}" stroke="#f3262c" stroke-width="${3.6 * u}"/>`
        : `<rect x="${x - 3.4 * u}" y="${by + 1.2}" width="${6.8 * u}" height="${bh - 2.4}" fill="url(#c)"/><path d="M${x - 4.6 * u} ${by + 1.4}v${bh - 2.8}M${x + 4.6 * u} ${by + 1.4}v${bh - 2.8}" stroke="url(#m)" stroke-width="${2.3 * u}"/>`;
      return `<text x="${x}" y="${text}" font-size="${font}" fill="${kind === "g" ? "#a2a2a2" : c}" text-anchor="middle" font-family="Eurostile,'Segoe UI',Roboto,Helvetica,Arial,sans-serif">${no}</text>
        <rect x="${x - pw / 2}" y="${top}" width="${pw}" height="${by - top}" fill="url(#${kind})"/><rect x="${x - pw / 2}" y="${top}" width="${pw}" height="${by - top}" fill="url(#l)"/>
        ${kind === "r" ? `<path d="M${x - 8} ${mid}l16-9v7l-16 9z" fill="#2b2b2b"/><path d="M${x - 8} ${mid}l16-9m-16 16l16-9" stroke="${c}" stroke-width="2.2"/>` : ""}
        ${glow}<rect x="${x - w / 2}" y="${by}" width="${w}" height="${bh}" rx="4" fill="url(#k)" stroke="${c}" stroke-width="${kind === "g" ? 0.9 : 1.4}"/>${head}`;
    }).join("");
    // vertical gradients: along the hoses in drawing units, else within the shape
    const lg = (id, ...stops) => `<linearGradient id="${id}" x1="0" x2="0" ${/[gyr]/.test(id)
      ? `gradientUnits="userSpaceOnUse" y1="${top}" y2="${by}"` : 'y1="0" y2="1"'}>${stops.map(([o, c, a = 1]) =>
      `<stop offset="${o}" stop-color="${c}" stop-opacity="${a}"/>`).join("")}</linearGradient>`;
    const hatch = (id, s, a, b) => `<pattern id="${id}" width="${s}" height="${s}" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="${s}" height="${s}" fill="${a}"/><rect width="${s / 2}" height="${s}" fill="${b}"/></pattern>`;
    return `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="${H0 * 4}" viewBox="0 100 300 ${H0}"><defs>
      ${lg("k", [0, "#3c3c3c"], [0.5, "#2c2c2c"], [0.52, "#1f1f1f"], [1, "#171717"])}${lg("m", [0, "#c9c9c9"], [1, "#7d7d7d"])}
      ${lg("g", [0, "#8e8e8e", 0], [0.12, "#8e8e8e"], [1, "#9a9a9a"])}${lg("y", [0, "#ffc400", 0.2], [0.14, "#ffc400"], [1, "#ffd000"])}${lg("r", [0, "#e3151b", 0.2], [0.14, "#d8161c"], [1, "#e3151b"])}
      ${hatch("d", 2.8, "#1f1f1f", "#444")}${hatch("e", 2, "#191919", "#1f1f1f")}${hatch("c", 1.8, "#1c1c1c", "#3f3f3f")}
      <pattern id="l" width="6" height="2" patternUnits="userSpaceOnUse"><rect width="6" height=".7" fill="#000" opacity=".22"/></pattern>
      <radialGradient id="v" cx=".5" cy=".5" r=".62"><stop offset=".35" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".62"/></radialGradient>
      <filter id="b" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="2.2"/></filter>
      <filter id="n" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB"><feTurbulence type="fractalNoise" baseFrequency=".8" numOctaves="3" seed="4"/>
        <feColorMatrix values=".17 .17 0 0 .04 .17 .17 0 0 .04 .17 .17 0 0 .04 0 0 0 0 1" result="t"/><feGaussianBlur in="SourceGraphic" stdDeviation=".7" result="s"/><feComposite in="t" in2="s" operator="in"/></filter>
      <filter id="u" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB"><feTurbulence type="fractalNoise" baseFrequency=".035 .05" numOctaves="2" seed="9"/>
        <feColorMatrix values="0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 1.6 0 0 0 -.62"/><feComposite in2="SourceGraphic" operator="in"/></filter></defs>
      <path d="M0 102H300V${100 + H0}H0z" fill="url(#d)"/><rect x="12" y="102" width="276" height="${floor - 100}" fill="#0c0c0c"/><rect x="13" y="102" width="274" height="${floor - 102}" fill="url(#e)"/>
      <g transform="matrix(1 0 0 ${k} 0 ${102 * (1 - k)})"><path d="${STORE_HEAP}" filter="url(#n)"/><path d="${STORE_HEAP}" filter="url(#u)" opacity=".35"/></g>
      <rect x="13" y="102" width="274" height="${floor - 102}" fill="url(#v)"/>
      ${probes}
      <path d="M13 102V${floor}H287V102" fill="none" stroke="#e2ad00" stroke-width="1.5"/><path d="M0 101.5H300" stroke="#ffc61a" stroke-width="2.6"/></svg>`;
  };
  const storeSrc = (n, active = 0, locked = [], tall = false) => `data:image/svg+xml,${encodeURIComponent(storeSvg(n, active, locked, tall))}`;
  const iconSrc = (file) => {
    const m = PROBES.exec(file);
    return m ? storeSrc(+m[1]) : `${ICON_BASE}/${file}?r=${ICON_REV}`;
  };
  // icon choices saved by earlier versions used .png names
  const webp = (file) => (file ? String(file).replace(/\.png$/, ".webp") : file);

  // card language: German, Italian, else English
  const langOf = (l) => ["de", "it"].find((x) => String(l || "").startsWith(x)) || "en";
  // inline text in the card language (Italian falls back to English)
  const tx = (lang, de, en, it) => (lang === "de" ? de : lang === "it" && it !== undefined ? it : en);
  const ICON_LOCK = '<svg viewBox="0 0 24 24"><path fill="currentColor" d="M12,17A2,2 0 0,0 14,15C14,13.89 13.1,13 12,13A2,2 0 0,0 10,15A2,2 0 0,0 12,17M18,8A2,2 0 0,1 20,10V20A2,2 0 0,1 18,22H6A2,2 0 0,1 4,20V10C4,8.89 4.9,8 6,8H7V6A5,5 0 0,1 12,1A5,5 0 0,1 17,6V8H18M12,3A3,3 0 0,0 9,6V8H15V6A3,3 0 0,0 12,3Z"/></svg>';
  // analytics tab (eta-analytics.js): loaded once, then shared by all cards
  let analytics = null;
  // winter effect (eta-snow.js) next to this script: only loaded when the setting is on
  const CARD_SRC = (document.currentScript && document.currentScript.src)
    || ((window.performance && performance.getEntriesByType ? performance.getEntriesByType("resource") : [])
      .find((e) => /\/eta-plant-card\.js/.test(e.name)) || {}).name || "";
  const SNOW_SRC = CARD_SRC ? CARD_SRC.replace(/eta-plant-card\.js/, "eta-snow.js") : "/eta_webservices_static/eta-snow.js";
  let snowMod = null;
  const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

  class EtaPlantCard extends HTMLElement {
    setConfig(config) {
      const prevEntry = this._config && this._config.entry;
      this._config = { ...config };
      if (this._raw && prevEntry === this._config.entry && this._hass) {
        this._topo = applyConfig(this._raw, this._config);
        this._build(); // keep the known plant, only re-render
      } else if (prevEntry !== this._config.entry) {
        this._resetPlant();
        if (this._hass) this._load();
      }
    }

    _resetPlant() {
      this._stopWatchingTabs();
      this._cancelControls();
      clearTimeout(this._setupTimer);
      if (this._snow) this._snow.stop();
      this._raw = this._topo = this._loading = this._stats = null;
      this._built = false;
      this._tab = "plant";
      this._helpModal = null;
      if (this.shadowRoot) this.shadowRoot.replaceChildren();
    }

    static getConfigElement() {
      return document.createElement("eta-plant-card-editor");
    }

    static getStubConfig() {
      return {};
    }

    getCardSize() {
      return 8;
    }

    // phone or tablet held upright: a list instead of the drawing. The width of the screen decides, not that
    // of the card: a narrow dashboard column on a large screen keeps the drawing.
    _isPhone() {
      const w = window.innerWidth;
      // only a new width counts: the on-screen keyboard makes an upright tablet look turned
      if (this._screenW !== w) {
        this._screenW = w;
        this._upright = w < PHONE_W || (w <= TABLET_W && window.innerHeight > w && matchMedia("(pointer:coarse)").matches);
      }
      return this._upright;
    }

    set hass(hass) {
      if (this._hass && (this._hass.connection !== hass.connection || this._hass.user?.id !== hass.user?.id)) {
        this._resetPlant();
      }
      this._hass = hass;
      if (!this._topo && !this._loading) this._load();
      if (this._built && this._builtLang !== this._lang()) this._build(); // HA language changed
      else if (this._built) this._update();
    }

    // back on the page while the first discovery runs: resume asking for the topology
    connectedCallback() {
      if (this._hass && !this._loading && (!this._topo || this._setupPending())) this._load();
      else if (this._topo) this._watchTabs();
      if (this._built) this._snowSync();
    }

    disconnectedCallback() {
      this._stopWatchingTabs();
      this._cancelControls();
      clearTimeout(this._setupTimer);
      if (this._snow) this._snow.stop();
    }

    _cancelControls() {
      for (const timer of Object.values(this._shTimer || {})) clearTimeout(timer);
      this._shTimer = this._shPending = this._swPending = this._pending = null;
    }

    // HA resubscribes on reconnect. Each subscription starts with a fresh snapshot.
    async _watchTabs() {
      const connection = this._hass.connection;
      if (!this.isConnected || this._tabWatch || !connection?.subscribeMessage) return;
      const watch = {};
      this._tabWatch = watch;
      try {
        const stop = await connection.subscribeMessage((tabs) => {
          if (this._tabWatch !== watch) return;
          const old = this._topo.tab_visibility;
          if (old?.control === tabs.control && old?.analytics === tabs.analytics) return;
          this._raw.tab_visibility = this._topo.tab_visibility = tabs;
          this._build();
        }, { type: "eta_webservices/tab_visibility/subscribe", entry_id: this._topo.entry_id });
        if (this._tabWatch === watch) watch.stop = stop;
        else await stop(); // detached or switched plants before the acknowledgement
      } catch {
        if (this._tabWatch !== watch) return;
        watch.retry = setTimeout(() => {
          this._tabWatch = null;
          this._watchTabs();
        }, 5000);
      }
    }

    _stopWatchingTabs() {
      const watch = this._tabWatch;
      if (!watch) return;
      this._tabWatch = null;
      clearTimeout(watch.retry);
      if (watch.stop) Promise.resolve().then(watch.stop).catch(() => {}); // connection closed
    }

    async _load() {
      const load = {};
      this._loading = load;
      this._stopWatchingTabs();
      try {
        const all = await this._hass.callWS({ type: "eta_webservices/topology" });
        if (this._loading !== load) return;
        const want = this._config.entry;
        this._raw = (want && all.find((e) => e.entry_id === want || e.title === want)) || all[0] || null;
        this._topo = applyConfig(this._raw, this._config);
      } catch (err) {
        if (this._loading !== load) return;
        this._topo = null;
        this._error = String(err && err.message ? err.message : err);
      }
      this._loading = false;
      this._build();
      if (this._topo) this._watchTabs();
      // the first discovery is still running: ask again until it is done
      clearTimeout(this._setupTimer);
      const setup = this._setupPending();
      if (setup) {
        this._setupTimer = setTimeout(() => { if (this.isConnected) this._load(); }, 5000);
      }
      // the sidebar panel hides its settings and editor buttons meanwhile
      if (setup !== this._setupShown) {
        this._setupShown = setup;
        this.dispatchEvent(new CustomEvent("eta-setup", { detail: { pending: setup }, bubbles: true, composed: true }));
      }
    }

    // setup notice: while the first discovery runs, and up to a minute after it, until
    // the entry has reloaded and its entities are there
    _setupPending() {
      const raw = this._raw;
      if (!raw) return false;
      if (raw.discovering) { this._setupUntil = Date.now() + 60000; return true; }
      return !raw.blocks.length && Date.now() < (this._setupUntil || 0);
    }

    _lang() {
      return langOf(this._config.language || (this._hass.locale && this._hass.locale.language) || this._hass.language);
    }

    // entity with a real value (not missing, unknown or "xxx")
    _valid(entityId) {
      const st = entityId && this._hass && this._hass.states[entityId];
      return !!st && !["unknown", "unavailable", "", "---", "xxx"].includes(String(st.state));
    }

    // data of the analytics tab: fetched when the tab opens, kept for 10 minutes
    async _loadStats(force) {
      const box = this.shadowRoot && this.shadowRoot.querySelector(".pg.stats .stw");
      if (!box || !this._topo?.tab_visibility?.analytics) return;
      const entry = this._topo.entry_id;
      const fresh = !force && this._stats && this._stats.entry === entry && Date.now() - this._stats.at < 600000;
      if (!fresh) {
        if (!box.innerHTML) box.innerHTML = `<div class="stmsg">${this._t("st_loading")}</div>`;
        let data = null;
        try {
          data = await this._hass.callWS({ type: "eta_webservices/analytics", entry_id: entry });
        } catch { /* show the existing empty state */ }
        if (!this.shadowRoot.contains(box)) return; // hidden or rebuilt while loading
        this._stats = { entry, at: Date.now(), data };
      }
      // the tab itself lives in eta-analytics.js, loaded the first time it opens
      const js = this._stats.data && this._stats.data.js;
      if (!this._renderStats && js) {
        try {
          analytics = analytics || import(js).then((m) => m.install(EtaPlantCard, { esc, H, labels: LABELS }));
          await analytics;
        } catch (err) {
          analytics = null;
        }
      }
      if (!this.shadowRoot.contains(box)) return;
      if (this._renderStats) this._renderStats(box);
      else box.innerHTML = `<div class="stmsg">${this._t("st_none")}</div>`;
    }

    _t(key) {
      return LABELS[this._lang()][key] || LABELS.en[key] || key;
    }

    // values of a part above its picture, and the sensors inside a buffer; colW: room for them
    _partValues(g, colW) {
      const b = g.b;
      const plant = this._topo.plant || {};
      const picked = (this._config.top || {})[b.id];
      let shown = (picked ? topChoices(b.type).filter((r) => picked.includes(r)) : TOP_VALUES[b.type] || [])
        .filter((r) => b.roles[r]).map((r) => b.roles[r]);
      // more temperatures next to the main one: a short label tells them apart
      const lbl = {};
      for (const r of LABELLED) if (b.roles[r]) lbl[b.roles[r]] = this._t(`lbl_${r}`);
      // buffer sensors top to bottom: all numbered sensors if present, else top / middle / bottom
      const numbered = bufferSensors(b.roles);
      const inner = numbered.length ? numbered : ["top", "middle", "bottom"].filter((r) => b.roles[r]);
      const hasInner = b.type === "buffer" && inner.length > 0;
      // main value found on the terminal but not selected in the integration: placeholder with a hint
      // the buffer's hot water zone often has no sensor: no hint for it, only for the charge
      const main = b.type === "buffer" ? "charge" : (TOP_VALUES[b.type] || [])[0];
      const ghost = main && !b.roles[main] && (b.unselected || {})[main] ? main : null;
      const auto = !shown.length && !hasInner && !ghost;
      if (auto) shown = this._autoValues(b); // no known roles: pick measurements
      if (b.type === "silo" && plant.silo_days) shown.push(plant.silo_days); // forecast: pellets last approx. n days
      // narrow columns: fewer value boxes; boilers, fresh water modules, heating circuits and other heat
      // sources keep theirs and wrap into a second row
      const KEEP = { boiler: 6, fwm: 3, heating_circuit: 3, external_heat: 5 };
      shown = shown.slice(0, (!auto && KEEP[b.type]) || Math.max(1, Math.floor(colW / 110)));
      // combi tank: the hot water temperature stands over the tap, not in the row above
      const tapAt = TAP[g.file];
      const tapE = b.type === "buffer" && tapAt && b.roles.hot_water;
      if (tapE) shown = shown.filter((e) => e !== b.roles.hot_water);
      const ghostUnit = ((EDIT_ROLES[b.type] || []).find((r) => r[0] === ghost) || [])[3] === "temp" ? " °C" : "";
      const vals = (ghost ? `<div class="pill ghost" data-hint="${esc(this._roleLabel(b.type, ghost))}: ${this._t("not_selected")}">?${ghostUnit}</div>` : "")
        + shown.map((e, i) => `${b.type === "fwm" && i === 2 ? '<i class="br"></i>' : ""}<div class="pill" data-e="${e}"${lbl[e] ? ` data-lbl="${esc(lbl[e])}"` : ""}></div>`).join("");
      const tank = b.type === "buffer"
        ? `<div class="tank${inner.length > 4 ? " many" : ""}" style="left:${g.body[0] * 100}%;right:${(1 - g.body[1]) * 100}%">${inner
            .map((r) => `<div class="pill" data-e="${b.roles[r]}"></div>`).join("")}</div>`
          + (tapE ? `<div class="tapv" style="left:${tapAt[0] * 100}%;bottom:${(1 - tapAt[1]) * 100}%"><div class="pill" data-e="${b.roles.hot_water}"></div></div>` : "")
        : "";
      return { vals, tank };
    }

    // list for a phone: the parts of the drawing from top to bottom, in the same order and with
    // the same pictures; the line on the left lights up where heat flows
    _listHtml() {
      const icons = this._config.icons || {};
      const sources = this._geo.filter((g) => ["boiler", "solar"].includes(g.b.type) || isHeat(g.b, icons)).map((g) => g.b.id).join(",");
      const firstBoiler = this._blocks.find((x) => x.type === "boiler");
      const rows = this._geo.map((g) => {
        const b = g.b;
        const { vals, tank } = this._partValues(g, W);
        const inside = (tank.match(/data-e=/g) || []).length;
        // visible part of the picture (without its transparent margins) fitted into the box
        const [x0, y0, x1, y1] = g.bx;
        const maxH = b.type === "buffer" ? Math.max(116, inside * 28) : ["heating_circuit", "fwm", "solar", "pool"].includes(b.type) ? 56 : 78;
        const h = Math.min(maxH / (y1 - y0), 84 / ((x1 - x0) * (g.w / g.h)));
        const w = h * (g.w / g.h);
        const name = this._name(b);
        const chips = b.partner && b.partner.roles.status && b.roles.status
          ? `<div class="chip" data-chip="${b.roles.status}" data-pre="${this._t("pellets")}"></div><div class="chip" data-chip="${b.partner.roles.status}" data-pre="${this._t("wood")}"></div>`
          : b.roles.status ? `<div class="chip" data-chip="${b.roles.status}"></div>` : "";
        return `<div class="blk t-${b.type}" data-b="${b.id}" data-flow="${b.type === "buffer" ? sources : b.id}">
            <div class="icbox"><div class="icon" style="width:${(x1 - x0) * w}px;height:${(y1 - y0) * h}px"><div class="full" style="left:${-x0 * w}px;top:${-y0 * h}px;width:${w}px;height:${h}px">
              <img data-type="${b.type}"${/^Kessel\/Brenner\/.*_ein\.webp$/.test(g.file) ? ` data-onoff="${g.file}"` : ""} data-file="${g.file}" src="${this._probeSrc(g) || iconSrc(g.file)}" alt="">${tank}</div></div></div>
            <div class="info"><div class="top"><div class="name">${name}</div>${chips}</div>
              ${vals ? `<div class="vals">${vals}</div>` : ""}${this._boilerRows(b, b === firstBoiler)}</div>
          </div>`;
      });
      return `<div class="list" data-flow="${this._blocks.map((b) => b.id).join(",")}">${rows.join("")}</div>`;
    }

    _build() {
      if (!this.shadowRoot) this.attachShadow({ mode: "open" });
      const root = this.shadowRoot;
      this._phone = this._isPhone();
      this._small = this._phone && window.innerWidth < PHONE_W; // charts, _fit() looks at the card itself
      root.innerHTML = `<style>${css}</style><ha-card${this._phone ? ' class="phone"' : ""}><div class="box"><div class="cv"></div></div></ha-card>`;
      const cv = root.querySelector(".cv");
      if (!this._topo) {
        cv.innerHTML = `<div class="empty">ETA: ${this._error || "keine Anlage gefunden"}</div>`;
        this._fit();
        return;
      }
      const blocks = mergeTwins(this._topo.blocks.filter((b) => ICONS[b.type] || b.type === "unknown"));
      // boilers with their own discharge (wood chips) get a virtual store in front
      if (!blocks.some((b) => b.type === "silo")) {
        const bi = blocks.findIndex((b) => b.type === "boiler" && b.roles.auger);
        if (bi >= 0) {
          const bo = blocks[bi];
          const roles = { auger: bo.roles.auger };
          if (bo.roles.discharge) roles.discharge = bo.roles.discharge;
          blocks.splice(bi, 0, { id: `${bo.id}/store`, type: "chip_store", object: "", name: null, roles, entities: [] });
        }
      }
      this._blocks = blocks;
      const n = Math.max(blocks.length, 1);
      const colW = W / n;
      const scale = Math.min(1, colW / 330);
      this._geo = blocks.map((b, i) => {
        let [file, iw, aspect] = ICONS[b.type] || ICONS.unknown;
        if (DEFAULT_BY_OBJECT[b.object]) [file, aspect] = DEFAULT_BY_OBJECT[b.object];
        // other heat source ("Fremdwärme"): the picture from the name the installer gave, else the module
        if (b.type === "external_heat" && !DEFAULT_BY_OBJECT[b.object]) {
          const guess = HEAT_BY_NAME.find(([re]) => re.test(b.name || ""));
          if (guess) [file, aspect] = [guess[1], 540 / 440];
        }
        // buffer whose hot water zone has a sensor (not "xxx") and no own hot water tank: combi tank
        if (b.type === "buffer" && this._valid(b.roles.hot_water) && !blocks.some((x) => ["dhw", "fwm"].includes(x.type))) [file, aspect] = ["FUBs/PufferFlex/Kombi.webp", 300 / 300];
        // changeover unit for suction probes: the store with its 3, 4 or 8 probes
        const probes = b.type === "silo" && this._probeCount(b);
        if (probes) [file, aspect] = [`Austragungen_Befuellungen/Pellets_Umschalteinheit/${probes}fach.webp`, 300 / STORE_H];
        const pick = webp((this._config.icons || {})[b.id]);
        const choice = pick && (ICON_CHOICES[b.type] || []).find((c) => c[1] === pick);
        if (pick) { file = pick; aspect = choice ? choice[2] : aspect; }
        const tall = !this._phone && PROBES.test(file) && colW < 200;
        if (tall) aspect = 300 / STORE_TALL;
        const bx = BBOX[file] || [0, 0, 1, 1];
        // same visible device height per type, independent of the image margins
        // other heat sources are drawn like a small boiler, not like a module
        const th = /^Kessel\/Brenner\//.test(file) ? 230 : TARGET_H[b.type] || TARGET_H.unknown;
        let h = th / (bx[3] - bx[1]);
        let w = h * aspect;
        const maxVisW = colW * 0.85;
        const visW = (bx[2] - bx[0]) * w;
        if (visW > maxVisW) { w *= maxVisW / visW; h *= maxVisW / visW; }
        const cx = colW * (i + 0.5);
        // the tank body, not the whole image, is centred in its column, as far as the
        // column has room: parts beside it (tap) must leave space for the next pipes
        const body = BODY[file] || [bx[0], bx[2]];
        const room = Math.max(0, colW / 2 - 40 - (bx[2] - 0.5) * w);
        const dx = BODY[file] ? Math.min((0.5 - (body[0] + body[1]) / 2) * w, room) : 0;
        const x0 = cx - w / 2 + dx;
        const sink = (1 - bx[3]) * h; // transparent margin below the device
        const y0 = FLOOR - h + sink;
        return {
          b, file, tall, bx, body, cx, w, h, x0, y0, sink, dx: dx || 0, left: x0 + bx[0] * w, right: x0 + bx[2] * w,
          bodyRight: x0 + body[1] * w,
          shift: BODY[file] ? x0 + (body[0] + body[1]) / 2 * w - cx : 0,
          top: y0 + bx[1] * h, bottom: y0 + bx[3] * h, anchors: ANCHORS[file],
        };
      });
      if (!this._phone) this._roomForHoses();

      const firstBoiler = blocks.find((x) => x.type === "boiler");
      let html = `<div class="pg plant">${this._phone ? this._listHtml() : `<div class="floor"></div>${this._pipes()}`}`;
      // first discovery still running: no parts yet, say so instead of "nothing detected"
      if (!blocks.length) html += `<div class="empty">${this._setupPending()
        ? `${this._t("setup")}<span class="dots"><i>.</i><i>.</i><i>.</i></span>` : this._t("no_blocks")}</div>`;
      for (const g of this._phone ? [] : this._geo) {
        const b = g.b;
        const { vals, tank } = this._partValues(g, colW);
        // values, name and status stand over the tank body
        const mv = g.shift ? ` style="transform:translateX(${g.shift}px)"` : "";
        html += `<div class="blk t-${b.type}" data-b="${b.id}" style="left:${g.cx - colW / 2}px;width:${colW}px">
          <div class="stack">${this._boilerRows(b, b === firstBoiler)}<div class="vals"${mv}>${vals}</div>
          <div class="icon" style="margin-bottom:${-g.sink}px${g.dx ? `;transform:translateX(${g.dx}px)` : ""}"><div class="shadow" style="bottom:${g.sink - 12}px"></div><img data-type="${b.type}"${/^Kessel\/Brenner\/.*_ein\.webp$/.test(g.file) ? ` data-onoff="${g.file}"` : ""}${b.type === "heating_circuit" ? ` data-file="${g.file}"` : ""} src="${this._probeSrc(g) || iconSrc(g.file)}" style="width:${g.w}px">${tank}</div></div>
          <div class="name"${mv}>${this._name(b)}</div>
          ${b.partner && b.partner.roles.status && b.roles.status
            ? `<div class="chips"${mv}><div class="chip" data-chip="${b.roles.status}" data-pre="${this._t("pellets")}"></div><div class="chip" data-chip="${b.partner.roles.status}" data-pre="${this._t("wood")}"></div></div>`
            : b.roles.status ? `<div class="chip" data-chip="${b.roles.status}"${mv}></div>` : ""}
        </div>`;
      }
      const visibility = this._topo.tab_visibility;
      const ctl = visibility?.control ? this._controlHtml() : null;
      const tabs = ["plant"];
      if (ctl) tabs.push("ctl");
      else this._cancelControls();
      if (visibility?.analytics) tabs.push("stats");
      else {
        this._stats = null;
        this._helpModal = null;
      }
      if (!tabs.includes(this._tab)) this._tab = "plant";
      const tab = this._tab;
      // read-only mode: the tab shows the states as they are, nothing can be changed
      const ro = !!this._topo.read_only;
      const ctlHtml = ro && ctl ? ctl.replace('<div class="tiles">', `<div class="tiles"><div class="rohint">${ICON_LOCK}${this._t("ro_mode")}</div>`) : ctl;
      html += "</div>";
      if (ctl) html += `<div class="pg ctl ${tab === "ctl" ? "" : "hide"}${ro ? " ro" : ""}">${ctlHtml}</div>`;
      if (visibility?.analytics) html += `<div class="pg stats ${tab === "stats" ? "" : "hide"}"><div class="stw"></div></div>`;
      html = html.replace('<div class="pg plant">', `<div class="pg plant ${tab === "plant" ? "" : "hide"}">`);
      html += `<div class="hdr"><h1>${esc(this._config.title || this._topo.title || "ETA")}${this._phone ? '<span class="beta">BETA</span>' : ""}</h1>
        ${tabs.length > 1 ? `<div class="tabs">${tabs.map((x) => `<button data-tab="${x}" class="${tab === x ? "act" : ""}">${this._t(x === "ctl" ? (ro ? "tab_ops" : "tab_ctl") : `tab_${x}`)}</button>`).join("")}</div>` : ""}
        <span class="m" id="outside"></span></div>`;
      cv.innerHTML = html;
      cv.querySelectorAll(".tabs button").forEach((btn) => btn.addEventListener("click", () => {
        this._tab = btn.dataset.tab;
        this._helpModal = null;
        cv.querySelectorAll(".tabs button").forEach((x) => x.classList.toggle("act", x === btn));
        for (const x of tabs) cv.querySelector(`.pg.${x}`).classList.toggle("hide", this._tab !== x);
        if (this._tab === "stats") this._loadStats();
        this._snowSync();
      }));
      if (tab === "stats") this._loadStats();
      // on/off switches directly; switching off asks first, so nothing goes off by accident
      cv.querySelectorAll(".tg").forEach((el) => el.addEventListener("click", () => {
        if (ro) return;
        const sw = el.dataset.sw;
        const want = !this._shownOn(sw);
        if (!want && !window.confirm(`${el.dataset.n} ${this._t("ask_off")}`)) return;
        // the state only updates with the next poll: show the new position until then
        this._swPending = this._swPending || {};
        this._swPending[sw] = { on: want, until: Date.now() + 180000 };
        this._call(el, sw, want ? "turn_on" : "turn_off");
        this._update();
      }));
      // temperature slider: arrows move 10 % per click, the knob can be dragged (10 % steps);
      // written once the clicks stop or the knob is let go
      cv.querySelectorAll(".sh").forEach((el) => {
        const e = el.dataset.sh;
        const info = () => this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId: e }, bubbles: true, composed: true }));
        const tr = el.querySelector(".tr");
        const set = (v, delay) => {
          this._shPending = this._shPending || {};
          this._shTimer = this._shTimer || {};
          this._shPending[e] = { v, until: Date.now() + 180000 };
          clearTimeout(this._shTimer[e]);
          this._update();
          if (delay === null) return;
          this._shTimer[e] = setTimeout(() => {
            el.classList.add("busy");
            this._hass.callService("number", "set_value", { entity_id: e, value: v })
              .catch(() => { delete this._shPending?.[e]; })
              .finally(() => { setTimeout(() => el.classList.remove("busy"), 800); this._update(); });
          }, delay);
        };
        if (!e.startsWith("number.")) { tr.addEventListener("click", info); return; }
        el.querySelector(".info span").addEventListener("click", info);
        el.querySelectorAll("button").forEach((btn) => btn.addEventListener("click", () => {
          const cur = this._shiftValue(e);
          if (cur === null) return;
          set(Math.max(-100, Math.min(100, Math.round(cur / SHIFT_STEP) * SHIFT_STEP + SHIFT_STEP * +btn.dataset.d)), 900);
        }));
        // the knob travels between half its length from both ends of the track (see .mk)
        const at = (x) => {
          const r = tr.getBoundingClientRect();
          const f = (x - r.left - 2 - 30) / Math.max(r.width - 4 - 60, 1);
          const v = Math.round((Math.min(Math.max(f, 0), 1) * 200 - 100) / SHIFT_STEP) * SHIFT_STEP;
          return Object.is(v, -0) ? 0 : v;
        };
        let drag = null;
        tr.addEventListener("pointerdown", (ev) => {
          if (this._shiftValue(e) === null) return;
          drag = { start: this._shiftValue(e) };
          el.classList.add("drag");
          tr.setPointerCapture(ev.pointerId);
          set(at(ev.clientX), null);
        });
        tr.addEventListener("pointermove", (ev) => { if (drag) set(at(ev.clientX), null); });
        const end = (ev, cancel) => {
          if (!drag) return;
          const v = cancel ? drag.start : at(ev.clientX);
          drag = null;
          el.classList.remove("drag");
          set(v, v === this._shiftReal(e) ? null : 0);
        };
        tr.addEventListener("pointerup", (ev) => end(ev, false));
        tr.addEventListener("pointercancel", (ev) => end(ev, true));
      });
      cv.querySelectorAll(".ts").forEach((el) => el.addEventListener("click", () => {
        const b = this._blocks.find((x) => x.id === el.dataset.ts);
        if (b) this._openTimes(b);
      }));
      // charge keys of buffer and hot water tank: ETA switches them off again after charging
      cv.querySelectorAll(".ld").forEach((el) => el.addEventListener("click", () => {
        if (ro) return;
        const e = el.dataset.ld;
        const want = !this._shownOn(e);
        if (want && el.dataset.ask && !window.confirm(`${el.dataset.ask}: ${this._t("ask_load")}`)) return;
        this._swPending = this._swPending || {};
        this._swPending[e] = { on: want, until: Date.now() + 180000 };
        this._call(el, e, want ? "turn_on" : "turn_off");
        this._update();
      }));
      cv.querySelectorAll(".md:not(.ld)").forEach((el) => el.addEventListener("click", () => {
        if (ro || el.classList.contains("act")) return;
        // the other mode keys only update with the next poll: show the chosen one alone until then
        this._pending = this._pending || {};
        this._pending[el.closest(".tile").dataset.tile] = { md: el.dataset.md, until: Date.now() + 180000 };
        // ETA keeps "Auto" on while a heat/setback key overrides it: writing "on" again
        // changes nothing, so the active override keys are switched off first
        const ends = [];
        if (el.dataset.mode === "auto") {
          el.closest(".modes").querySelectorAll(".md").forEach((o) => {
            if (o === el) return;
            [o.dataset.md, o.dataset.also].filter((e) => e && this._isOn(e)).forEach((e) => ends.push(e));
          });
        }
        this._call(el, el.dataset.md, "turn_on", ends);
        this._update();
      }));
      // every value and status chip opens its own entity, the rest of the block the status
      cv.querySelectorAll("[data-e],[data-chip],[data-ash],[data-hop]").forEach((el) => el.addEventListener("click", (ev) => {
        ev.stopPropagation();
        this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId: el.dataset.e || el.dataset.chip || el.dataset.ash || el.dataset.hop }, bubbles: true, composed: true }));
      }));
      cv.querySelectorAll("[data-hint]").forEach((el) => el.addEventListener("click", (ev) => {
        ev.stopPropagation();
        this._hint(el.dataset.hint);
      }));
      const outEl = cv.querySelector("#outside");
      if (outEl) outEl.addEventListener("click", () => {
        const out = this._topo.plant && this._topo.plant.outside;
        if (out) this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId: out }, bubbles: true, composed: true }));
      });
      cv.querySelectorAll(".blk").forEach((el) => {
        el.addEventListener("click", () => {
          const b = this._blocks.find((x) => x.id === el.dataset.b);
          const entityId = b.roles.status || Object.values(b.roles)[0] || b.entities[0];
          if (!entityId) return;
          this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId }, bubbles: true, composed: true }));
        });
      });
      this._built = true;
      this._builtLang = this._lang();
      if (!this._ro) {
        this._ro = new ResizeObserver(() => this._fit());
        this._ro.observe(this);
        window.addEventListener("resize", () => this._fit());
      }
      this._fit();
      this._update();
    }

    // highest hopper content of the last HOPPER_HOURS from the recorder, refreshed hourly
    _hopperFull(entityId) {
      this._hop = this._hop || {};
      const c = this._hop[entityId];
      if (!c || (!c.busy && Date.now() - c.t > 3600e3)) {
        this._hop[entityId] = { max: c ? c.max : null, t: Date.now(), busy: true };
        const start = new Date(Date.now() - HOPPER_HOURS * 3600e3).toISOString();
        this._hass.callWS({
          type: "history/history_during_period", start_time: start, entity_ids: [entityId],
          minimal_response: true, no_attributes: true, significant_changes_only: false,
        }).then((res) => {
          const vals = (res[entityId] || []).map((x) => Number(x.s ?? x.state)).filter((x) => !Number.isNaN(x));
          const max = vals.length ? Math.max(...vals) : null;
          this._hop[entityId] = { max: max && max > 1 ? max : null, t: Date.now(), busy: false };
          this._update();
        }).catch(() => { this._hop[entityId] = { max: null, t: Date.now(), busy: false }; });
      }
      return this._hop[entityId].max;
    }

    // above the boiler: ash box (first boiler) and pellet hopper, one bar each
    _boilerRows(b, first) {
      if (b.type !== "boiler") return "";
      const plant = this._topo.plant || {};
      const rows = [];
      if (first && plant.ash_fill) rows.push(`<div class="ashrow" data-ash="${plant.ash_fill}">${ashSvg(22)}<div class="ashbar"><i></i></div><span class="pc"></span></div>`);
      if (b.roles.hopper) rows.push(`<div class="ashrow hop" data-hop="${b.roles.hopper}">${hopSvg(22)}<div class="ashbar"><i></i></div><span class="pc"></span></div>`);
      return rows.length ? `<div class="rows">${rows.join("")}</div>` : "";
    }

    // second tab: boiler / heating circuit control via the integration's switches
    _controlHtml() {
      // SH-TWIN: both parts get their own tile (own status and on/off)
      const all = this._blocks.flatMap((b) => (b.partner ? [b, b.partner] : [b]));
      const tiles = all.filter((b) => b.roles.switch || b.roles.heat || b.roles.auto || b.roles.lower || b.roles.load || b.roles.load_dhw || (["dhw", "fwm"].includes(b.type) && b.roles.slot_0_0) || (b.roles.shift && !b.roles.room));
      const plant = this._topo.plant || {};
      const side = this._topo.blocks.filter((b) => SIDE_ICONS[b.type]);
      const epHtml = side.map((b) => {
        const st = b.roles.status || this._guessStatus(b);
        const ret = b.roles.return ? `<div class="vrow"><div class="pill" data-e="${b.roles.return}"></div></div>` : "";
        // switch valve: temperature of both heat sources, with their names
        const src = ["source_1", "source_2"].filter((r) => b.roles[r]).map((r) =>
          `<div class="src"><span>${this._t(r)}</span><div class="pill" data-e="${b.roles[r]}"></div></div>`).join("");
        // heat meter: power and yields, then the temperatures
        // heating rod: power and energy; it glows while the power is above 0 (else on/off, else status)
        const rod = b.type === "heating_rod" ? ["power", "today", "energy"].filter((r) => b.roles[r]) : [];
        const rodVals = rod.length ? `<div class="vrow wrap">${rod.map((r) => `<div class="pill" data-e="${b.roles[r]}"${r === "today" ? ` data-lbl="${esc(this._t("lbl_today"))}"` : ""}></div>`).join("")}</div>` : "";
        const rodOn = b.type === "heating_rod" ? ` data-pw="${b.roles.power || ""}" data-on="${b.roles.switch || ""}"` : "";
        const meter = b.type === "heat_meter" ? METER_ROWS.map((row) => row.filter(([r]) => b.roles[r]))
          .filter((row) => row.length).map((row) => `<div class="vrow wrap">${row.map(([r, l]) =>
            `<div class="pill" data-e="${b.roles[r]}"${l ? ` data-lbl="${esc(this._t(l))}"` : ""}></div>`).join("")}</div>`).join("") : "";
        return `<div class="tile" data-tile="${b.id}"><div class="th">
          <img src="${iconSrc(SIDE_ICONS[b.type].off)}" data-ep="${st || ""}" data-side="${b.type}"${rodOn}>
          <div class="tx"><div class="tn">${this._name(b)}</div>${st ? `<div class="chip" data-chip="${st}"></div>` : ""}</div>
        </div>${b.type === "heat_meter" ? meter : b.type === "heating_rod" ? rodVals : ret}${src ? `<div class="vrow">${src}</div>` : ""}</div>`;
      }).join("");
      if (!tiles.length && epHtml) return `<div class="tiles">${epHtml}</div>`;
      if (!tiles.length) {
        const any = this._blocks.some((b) => ["boiler", "heating_circuit"].includes(b.type));
        return any ? `<div class="tiles"><div class="empty">${this._t("no_ctl")}</div></div>` : null;
      }
      const geo = Object.fromEntries(this._geo.map((g) => [g.b.id, g]));
      const svg = (body) => `<svg viewBox="0 0 40 40" width="38" height="38" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round">${body}</svg>`;
      const rays = [0, 45, 90, 135, 180, 225, 270, 315].map((d) => {
        const r = (d * Math.PI) / 180;
        return `<line x1="${20 + 12 * Math.cos(r)}" y1="${20 + 12 * Math.sin(r)}" x2="${20 + 17 * Math.cos(r)}" y2="${20 + 17 * Math.sin(r)}"/>`;
      }).join("");
      const modes = [
        ["heat", svg(`<circle cx="20" cy="20" r="7" fill="currentColor"/>${rays}`)],
        // crescent lit on the left side, as on the ETA terminal
        ["lower", svg(`<path d="M24 4.5A16 16 0 1 0 35.5 24 13 13 0 0 1 24 4.5Z" fill="currentColor" stroke="none"/>`)],
        ["auto", svg(`<circle cx="20" cy="20" r="15"/><path d="M20 10v10l7 4"/>`)],
      ];
      // thermometer, arrow and hand; a clock replaces the hand while a time program is set
      // (same meaning as on the ETA terminal)
      const tank = svg(`<g stroke-width="2.2"><path d="M6 24.5V7a3.5 3.5 0 0 1 7 0v17.5a6.5 6.5 0 1 1-7 0Z"/><path d="M9.5 28V12"/></g>
        <circle cx="9.5" cy="30" r="3" fill="currentColor" stroke="none"/>
        <path d="M27 2l8.5 9H31v6h-8v-6h-4.5Z" fill="currentColor" stroke="none"/>
        <g class="hd" stroke-width="2.9"><path d="M24 28v-6.5M27.6 27v-7.5M31.2 27v-6.8M34.7 28v-4.5M20 26.5l3.5 4"/><path d="M24 27h10.7v3.5c0 4-2.2 6-5.400 6s-4.300-1.5-5.8-5.5Z" fill="currentColor" stroke-width="1.5" stroke-linejoin="round"/></g>
        <g class="ck" stroke-width="2.2"><circle cx="28" cy="28.5" r="8"/><path d="M28 24v4.8l3.2 1.900"/></g>`);
      const drop = svg(`<path d="M20 5C20 5 9 17.5 9 25a11 11 0 0 0 22 0C31 17.5 20 5 20 5Z"/><path d="M20 31v-11M15.5 24l4.5-4.5 4.5 4.5"/>`);
      return `<div class="tiles">${tiles.map((b) => {
        const name = this._name(b);
        // all values of the part and its pumps (the slider position has its own control);
        // an entity that serves two roles stands there once
        const seen = new Set();
        const vals = [...topChoices(b.type).filter((r) => r !== "shift"), "pump", "mix_pump"]
          .filter((r) => b.roles[r] && !seen.has(b.roles[r]) && seen.add(b.roles[r]))
          .map((r) => `<div class="pill" data-e="${b.roles[r]}"${CTL_LABELLED.includes(r) ? ` data-lbl="${esc(this._t(`lbl_${r}`))}"` : ""}></div>`).join("");
        // temporary keys when available: "Heizen" = ETA "Kommen" (until the next setback time),
        // "Absenken" = ETA "Gehen" (until the next heating time)
        const temp = { heat: "come", lower: "go" };
        const target = (r) => (temp[r] && b.roles[temp[r]]) || b.roles[r];
        const m = modes.filter(([r]) => target(r)).map(([r, ic]) => {
          const also = temp[r] && b.roles[temp[r]] && b.roles[r] ? ` data-also="${b.roles[r]}"` : "";
          return `<button class="md" data-mode="${r}" data-md="${target(r)}"${also}><i>${ic}</i>${this._t(r)}</button>`;
        }).join("");
        // charging a buffer can start the boiler: ask first
        const load = ["load", "load_dhw"].filter((r) => b.roles[r]).map((r) => {
          const ask = b.type === "buffer" && r === "load" ? ` data-ask="${name}"` : "";
          return `<button class="md ld" data-ld="${b.roles[r]}"${ask}${ask && b.roles.load_status ? ` data-st="${b.roles.load_status}"` : ""}><i>${ask ? tank : drop}</i>${this._t(r)}</button>`;
        }).join("") + (b.roles.load && b.roles.load_status ? `<div class="why" data-why="${b.roles.load_status}" data-of="${b.roles.load}"></div>` : "");
        return `<div class="tile" data-tile="${b.id}">
          <div class="th">${geo[b.id] ? `<img${/^Kessel\/Brenner\/.*_ein\.webp$/.test(geo[b.id].file) ? ` data-onoff="${geo[b.id].file}"` : ""} src="${iconSrc(geo[b.id].file)}">`
            : DEFAULT_BY_OBJECT[b.object] ? `<img src="${iconSrc(DEFAULT_BY_OBJECT[b.object][0])}">` : ""}
            <div class="tx"><div class="tn">${name}</div>${b.roles.status ? `<div class="chip" data-chip="${b.roles.status}"></div>` : ""}</div>
            ${b.roles.switch ? `<div class="tg" data-sw="${b.roles.switch}" data-n="${name}">0<b></b>I</div>` : ""}
          </div>
          ${vals ? `<div class="vrow wrap">${vals}</div>` : ""}
          ${b.type === "boiler" && plant.ash_fill && b === this._blocks.find((x) => x.type === "boiler")
            ? `<div class="ash" data-ash="${plant.ash_fill}">${ashSvg(38)}
                <div class="col"><div class="tx"><b></b><span></span></div><div class="bar"><i></i></div><div class="fc"></div></div></div>` : ""}
          ${b.roles.hopper ? `<div class="ash hop" data-hop="${b.roles.hopper}">${hopSvg(38)}
                <div class="col"><div class="tx"><b></b><span></span></div><div class="bar"><i></i></div></div></div>` : ""}
          ${m ? `<div class="modes">${m}</div>` : ""}
          ${load ? `<div class="modes ldr">${load}</div>` : ""}
          ${b.roles.shift && !b.roles.room ? `<div class="sh" data-sh="${b.roles.shift}">
            <div class="info"><span>${this._t("shift")}</span><i></i><b></b></div>
            <div class="pnl">${b.roles.shift.startsWith("number.") ? `<button data-d="-1" title="${this._t("colder")}"><svg viewBox="0 0 12 24" width="12" height="24"><path d="M0 12L12 0V24Z" fill="currentColor"/></svg></button>` : ""}
              <div class="sc"><div class="tk">${[-100, -50, 0, 50, 100].map((v) => `<i data-v="${v}"${v % 100 ? ' class="m"' : ""} style="--f:${(v + 100) / 200}"></i>`).join("")}</div>
                <div class="tr"><i class="mk"></i></div></div>
              ${b.roles.shift.startsWith("number.") ? `<button data-d="1" title="${this._t("warmer")}"><svg viewBox="0 0 12 24" width="12" height="24"><path d="M12 12L0 0V24Z" fill="currentColor"/></svg></button>` : ""}</div></div>` : ""}
          ${b.roles.slot_0_0 || b.roles.slot_6_2 ? `<div class="ts" data-ts="${b.id}"><div class="bar"></div>
            <div class="ax">${[0, 6, 12, 18, 24].map((h) => `<span style="left:${h / 24 * 100}%">${h}</span>`).join("")}</div></div>` : ""}
        </div>`;
      }).join("")}${epHtml}</div>`;
    }

    // slider position as Home Assistant has it
    _shiftReal(entityId) {
      const st = this._hass.states[entityId];
      return st && st.state !== "" && !Number.isNaN(Number(st.state)) ? Number(st.state) : null;
    }

    // slider position in %, a value set on the card shows until the next poll confirms it
    _shiftValue(entityId) {
      const p = this._shPending && this._shPending[entityId];
      const real = this._shiftReal(entityId);
      if (p && (Date.now() > p.until || real === p.v)) delete this._shPending[entityId];
      else if (p) return p.v;
      return real;
    }

    // no detection rule for the separator status yet: take the first text value of the
    // block (e.g. "Bereit"); a value picked under "Werte zuordnen" replaces it
    _guessStatus(b) {
      return b.entities.find((e) => {
        const st = this._hass.states[e];
        return st && e.startsWith("sensor.") && !(st.attributes || {}).unit_of_measurement
          && /^[^\d]+$/.test(String(st.state)) && !["unknown", "unavailable"].includes(st.state);
      }) || null;
    }

    // "06:00 - 21:00" or "06:00 - 21:00: 21 °C" -> [start, end] in minutes, null if empty
    _slot(entityId) {
      const st = entityId && this._hass.states[entityId];
      const m = st && String(st.state).match(/(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})/);
      if (!m) return null;
      const a = +m[1] * 60 + +m[2];
      const z = +m[3] * 60 + +m[4];
      return z > a ? [a, z] : null;
    }

    // "06:00 - 21:00" or "06:00 - 21:00 21" -> {a, z, t}; empty slot = 00:00 - 00:00
    _slotVal(entityId) {
      const st = entityId && this._hass.states[entityId];
      const m = st && String(st.state).match(/(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})\D*([\d.,]+)?/);
      const pad = (h, mi) => `${String(h).padStart(2, "0")}:${mi}`;
      if (!m) return { a: "00:00", z: "00:00", t: null };
      return { a: pad(m[1], m[2]), z: pad(m[3], m[4]), t: m[5] ? Number(m[5].replace(",", ".")) : null };
    }

    // editor of heating or charging times: one weekday, three slots, optionally copied to other days
    _openTimes(b) {
      const root = this.shadowRoot;
      const t = (k) => this._t(k);
      let day = (new Date().getDay() + 6) % 7;
      const ent = (d, n) => b.roles[`slot_${d}_${n}`];
      const feat = (e) => Number(((this._hass.states[e] || {}).attributes || {}).supported_features || 0);
      const setback = (d) => {
        const e = b.roles[`setback_${d}`];
        return e && this._valid(e) ? e : null;
      };
      const dlg = document.createElement("div");
      dlg.className = "dlg";
      root.appendChild(dlg);
      const close = () => dlg.remove();
      const render = () => {
        const writable = [0, 1, 2].some((n) => feat(ent(day, n))) || (setback(day) || "").startsWith("number.");
        const rows = [0, 1, 2].map((n) => {
          const e = ent(day, n);
          if (!e) return "";
          const v = this._slotVal(e);
          const dis = feat(e) ? "" : "disabled";
          const temp = feat(e) & 2 ? `<input type="number" step="0.5" data-t="${n}" value="${v.t ?? ""}" ${dis}> °C` : "";
          return `<div class="sl">${n + 1}. ${t("from")} <input type="time" step="900" data-a="${n}" value="${v.a}" ${dis}>
            ${t("to")} <input type="time" step="900" data-z="${n}" value="${v.z === "24:00" ? "23:59" : v.z}" ${dis}> ${temp}</div>`;
        }).join("");
        // temperature outside the slots: only there when the slots have a target temperature
        const sb = setback(day);
        const lim = (sb && this._hass.states[sb].attributes) || {};
        const low = sb ? `<div class="sl sb">${t("setback_t")} <input type="number" data-sb min="${lim.min ?? ""}" max="${lim.max ?? ""}" step="${lim.step ?? "any"}"
          value="${this._hass.states[sb].state}" ${sb.startsWith("number.") ? "" : "disabled"}> °C</div>` : "";
        dlg.innerHTML = `<div class="in"><h2>${t({ dhw: "times_dhw", fwm: "times_fwm" }[b.type] || "times")} – ${this._name(b)}</h2>
          <div class="dy">${t("days").map((d, i) => `<button data-d="${i}" class="${i === day ? "act" : ""}">${d}</button>`).join("")}</div>
          ${rows}${low}
          ${writable ? `<div class="ap">${t("apply")} <select id="ap">
            <option value="day">${t("only_day")}</option><option value="wd">${t("workdays")}</option>
            <option value="we">${t("weekend")}</option><option value="all">${t("all_days")}</option></select></div>`
            : `<div class="hint">${t(this._topo.read_only ? "ro_mode" : "ro")}</div>`}
          <div class="msg"></div>
          <div class="bt"><button class="no">${t("cancel")}</button>${writable ? `<button class="ok">${t("save")}</button>` : ""}</div></div>`;
        dlg.querySelectorAll(".dy button").forEach((x) => x.addEventListener("click", () => { day = +x.dataset.d; render(); }));
        dlg.querySelector(".no").addEventListener("click", close);
        const ok = dlg.querySelector(".ok");
        if (ok) ok.addEventListener("click", () => save(ok));
      };
      const save = async (ok) => {
        // Finish a submitted schedule on the original connection even if the card rebuilds.
        const hass = this._hass;
        const msg = dlg.querySelector(".msg");
        const val = (sel) => { const x = dlg.querySelector(sel); return x ? x.value : ""; };
        const slots = [0, 1, 2].map((n) => ({
          a: val(`[data-a="${n}"]`) || "00:00", z: val(`[data-z="${n}"]`) || "00:00", t: val(`[data-t="${n}"]`),
        }));
        if (slots.some((x) => x.a > x.z)) { msg.textContent = t("bad_slot"); return; }
        const low = dlg.querySelector("[data-sb]:enabled");
        if (low && !low.reportValidity()) return;
        const ap = val("#ap");
        const days = { day: [day], wd: [0, 1, 2, 3, 4], we: [5, 6], all: [0, 1, 2, 3, 4, 5, 6] }[ap] || [day];
        ok.disabled = true;
        msg.style.color = "#aaa";
        msg.textContent = t("saving");
        try {
          for (const d of days) {
            for (const n of [0, 1, 2]) {
              const e = ent(d, n);
              const f = feat(e);
              if (!e || !f) continue;
              const want = slots[n];
              const cur = this._slotVal(e);
              const temp = f & 2 ? Number(String(want.t || cur.t || 0).replace(",", ".")) : null;
              const z = want.z === "23:59" ? "24:00" : want.z;
              if (cur.a === want.a && cur.z === z && (temp === null || temp === cur.t)) continue; // unchanged
              const data = { entity_id: e, begin: `${want.a}:00`, end: `${want.z}:00` };
              if (temp !== null) data.temperature = temp;
              await hass.callService("eta_webservices", temp !== null ? "write_timeslot_plus_temperature" : "write_timeslot", data);
            }
            const e = setback(d);
            if (low && low.value !== "" && e && e.startsWith("number.") && Number(low.value) !== Number(this._hass.states[e].state)) {
              await hass.callService("number", "set_value", { entity_id: e, value: Number(low.value) });
            }
          }
          close();
        } catch (err) {
          ok.disabled = false;
          msg.style.color = "";
          msg.textContent = String(err && err.message ? err.message : err);
        }
      };
      dlg.addEventListener("click", (ev) => { if (ev.target === dlg) close(); });
      render();
    }

    async _call(el, entityId, service, offFirst = []) {
      el.classList.add("busy");
      const hass = this._hass;
      const dom = (e) => (e.startsWith("switch.") ? "switch" : "homeassistant");
      try {
        for (const e of offFirst) await hass.callService(dom(e), "turn_off", { entity_id: e });
        await hass.callService(dom(entityId), service, { entity_id: entityId });
      } finally {
        setTimeout(() => el.classList.remove("busy"), 1500);
      }
    }

    // up to two meaningful measurements of a block without known roles
    _autoValues(b) {
      const units = ["°C", "%", "bar", "kg"];
      return (b.entities || []).filter((e) => {
        const st = this._hass.states[e];
        if (!st || Number.isNaN(Number(st.state))) return false;
        return units.includes(st.attributes.unit_of_measurement) && !e.endsWith("_writable");
      }).sort((x, y) => units.indexOf(this._hass.states[x].attributes.unit_of_measurement)
        - units.indexOf(this._hass.states[y].attributes.unit_of_measurement)).slice(0, 2);
    }

    // probes of the changeover unit: its type ("4-fach"), else the highest probe that can be locked;
    // 0 for a store without a unit (or with none of these values selected)
    _probeCount(b) {
      const known = (n) => ([3, 4, 8].includes(n) ? n : 0);
      const type = this._valid(b.roles.probe_type) && /\d/.exec(this._hass.states[b.roles.probe_type].state);
      return known(type ? +type[0] : 0)
        || known(Math.max(0, ...Object.keys(b.roles).filter((r) => /^probe_lock_\d$/.test(r)).map((r) => +r.slice(-1))));
    }

    // picture of a store with suction probes in its current state, null for all other parts
    _probeSrc(g) {
      const m = PROBES.exec(g.file);
      if (!m) return null;
      const text = (role) => (this._valid(g.b.roles[role]) ? String(this._hass.states[g.b.roles[role]].state) : "");
      // only "Position 2" is an active probe, not "Vor 2" (moving) or "Spülposition 2" (rinsing)
      const at = /^pos\D*(\d)$/i.exec(text("probe"));
      const locked = Array.from({ length: +m[1] }, (_, i) => i + 1).filter((n) => PROBE_LOCKED.test(text(`probe_lock_${n}`)));
      return storeSrc(+m[1], at ? +at[1] : 0, locked, g.tall);
    }

    _roleLabel(type, role) {
      const row = (EDIT_ROLES[type] || []).find((r) => r[0] === role);
      return row ? roleText(this._lang(), type, row) : role;
    }

    // short note for a value that is not selected in the integration
    _hint(title) {
      const dlg = document.createElement("div");
      dlg.className = "dlg";
      dlg.innerHTML = `<div class="in"><h2>${esc(title)}</h2><div>${esc(this._t("hint_selected"))}</div>
        <div class="bt"><button class="no">OK</button></div></div>`;
      this.shadowRoot.appendChild(dlg);
      dlg.addEventListener("click", (ev) => { if (ev.target === dlg || ev.target.classList.contains("no")) dlg.remove(); });
    }

    _name(b) {
      if (b.label) return esc(b.label);
      let n = (b.name || "").split(">").pop().trim();
      const title = (this._topo.title || "").trim();
      if (title && n.toLowerCase().startsWith(title.toLowerCase() + " ")) n = n.slice(title.length + 1);
      return n.replace(/\[/g, "(").replace(/\]/g, ")") || this._t(b.object === "10281" ? "external_heat" : b.type);
    }

    // pellet hoses need room between store and boiler: move the store image left, then
    // shrink it; its values and name stay centred in the column
    _roomForHoses() {
      const si = this._geo.findIndex((g) => g.b.type === "silo");
      const st = this._geo[si];
      const bo = this._geo[si + 1];
      if (!st || !bo || bo.b.type !== "boiler" || NO_HOSE.test(bo.file)) return;
      let lack = HOSE_GAP - (bo.left - st.right);
      if (lack <= 0) return;
      const move = Math.min(lack, Math.max(0, st.left - 8));
      lack -= move;
      let k = 1;
      if (lack > 0) k = Math.max(0.6, 1 - lack / (st.right - st.left));
      const left = st.left - move;
      const w = st.w * k;
      const h = st.h * k;
      const x0 = left - st.bx[0] * w;
      const sink = (1 - st.bx[3]) * h;
      const y0 = FLOOR - h + sink;
      Object.assign(st, {
        w, h, x0, y0, sink, dx: x0 + w / 2 - st.cx, left, right: x0 + st.bx[2] * w, bodyRight: x0 + st.body[1] * w,
        top: y0 + st.bx[1] * h, bottom: y0 + st.bx[3] * h,
      });
    }

    _pipes() {
      const g = this._geo;
      const find = (t) => g.find((x) => x.b.type === t);
      const silo = find("silo") || find("chip_store");
      const boilers = g.filter((x) => x.b.type === "boiler");
      const buffers = g.filter((x) => x.b.type === "buffer");
      const boiler = boilers[0];
      const icons = this._config.icons || {};
      // solar charges the buffer like another heat source: own lines, flowing while its pump runs
      const heats = g.filter((x) => isHeat(x.b, icons) || (x.b.type === "solar" && buffers.length));
      const consumers = g.filter((x) => CONSUMERS.includes(x.b.type) && !heats.includes(x));
      const T = 9;
      const BEND = 5; // radius of the dash curve at pipe bends
      const ys = FLOOR - 300; // supply line height, above the consumers and their values
      const yr = ys + 34; // return runs close below the supply
      const segs = [];
      // one straight pipe piece; dir +1 = flow towards (x2,y2)
      const seg = (x1, y1, x2, y2, cls) => {
        const hz = y1 === y2;
        segs.push({ cls, hz, x1: Math.min(x1, x2), x2: Math.max(x1, x2), y1: Math.min(y1, y2), y2: Math.max(y1, y2) });
        const l = Math.min(x1, x2) - T / 2;
        const t = Math.min(y1, y2) - T / 2;
        const w = hz ? Math.abs(x2 - x1) + T : T;
        const h = hz ? T : Math.abs(y2 - y1) + T;
        return `<div class="p ${cls} ${hz ? "h" : "v"}" style="left:${l}px;top:${t}px;width:${w}px;height:${h}px"></div>`;
      };
      // dash: the path of the moving dashes, may reach a little into the pipe it branches off
      // phase: {start: g} or {end: g}, the position g on the trunk where the dashes start or end,
      // so the dash pattern runs on across joints instead of starting anew in every piece
      const line = (pts, cls, dash = pts, phase = null) => {
        let out = "";
        for (let i = 1; i < pts.length; i++) out += seg(pts[i - 1][0], pts[i - 1][1], pts[i][0], pts[i][1], cls);
        pts = dash;
        // dashes run along the whole line in flow direction, with a small curve at each bend
        let d = `M${pts[0][0]} ${pts[0][1]}`;
        let len = 0;
        for (let i = 1; i < pts.length; i++) {
          const [x, y] = pts[i];
          const [px, py] = pts[i - 1];
          len += Math.hypot(x - px, y - py);
          const next = pts[i + 1];
          if (!next) { d += `L${x} ${y}`; break; }
          const r = Math.min(BEND, Math.hypot(x - px, y - py) / 2, Math.hypot(next[0] - x, next[1] - y) / 2);
          const ux = Math.sign(x - px), uy = Math.sign(y - py);
          const vx = Math.sign(next[0] - x), vy = Math.sign(next[1] - y);
          if (ux !== vx || uy !== vy) len -= 0.38 * r; // the curve is a little shorter than the corner
          d += `L${x - ux * r} ${y - uy * r}Q${x} ${y} ${x + vx * r} ${y + vy * r}`;
        }
        const o = !phase ? 0 : "start" in phase ? phase.start : phase.end - len;
        const st = o ? ` style="--o:${(((o % 24) + 24) % 24).toFixed(1)}px"` : "";
        return `${out}<svg class="fl ${cls}"><path d="${d}"${st}/></svg>`;
      };
      const group = (key, inner) => `<div class="g" data-flow="${key}">${inner}</div>`;
      let s = "";
      this._hoseLeft = null;
      if (silo && boiler) {
        if (silo.b.type === "silo" && NO_HOSE.test(boiler.file)) {
          // log or wood chip boiler: no pellet suction
        } else if (silo.b.type === "silo") {
          // pellet suction system: suction hose (pellets to the boiler) and return air
          // hose (back to the store), side by side without crossing: the return hose
          // leaves the store higher, runs on the outer side and ends at the farther stub
          const D = 14; // distance between the two hoses
          const y0 = silo.top + (silo.bottom - silo.top) * 0.4;
          const st = STUBS[boiler.file];
          const f = FEED[boiler.file];
          let ends; // [x, y of the run towards the boiler, y where the hose ends]
          if (st) {
            // from above into the two stubs on the boiler roof
            const top = boiler.y0 + st[2] * boiler.h;
            ends = {
              suction: [boiler.x0 + st[0] * boiler.w, top - 10, top + 2],
              air: [boiler.x0 + st[1] * boiler.w, top - 10 - D, top + 2],
            };
          } else {
            // sideways into the boiler, at its hopper
            const xe = (f ? boiler.x0 + f[0] * boiler.w : boiler.left) + 3;
            const yb = f ? boiler.y0 + f[1] * boiler.h : boiler.top + (boiler.bottom - boiler.top) * 0.16;
            ends = { suction: [xe, yb + D / 2, null], air: [xe, yb - D / 2, null] };
          }
          // risers in the middle of the gap between store and boiler; the outer (air)
          // riser is left of the suction riser when going up, right when going down
          const xc = (silo.right + Math.min(boiler.left, ends.suction[0])) / 2;
          const up = ends.suction[1] < y0;
          const xs = xc + (up ? D / 2 : -D / 2);
          const xa = xc + (up ? -D / 2 : D / 2);
          const path = (x, ya, e) => {
            const pts = [[silo.right - 6, ya], [x, ya], [x, e[1]], [e[0], e[1]]];
            if (e[2] !== null) pts.push([e[0], e[2]]);
            return pts;
          };
          this._hoseLeft = Math.min(xs, xa) - T / 2;
          const suction = path(xs, y0 + D / 2, ends.suction);
          const air = path(xa, y0 - D / 2, ends.air).reverse(); // flows back to the store
          s += group(silo.b.id, line(suction, "pe") + line(air, "air"));
        } else {
          // wood chip discharge auger at floor level
          const y = Math.min(silo.bottom, boiler.bottom) - 34;
          s += group(silo.b.id, `<div class="band" style="left:${silo.right - 10}px;top:${y}px;width:${boiler.left - silo.right + 20}px"><i></i></div>`);
        }
      }
      // producers at device height: boiler 1 -> boiler 2 -> buffer 1 -> buffer 2 carry flow when a
      // boiler runs; other heat sources charge the buffer in parallel on their own lines
      const chain = [...boilers, ...heats, ...buffers].sort((p, q) => p.cx - q.cx);
      const ysb = FLOOR - 190;
      const allBoilers = [...boilers, ...heats].map((x) => x.b.id).join(",");
      // lines start and end a little inside the devices (hidden behind the images), so they
      // never stop short of a soft image edge
      const pair = (a, b, y, key) => group(key,
        line([[a.bodyRight - 10, y], [b.left + 10, y]], "vl") +
        line([[b.left + 10, y + 34], [a.bodyRight - 10, y + 34]], "rl"));
      // boilers and buffers in a row; boilers pass behind a heat source straight to the buffer
      const main = chain.filter((x) => !heats.includes(x));
      const boilerKey = boilers.map((x) => x.b.id).join(",");
      // both lines of a pair must lie inside both devices (a small boiler in a narrow column sits low)
      const fits = (a, b) => [Math.max(a.top, b.top) + 14, Math.min(a.bottom, b.bottom) - 48];
      const cross = {}; // height of the boiler lines passing behind each heat source
      const mains = []; // drawn after the heat sources, which may share them
      for (let i = 1; i < main.length; i++) {
        const a = main[i - 1];
        const b = main[i];
        const key = a.b.type === "boiler" && b.b.type === "boiler" ? a.b.id : boilerKey;
        const [lo, hi] = fits(a, b);
        let y = Math.min(Math.max(ysb, lo), hi);
        // the supply line stays visible just above a heat source that reaches up to it
        // (the return passes behind)
        const between = heats.filter((h) => h.cx > a.cx && h.cx < b.cx);
        const low = Math.min(...between.map((h) => h.top - 10));
        if (between.length && low >= lo && low < y) y = low;
        const m = { a, b, y, key };
        between.forEach((h) => { cross[h.b.id] = m; });
        mains.push(m);
      }
      // each heat source has its own lines, lower down, into the next part on its right
      // (heat pump: out of the outdoor unit); with nothing on its right it joins from the left.
      // Several heat sources feeding the same part get their lines one above the other.
      const used = [];
      [...heats].sort((p, q) => q.cx - p.cx).forEach((h) => {
        const next = main.find((x) => x.cx > h.cx);
        const prev = [...main].reverse().find((x) => x.cx < h.cx);
        const other = next || prev;
        if (!other) return;
        const [lo0, hi] = fits(h, other);
        const behind = cross[h.b.id];
        const lo = Math.max(lo0, behind ? behind.y + 58 : -Infinity);
        const want = Math.min(Math.max(h.y0 + (HEAT_PIPE_Y[h.file] || 0.6) * h.h, lo), hi);
        const free = (y) => y >= lo - 0.5 && y <= hi + 0.5 && used.every((u) => u.to !== other || Math.abs(u.y - y) >= 68);
        const y = [0, 68, -68, 136, -136].map((d) => want + d).find(free);
        if (y === undefined) {
          // no room for another pair (narrow columns): join the heat source next to it
          const near = heats.filter((x) => x !== h && (next ? x.cx > h.cx : x.cx < h.cx))
            .sort((p, q) => Math.abs(p.cx - h.cx) - Math.abs(q.cx - h.cx))[0];
          if (near) {
            const yy = used.find((u) => u.h === near)?.y ?? want;
            s += next ? pair(h, near, yy, h.b.id) : pair(near, h, yy, allBoilers);
            used.push({ h, to: near, y: yy });
          } else if (behind) {
            // tiny devices: the boiler line behind it carries its heat too
            behind.key = [behind.key, h.b.id].filter(Boolean).join(",");
          } else {
            s += next ? pair(h, next, want, h.b.id) : pair(prev, h, want, allBoilers);
          }
          return;
        }
        used.push({ h, to: other, y });
        s += next ? pair(h, next, y, h.b.id) : pair(prev, h, y, allBoilers);
      });
      mains.forEach((m) => { if (m.key) s += pair(m.a, m.b, m.y, m.key); });
      const src = buffers[buffers.length - 1] || chain[chain.length - 1];
      if (src) {
        // supply line above the producer (boiler without buffer): both lines drop
        // straight into its top (the image hides the rest), so none starts in the air
        const air = src.top > ys - 4;
        // risers come out of the tank body (not out of a tap beside it)
        const xR = src.bodyRight - 44;
        const xB = src.bodyRight - 20;
        const yIn = src.top + (src.bottom - src.top) * 0.2;
        const head = air ? [[xR, yIn], [xR, ys]] : [[src.bodyRight, ys]];
        const tail = air ? [[xB, yr], [xB, yIn]] : [[src.bodyRight, yr]];
        // each consumer: own riser and connection; the shared trunk lines along ys / yr
        // are drawn once, piece by piece, so no two pipes lie on top of each other
        const legs = consumers.map((c) => {
          const a = c.anchors;
          const inX = a ? c.x0 + a.in[0] * c.w : c.left;
          const inY = a ? c.y0 + a.in[1] * c.h : c.top + (c.bottom - c.top) * 0.3;
          const out = a && a.out;
          const outX = out ? c.x0 + out[0] * c.w : c.left;
          const outY = out ? c.y0 + out[1] * c.h : c.top + (c.bottom - c.top) * 0.8;
          // the riser of the upper connection sits closer to the icon
          const returnAbove = out && out[2] === "h" && outY < inY;
          let xv = returnAbove ? inX - 64 : inX - 30; // supply riser
          let xr = returnAbove ? inX - 30 : xv - 34; // return riser
          // a consumer right next to the producer: keep both risers clear of its edge
          const minX = src.right + 24;
          if (Math.min(xv, xr) < minX) {
            const gap = Math.max(12, Math.min(34, inX - 8 - minX));
            if (returnAbove) { xv = minX; xr = Math.max(minX + gap, Math.min(xr, inX - 8)); } else { xr = minX; xv = minX + gap; }
          }
          let rl;
          if (out && out[2] === "u") {
            xr = outX;
            rl = [[outX, outY], [outX, yr]];
          } else if (out && out[2] === "v") {
            rl = [[outX, outY], [outX, outY + 10], [xr, outY + 10], [xr, yr]];
          } else {
            rl = [[outX, outY], [xr, outY], [xr, yr]];
          }
          return { id: c.b.id, xv, xr, vl: [[xv, ys], [xv, inY], [inX, inY]], rl };
        });
        const ids = (xs) => xs.map((l) => l.id).join(",");
        const all = ids(legs);
        if (legs.length) {
          if (head.length > 1) s += group(all, line(head, "vl", head, { end: head[head.length - 1][0] }));
          if (tail.length > 1) s += group(all, line(tail, "rl", tail, { start: -tail[0][0] }));
        }
        // supply trunk: from the producer to each riser; a piece carries flow when a consumer behind it runs
        const bySup = [...legs].sort((p, q) => p.xv - q.xv);
        const lastV = Math.max(...legs.map((l) => l.xv));
        const lastR = Math.max(...legs.map((l) => l.xr));
        let x = head[head.length - 1][0];
        bySup.forEach((l, i) => {
          // the last piece ends in a bend: its dashes stop short and the riser's curve takes over
          const endV = l.xv === lastV ? l.xv - BEND : l.xv;
          if (l.xv > x) s += group(ids(bySup.slice(i)), line([[x, ys], [l.xv, ys]], "vl", [[x, ys], [endV, ys]], { start: x }));
          x = Math.max(x, l.xv);
        });
        const byRet = [...legs].sort((p, q) => p.xr - q.xr);
        x = tail[0][0];
        byRet.forEach((l, i) => {
          const startR = l.xr === lastR ? l.xr - BEND : l.xr;
          if (l.xr > x) s += group(ids(byRet.slice(i)), line([[l.xr, yr], [x, yr]], "rl", [[startR, yr], [x, yr]], { start: -startR }));
          x = Math.max(x, l.xr);
        });
        // branch dashes curve out of / into the trunk instead of starting on it
        const x0 = head[head.length - 1][0];
        const x1 = tail[0][0];
        legs.forEach((l) => {
          const vl = [[l.xv + (l.xv >= x0 ? -BEND : BEND), ys], ...l.vl];
          const rl = [...l.rl, [l.xr + (l.xr >= x1 ? -BEND : BEND), yr]];
          s += group(l.id, line(l.vl, "vl", vl, { start: vl[0][0] }) + line(l.rl, "rl", rl, { end: -rl[rl.length - 1][0] }));
        });
      }
      // supply crossing a return pipe: the supply runs on top, the return gets a gap (bridge)
      const vl = segs.filter((x) => x.cls === "vl");
      const rl = segs.filter((x) => x.cls === "rl");
      const seen = new Set();
      for (const a of vl) {
        for (const b of rl) {
          if (a.hz === b.hz) continue;
          const v = a.hz ? b : a;
          const h = a.hz ? a : b;
          const x = v.x1;
          const y = h.y1;
          if (x <= h.x1 + T || x >= h.x2 - T || y <= v.y1 + T || y >= v.y2 - T) continue;
          const key = `${Math.round(x)},${Math.round(y)}`;
          if (seen.has(key)) continue;
          seen.add(key);
          const along = T + 10;
          const across = T + 2;
          const [w, hh] = h === b ? [along, across] : [across, along];
          s += `<div class="gap" style="left:${x - w / 2}px;top:${y - hh / 2}px;width:${w}px;height:${hh}px"></div>`;
        }
      }
      return s;
    }

    _fit() {
      const box = this.shadowRoot && this.shadowRoot.querySelector(".box");
      const cv = this.shadowRoot && this.shadowRoot.querySelector(".cv");
      if (!box || !cv) return;
      // turned the phone, or resized the window: the other layout
      if (this._built && this._phone !== this._isPhone()) { this._build(); return; }
      if (this._phone) {
        // tablet: two tiles side by side, charts with the full level of detail
        const wide = box.clientWidth ? box.clientWidth >= PHONE_W : !!this._wide;
        const changed = this._small !== !wide;
        this._wide = wide;
        this._small = !wide;
        this._ch = H;
        box.parentElement.classList.toggle("wide", wide);
        if (changed && this._tab === "stats" && this._stats && this._renderStats) this._renderStats(cv.querySelector(".pg.stats .stw"));
        return;
      }
      this._small = false;
      const sw = box.clientWidth / W;
      if (!sw) { requestAnimationFrame(() => this._fit()); return; }
      // never taller than the visible area below the card top (panel / full screen view),
      // minus the bottom margin and the card's bottom border
      const top = Math.max(0, box.getBoundingClientRect().top + window.scrollY);
      const avail = window.innerHeight - Math.min(top, window.innerHeight / 2) - 14;
      // sidebar panel: the canvas takes the shape of the window (taller screens get
      // more room); the plant stays centred, the other tabs grow downwards
      const h = this._fill && avail > 200 ? Math.round(Math.min(1150, Math.max(H, avail / sw))) : H;
      const grew = h !== (this._ch || H);
      this._ch = h;
      cv.style.height = `${h}px`;
      const plant = cv.querySelector(".pg.plant");
      if (plant) plant.style.transform = h > H ? `translateY(${(h - H) / 2}px)` : "";
      const s = avail > 200 ? Math.min(sw, avail / h) : sw;
      cv.style.transform = `scale(${s})`;
      cv.style.left = `${(box.clientWidth - W * s) / 2}px`;
      box.style.height = `${h * s}px`;
      if (grew && this._tab === "stats" && this._stats && this._renderStats) this._renderStats(cv.querySelector(".pg.stats .stw"));
      if (grew && this._snow) this._snowSync();
    }

    _fmt(entityId) {
      const st = this._hass.states[entityId];
      if (!st) return null;
      const unit = st.attributes.unit_of_measurement || "";
      let v = st.state;
      if (v === "on" || v === "off") return this._t(v);
      const num = Number(v);
      if (v !== "" && !Number.isNaN(num)) {
        const digits = unit === "bar" || unit === "m³/h" ? 2 : unit === "l/min" || unit === "kW" ? 1 : 0;
        v = num.toLocaleString(this._hass.locale ? this._hass.locale.language : undefined, {
          maximumFractionDigits: digits, minimumFractionDigits: digits,
        });
      }
      // forecasts in days: "≈ 41 Tage"
      if (unit === "d") return `≈ ${v}<u> ${this._t("d_unit")}</u>`;
      return `${v}<u>${unit}</u>`;
    }

    // "leeren in ca. 3 Wochen" from a number of days
    _when(days) {
      if (days <= 0) return this._t("empty_now");
      if (days < 14) return this._t("in_days")(Math.round(days));
      if (days < 60) return this._t("in_weeks")(Math.round(days / 7));
      return this._t("in_months")(Math.round(days / 30));
    }

    // switch position on the card: a pending click wins until the poll confirms it
    _shownOn(sw) {
      const on = this._isOn(sw);
      const p = this._swPending && this._swPending[sw];
      if (p && (Date.now() > p.until || p.on === on)) delete this._swPending[sw];
      return this._swPending && this._swPending[sw] ? this._swPending[sw].on : on;
    }

    _modeOn(el) {
      return this._isOn(el.dataset.md) || (el.dataset.also ? this._isOn(el.dataset.also) : false);
    }

    _isOn(entityId) {
      const st = this._hass.states[entityId];
      if (!st) return false;
      const num = Number(st.state);
      if (!Number.isNaN(num)) return num > 0;
      return ON.includes(String(st.state).toLowerCase());
    }

    _isIdle(entityId) {
      const st = this._hass.states[entityId];
      if (!st) return true;
      const v = String(st.state).toLowerCase();
      // ETA texts like "Aus Heizgrenze [Absenken]" or "Bereit" count as idle
      // solar waiting for sun: "Kollektortemperatur zu niedrig"
      return IDLE.some((w) => v === w || v.startsWith(`${w} `)) || COLLECTOR_COLD.test(v);
    }

    // the store's values must not cover the pellet hoses: move them left as far as
    // needed, but not past the left edge of the card
    _valsOffHoses() {
      const vals = !this._phone && this._hoseLeft && this.shadowRoot.querySelector(".blk.t-silo .vals");
      const cv = this.shadowRoot.querySelector(".cv");
      if (!vals || !cv) return;
      vals.style.transform = "";
      const c = cv.getBoundingClientRect();
      const k = c.width / W;
      if (!k) return;
      const r = vals.getBoundingClientRect();
      const left = (r.left - c.left) / k;
      const over = (r.right - c.left) / k - (this._hoseLeft - 10);
      const shift = Math.max(0, Math.min(over, left - 8));
      if (shift > 0) vals.style.transform = `translateX(${-shift}px)`;
    }

    // winter effect: snow on the plant page; on unless switched off (card setting snow: "off")
    _snowSync() {
      const on = this._config.snow !== "off" && !this._phone;
      const host = this.shadowRoot && this.shadowRoot.querySelector(".pg.plant");
      if (host) host.classList.toggle("winter", on);
      if (!on || !host) {
        if (this._snow) { this._snow.destroy(); this._snow = null; }
        return;
      }
      snowMod = snowMod || import(SNOW_SRC);
      snowMod.then((mod) => {
        if (!this._snow || this._snow.host !== host) {
          if (this._snow) this._snow.destroy();
          this._snow = new mod.Snow(host);
        }
        const imgs = [...host.querySelectorAll(".blk .icon img")];
        // wait for the pictures: snow needs their outline
        if (imgs.some((img) => !img.complete || !img.naturalWidth)) {
          imgs.forEach((img) => { if (!img.complete) img.addEventListener("load", () => this._snowSync(), { once: true }); });
          return;
        }
        const box = host.getBoundingClientRect();
        const s = box.width / (host.offsetWidth || W) || 1;
        const parts = imgs.map((img) => {
          const r = img.getBoundingClientRect();
          const blk = img.closest(".blk");
          const id = blk.dataset.b;
          // the store and the pool keep no snow on their open top (looks odd); the floor around them does
          const bare = ["t-silo", "t-chip_store", "t-pool"].some((c) => blk.classList.contains(c));
          return { key: id, img, x: (r.left - box.left) / s, y: (r.top - box.top) / s, w: r.width / s, h: r.height / s, bare };
        });
        this._snow.setScale(s);
        // sidebar: the page sits lower in a taller canvas, the snow also falls above it
        this._snow.setScene(parts, FLOOR, host.offsetWidth || W, host.offsetHeight || H, ((this._ch || H) - H) / 2);
        // snowfall from the outside temperature: denser when colder
        const st = this._hass.states[(this._topo.plant || {}).outside];
        const t = st ? Number(st.state) : NaN;
        const cold = Number.isFinite(t) ? Math.min(1, Math.max(0, (3 - t) / 10)) : 0.5;
        this._snow.setWeather(Math.max(0.7, cold), 12);
        if ((this._tab || "plant") === "plant" && this.isConnected) this._snow.start();
        else this._snow.stop();
      }).catch(() => {});
    }

    _update() {
      const root = this.shadowRoot;
      if (!root || !this._topo) return;
      this._snowSync();
      let resized = false;
      root.querySelectorAll("[data-e]").forEach((el) => {
        // no value (e.g. flow temperature while the circuit is off, forecast without history): hide the box
        const st = this._hass.states[el.dataset.e];
        const na = !st || ["unknown", "unavailable", "", "---", "xxx"].includes(String(st.state));
        if (el._na !== na) { el.classList.toggle("na", na); el._na = na; resized = true; }
        const v = this._fmt(el.dataset.e);
        const html = v === null ? "–" : v;
        if (el._v !== html) { el.innerHTML = html; el._v = html; resized = true; }
      });
      if (resized) this._valsOffHoses();
      // ash box: bar colour from 80 % (soon) and 100 % (ETA asks to empty it)
      root.querySelectorAll("[data-ash]").forEach((el) => {
        const st = this._hass.states[el.dataset.ash];
        const v = st ? Number(st.state) : NaN;
        const ok = !Number.isNaN(v);
        el.classList.toggle("warn", ok && v >= 80 && v < 100);
        el.classList.toggle("full", ok && v >= 100);
        el.querySelector("i").style.width = `${ok ? Math.min(Math.max(v, 0), 100) : 0}%`;
        const pc = el.querySelector(".pc");
        if (pc) pc.textContent = ok ? `${Math.round(v)} %` : "–";
        const tx = el.querySelector(".tx");
        if (tx) {
          const days = this._hass.states[(this._topo.plant || {}).ash_days];
          const d = days ? Number(days.state) : NaN;
          tx.querySelector("b").textContent = `${this._t("ash")} ${ok ? Math.round(v) : "–"} %`;
          tx.querySelector("span").textContent = ok && v >= 100 ? this._t("empty_now") : Number.isNaN(d) ? "" : this._when(d);
          const m = this._hass.states[(this._topo.plant || {}).method];
          const fc = el.querySelector(".fc");
          const label = m && !Number.isNaN(d) ? this._t(`fc_${m.state}`) : "";
          if (fc) fc.textContent = label.startsWith("fc_") ? "" : label;
        }
      });
      // pellet hopper: kg against the highest value of the last 48 h (see HOPPER_HOURS)
      root.querySelectorAll("[data-hop]").forEach((el) => {
        const st = this._hass.states[el.dataset.hop];
        const v = st ? Number(st.state) : NaN;
        const ok = !Number.isNaN(v);
        const learned = this._hopperFull(el.dataset.hop);
        const full = Math.max(learned || HOPPER_KG, ok ? v : 0);
        const pct = ok && full > 0 ? Math.min(Math.max(v / full, 0), 1) * 100 : 0;
        el.querySelector("i").style.width = `${pct}%`;
        const kg = ok ? `${Math.round(v)} kg` : "–";
        const pc = el.querySelector(".pc");
        if (pc) pc.textContent = ok ? `${Math.round(pct)} %` : "–";
        const tx = el.querySelector(".tx");
        if (tx) {
          tx.querySelector("b").textContent = `${this._t("hopper")} ${kg}`;
          tx.querySelector("span").textContent = ok ? `${Math.round(pct)} %` : "";
        }
      });
      root.querySelectorAll("[data-chip]").forEach((el) => {
        const id = el.dataset.chip;
        const st = this._hass.states[id];
        // ETA status texts like "Ein [Heizen]" -> "Ein Heizen"; SH-TWIN: "Pellets: …" / "Holz: …"
        const raw = st ? String(st.state).replace(/[[\]]/g, " ").replace(/\s+/g, " ").trim() : "–";
        const txt = el.dataset.pre ? `${el.dataset.pre}: ${raw}` : raw;
        if (el.textContent !== txt) el.textContent = txt;
        el.classList.toggle("idle", this._isIdle(id));
      });
      root.querySelectorAll(".tg").forEach((el) => {
        const on = this._shownOn(el.dataset.sw);
        if (el._on !== on) { el.classList.toggle("on", on); el._on = on; }
      });
      root.querySelectorAll(".ld").forEach((el) => {
        const on = this._shownOn(el.dataset.ld);
        if (el._on !== on) { el.classList.toggle("act", on); el._on = on; }
        // "Zeitprogramm eingestellt" / "Laden wegen Zeitprogramm", in the language of the terminal
        const st = el.dataset.st && this._hass.states[el.dataset.st];
        el.classList.toggle("tp", !!st && /zeitprog|time|temporal|horaire/i.test(String(st.state)));
      });
      // why a buffer is charged: by hand or by its time program
      root.querySelectorAll(".why").forEach((el) => {
        const st = this._hass.states[el.dataset.why];
        const txt = this._shownOn(el.dataset.of) && this._isOn(el.dataset.of) && this._valid(el.dataset.why) ? String(st.state) : "";
        if (el.textContent !== txt) el.textContent = txt;
      });
      root.querySelectorAll(".modes:not(.ldr)").forEach((row) => {
        const key = row.closest(".tile").dataset.tile;
        const btns = [...row.querySelectorAll(".md")];
        // one mode lights up: heat / setback override the time program, which ETA keeps "on" meanwhile
        const cur = (btns.find((el) => this._modeOn(el)) || {}).dataset;
        const p = this._pending && this._pending[key];
        // after a click the chosen key shows until the next poll confirms it (or times out)
        if (p && (Date.now() > p.until || (cur && cur.md === p.md))) delete this._pending[key];
        const show = (this._pending && this._pending[key] && this._pending[key].md) || (cur && cur.md);
        btns.forEach((el) => {
          const on = el.dataset.md === show;
          if (el._on !== on) { el.classList.toggle("act", on); el._on = on; }
        });
      });
      root.querySelectorAll(".sh").forEach((el) => {
        const v = this._shiftValue(el.dataset.sh);
        const pos = String(((v === null ? 0 : v) + 100) / 200);
        const mk = el.querySelector(".mk");
        if (mk.style.getPropertyValue("--f") !== pos) mk.style.setProperty("--f", pos);
        // a tick lights up only while the slider stands exactly on it
        el.querySelectorAll(".tk i").forEach((t) => t.classList.toggle("on", v !== null && +t.dataset.v === v));
        const lang = this._lang();
        const k = v === null ? null : v * SHIFT_K_PER_PCT;
        const sign = (x) => (x > 0 ? "+" : x < 0 ? "−" : "");
        const pct = v === null ? "" : `${sign(v)}${Math.abs(v)} %`;
        const deg = v === null ? "–" : `${sign(k)}${Math.abs(k).toLocaleString(lang, { maximumFractionDigits: 1 })} °C`;
        const b = el.querySelector(".info b");
        if (b.textContent !== deg) b.textContent = deg;
        const d = el.querySelector(".info i");
        if (d.textContent !== pct) d.textContent = pct;
        el.querySelectorAll("button").forEach((btn) => {
          btn.disabled = v === null || (+btn.dataset.d < 0 ? v <= -100 : v >= 100);
        });
      });
      const now = new Date();
      const day = (now.getDay() + 6) % 7;
      root.querySelectorAll(".ts").forEach((el) => {
        const b = this._blocks.find((x) => x.id === el.dataset.ts);
        if (!b) return;
        const pos = ((now.getHours() * 60 + now.getMinutes()) / 1440) * 100;
        const slots = [0, 1, 2].map((n) => b.roles[`slot_${day}_${n}`]).filter((e) => this._slot(e))
          .map((e) => [...this._slot(e), this._slotVal(e).t]).sort((x, y) => x[0] - y[0]);
        const sb = b.roles[`setback_${day}`];
        const low = sb && this._valid(sb) ? Number(this._hass.states[sb].state) : null;
        const part = (cls, a, z, v) => {
          // number in the middle, or in the longer half if the line of the current time would cross it
          const at = pos * 14.4;
          let mid = (a + z) / 2;
          if (Math.abs(mid - at) < 100) mid = mid >= at ? (Math.max(a, at) + z) / 2 : (a + Math.min(z, at)) / 2;
          return `<div class="${cls}" style="left:${a / 14.4}%;width:${(z - a) / 14.4}%">${
            v ? `<b style="left:${((mid - a) / (z - a) * 100).toFixed(1)}%">${v.toLocaleString(this._lang(), { maximumFractionDigits: 1 })}°</b>` : ""}</div>`;
        };
        // setback temperature in the gaps between the slots
        let end = 0;
        const gaps = low ? [...slots, [1440, 1440]].map(([a, z]) => {
          const gap = a > end ? part("lo", end, a, low) : "";
          end = Math.max(end, z);
          return gap;
        }) : [];
        const html = gaps.join("") + slots.map((x) => part("w", ...x)).join("")
          + `<div class="now" style="left:${pos.toFixed(1)}%"></div>`;
        const bar = el.querySelector(".bar");
        if (bar._v !== html) { bar.innerHTML = html; bar._v = html; }
      });
      const out = this._topo.plant && this._topo.plant.outside;
      const o = root.getElementById("outside");
      const outOk = out && this._hass.states[out] && !Number.isNaN(Number(this._hass.states[out].state));
      if (o) o.innerHTML = outOk ? `${this._t("outside")} <b>${this._fmt(out).replace(/<\/?u>/g, " ")}</b>` : "";
      // flows
      const active = (b) => {
        if (!b) return false;
        if (b.partner && active(b.partner)) return true;
        // a value picked by hand in the settings decides first: pump, else status
        const picked = b.picked || [];
        if (picked.includes("pump")) return this._isOn(b.roles.pump);
        if (picked.includes("status")) return !this._isIdle(b.roles.status);
        if (b.roles.pump) return this._isOn(b.roles.pump);
        if (b.roles.auger && this._isOn(b.roles.auger)) return true;
        if (b.roles.discharge && this._isOn(b.roles.discharge)) return true;
        if (b.roles.auger) return b.roles.status ? !this._isIdle(b.roles.status) : false;
        return b.roles.status ? !this._isIdle(b.roles.status) : false;
      };
      root.querySelectorAll("[data-flow]").forEach((el) => {
        const on = el.dataset.flow.split(",").some((key) => active(this._blocks.find((x) => x.id === key)));
        if (el._on !== on) { el.classList.toggle("on", on); el.classList.toggle("off", !on); el._on = on; }
      });
      root.querySelectorAll("img[data-ep]").forEach((img) => {
        const ic = SIDE_ICONS[img.dataset.side] || SIDE_ICONS.particle_separator;
        const pw = img.dataset.pw && this._hass.states[img.dataset.pw];
        const on = pw && this._valid(img.dataset.pw) ? Number(pw.state) > 0
          : img.dataset.on ? this._isOn(img.dataset.on)
            : !!img.dataset.ep && !this._isIdle(img.dataset.ep);
        const file = on ? ic.on : ic.off;
        if (!img.src.includes(file)) img.src = iconSrc(file);
      });
      // other heat sources: flame / coloured fan only while running, same test as their lines
      root.querySelectorAll("img[data-onoff]").forEach((img) => {
        const on = img.dataset.onoff;
        const host = img.closest(".blk, [data-tile]");
        const b = this._blocks.find((x) => x.id === (host.dataset.b || host.dataset.tile));
        const file = active(b) ? on : on.replace(/_ein\.webp$/, "_aus.webp");
        if (!img.src.includes(file)) img.src = iconSrc(file);
      });
      // suction probes: active and locked ones
      root.querySelectorAll("img[data-type=silo]").forEach((img) => {
        const g = this._geo.find((x) => x.b.id === img.closest(".blk").dataset.b);
        const src = g && this._probeSrc(g);
        if (src && img.getAttribute("src") !== src) img.src = src;
      });
      // radiator / underfloor heating: the "off" picture while the circuit does not run
      root.querySelectorAll("img[data-type=heating_circuit]").forEach((img) => {
        const b = this._blocks.find((x) => x.id === img.closest(".blk").dataset.b);
        const shown = img.dataset.file || ICONS.heating_circuit[0];
        if (!HK_OFF.test(shown)) return;
        // same rule as the lines: a hand-picked value first, else the pump
        const off = b && (b.roles.pump || (b.picked || []).length) && !active(b);
        const file = off ? shown.replace(/_ein\.webp$/, "_aus.webp") : shown;
        const src = iconSrc(file);
        if (!img.src.includes(file)) img.src = src;
      });
    }
  }

  // Target of the "report plant" button.
  const REPORT_REPO = "meinETA/homeassistant-eta";

  // texts of the card settings
  const EDIT_TEXTS = {
    de: {
      settings: "Einstellungen", entities: "Entitäten", reset_all: "Alles zurücksetzen", cancel: "Abbrechen", save: "Speichern",
      users: "Benutzerverwaltung", user: "Benutzer", all_users: "Alle Benutzer", reset_user: "Standard wiederherstellen",
      users_info: "Anlage ist immer sichtbar. Die Auswahl gilt für das Dashboard und die Seitenleiste. Sie ändert keine Home Assistant-Berechtigungen.",
      users_loading: "Benutzer werden geladen …", users_error: "Benutzer konnten nicht geladen werden.",
      users_changed: "Die Benutzer oder die Einstellungen haben sich geändert. Lade die Liste neu und prüfe die Auswahl.",
      users_save_error: "Die Auswahl konnte nicht gespeichert werden.", reload: "Neu laden",
      settings_loading: "Anlageneinstellungen werden geladen …",
      settings_error: "Anlageneinstellungen konnten nicht geladen werden.", retry: "Erneut versuchen",
      order: "Reihenfolge", order_text: "Reihenfolge der Anlagenteile von links nach rechts, z. B. wie am ETA-Terminal.", up: "nach links", down: "nach rechts", order_reset: "Automatisch",
      auto: "Automatisch", plant: "Anlage", language: "Sprache", lang_auto: "Automatisch (HA)", title: "Name der Anlage", snow: "Winter-Theme",
      store: "Lager", no_icons: "Keine Anlagenteile mit Icon-Auswahl erkannt.", loading: "Anlage wird geladen …",
      report: "Anlage melden",
      report_text: "Wird deine Anlage nicht richtig dargestellt? Drücke zuerst „Anlagendaten hochladen“ am ETA-Gerät: Die Anlagendaten gehen verschlüsselt an die Entwickler der Integration. „GitHub-Issue öffnen“ öffnet dann ein Formular, in dem deine Instanz-UUID schon eingetragen ist. Das Issue ist öffentlich sichtbar: achte auf dem Screenshot auf persönliche Namen.",
      open_issue: "GitHub-Issue öffnen",
    },
    en: {
      settings: "Settings", entities: "Entities", reset_all: "Reset everything", cancel: "Cancel", save: "Save",
      users: "User management", user: "User", all_users: "All users", reset_user: "Restore defaults",
      users_info: "Everyone sees Plant. These choices apply to the dashboard and sidebar and only affect tab visibility. Home Assistant permissions stay the same.",
      users_loading: "Loading users …", users_error: "Could not load users.",
      users_changed: "Accounts or tab settings changed. Reload the list and review the selections.",
      users_save_error: "Could not save the selections.", reload: "Reload",
      settings_loading: "Loading plant settings …",
      settings_error: "Could not load plant settings.", retry: "Retry",
      order: "Order", order_text: "Order of the plant parts from left to right, e.g. as on the ETA terminal.", up: "move left", down: "move right", order_reset: "Automatic",
      auto: "Automatic", plant: "Plant", language: "Language", lang_auto: "Automatic (HA)", title: "Plant name", snow: "Winter theme",
      store: "Store", no_icons: "No plant parts with an icon choice detected.", loading: "Loading plant …",
      report: "Report plant",
      report_text: "Is your plant not shown correctly? First press \u201cUpload Plant Data\u201d on the ETA device: the plant data goes encrypted to the developers of the integration. \u201cOpen GitHub issue\u201d then opens a form with your instance UUID filled in. The issue is public: check the screenshot for personal names.",
      open_issue: "Open GitHub issue",
    },
    it: {
      settings: "Impostazioni", entities: "Entità", reset_all: "Ripristina tutto", cancel: "Annulla", save: "Salva",
      users: "Gestione utenti", user: "Utente", all_users: "Tutti gli utenti", reset_user: "Ripristina predefiniti",
      users_info: "Impianto è sempre visibile. La selezione vale per la plancia e la barra laterale. I permessi di Home Assistant restano invariati.",
      users_loading: "Caricamento utenti …", users_error: "Impossibile caricare gli utenti.",
      users_changed: "Gli utenti o le impostazioni sono cambiati. Ricarica l’elenco e verifica le selezioni.",
      users_save_error: "Impossibile salvare le selezioni.", reload: "Ricarica",
      settings_loading: "Caricamento delle impostazioni dell’impianto …",
      settings_error: "Impossibile caricare le impostazioni dell’impianto.", retry: "Riprova",
      order: "Ordine", order_text: "Ordine dei componenti da sinistra a destra, ad es. come sul terminale ETA.", up: "sposta a sinistra", down: "sposta a destra", order_reset: "Automatico",
      auto: "Automatico", plant: "Impianto", language: "Lingua", lang_auto: "Automatica (HA)", title: "Nome impianto", snow: "Tema invernale",
      store: "Deposito", no_icons: "Nessun componente con selezione icona rilevato.", loading: "Caricamento impianto …",
      report: "Segnala impianto",
      report_text: "Il tuo impianto non viene visualizzato correttamente? Premi prima «Carica dati impianto» sul dispositivo ETA: i dati dell'impianto vengono inviati in forma cifrata agli sviluppatori dell'integrazione. «Apri segnalazione GitHub» apre poi un modulo con il tuo UUID istanza già inserito. La segnalazione è pubblica: controlla che lo screenshot non contenga nomi personali.",
      open_issue: "Apri segnalazione GitHub",
    },
  };
  // English names for the icon choices (ETA model names stay)
  const ICON_EN = {
    "Pelletslager": "Pellet store", "Saugsystem 3-fach": "Suction system 3-way", "Saugsystem 4-fach": "Suction system 4-way",
    "Saugsystem 8-fach": "Suction system 8-way", "Hackgut Rührwerk": "Wood chip agitator", "Hackgut Schnecke": "Wood chip auger",
    "Rührer": "Agitator", "Pendelschnecke": "Swinging auger", "Pendelschnecke 2-fach": "Swinging auger 2-way",
    "Schubboden": "Sliding floor", "Schubboden 2-fach": "Sliding floor 2-way", "Schubboden 3-fach": "Sliding floor 3-way",
    "PU / PC grau": "PU / PC grey", "ePE (gelb)": "ePE (yellow)", "ePE (Einblick)": "ePE (inside view)", "ePE BW (weiß)": "ePE BW (white)",
    "SH alt": "SH old", "SH-TWIN alt": "SH-TWIN old", "HACK VR (gelb)": "HACK VR (yellow)", "HACK VR (grau)": "HACK VR (grey)",
    "Puffer": "Buffer", "Puffer mit Wendel": "Buffer with coil", "Kombispeicher": "Combi tank", "Heizkörper": "Radiator",
    "Fußbodenheizung": "Underfloor heating", "Frischwassermodul": "Fresh water module", "FWM Brauchwasser": "FWM domestic water",
    "Modul": "Module", "Wärmepumpe": "Heat pump", "Öl-/Gasbrenner": "Oil / gas burner", "Biomasse": "Biomass",
  };
  // Italian names for the icon choices
  const ICON_IT = {
    "Pelletslager": "Deposito pellet", "Saugsystem 3-fach": "Sistema aspirazione 3 vie", "Saugsystem 4-fach": "Sistema aspirazione 4 vie",
    "Saugsystem 8-fach": "Sistema aspirazione 8 vie", "Hackgut Rührwerk": "Agitatore cippato", "Hackgut Schnecke": "Coclea cippato",
    "Rührer": "Agitatore", "Pendelschnecke": "Coclea oscillante", "Pendelschnecke 2-fach": "Coclea oscillante 2 vie",
    "Schubboden": "Fondo mobile", "Schubboden 2-fach": "Fondo mobile 2 vie", "Schubboden 3-fach": "Fondo mobile 3 vie",
    "PU / PC grau": "PU / PC grigio", "ePE (gelb)": "ePE (giallo)", "ePE (Einblick)": "ePE (vista interna)", "ePE BW (weiß)": "ePE BW (bianco)",
    "SH alt": "SH vecchio", "SH-TWIN alt": "SH-TWIN vecchio", "HACK VR (gelb)": "HACK VR (giallo)", "HACK VR (grau)": "HACK VR (grigio)",
    "Puffer": "Puffer", "Puffer mit Wendel": "Puffer con serpentina", "Kombispeicher": "Serbatoio combinato", "Heizkörper": "Termosifone",
    "Fußbodenheizung": "Riscaldamento a pavimento", "Frischwassermodul": "Modulo acqua fresca", "FWM Brauchwasser": "FWM acqua sanitaria",
    "Modul": "Modulo", "Wärmepumpe": "Pompa di calore", "Öl-/Gasbrenner": "Bruciatore gasolio / gas", "Biomasse": "Biomassa",
  };

  class EtaPlantCardEditor extends HTMLElement {
    setConfig(config) {
      this._config = { ...config };
      this._render();
    }

    set hass(hass) {
      this._hass = hass;
      if (!this._topo && !this._loading) {
        this._loading = true;
        hass.callWS({ type: "eta_webservices/topology" }).then((all) => {
          this._all = all;
          const want = this._config && this._config.entry;
          this._topo = (want && all.find((e) => e.entry_id === want || e.title === want)) || all[0] || null;
          this._render();
        }).catch(() => { this._topo = null; this._all = []; this._render(); });
      }
    }

    _render() {
      if (!this._config) return;
      if (!this.shadowRoot) this.attachShadow({ mode: "open" });
      const lg = this._lg();
      const T = EDIT_TEXTS[lg];
      const icons = this._config.icons || {};
      const list = this._topo ? [...this._topo.blocks] : [];
      // plant parts added by hand get an icon choice too
      if (this._topo) (this._config.extra || []).forEach((x) => list.push({ id: x.id, type: x.type, name: null }));
      if (!list.some((b) => b.type === "silo")) {
        const bo = list.find((b) => b.type === "boiler" && b.roles.auger);
        if (bo) list.splice(list.indexOf(bo), 0, { id: `${bo.id}/store`, type: "chip_store", name: T.store });
      }
      const rows = list.filter((b) => ICON_CHOICES[b.type]).map((b) => {
        const name = esc((this._config.names || {})[b.id] || this._label(b));
        const opts = ICON_CHOICES[b.type].map(([label, file]) =>
          `<option value="${file}" ${webp(icons[b.id]) === file ? "selected" : ""}>${tx(lg, label, ICON_EN[label] || label, ICON_IT[label])}</option>`).join("");
        return `<label>${name}<select data-b="${b.id}"><option value="">${T.auto}</option>${opts}</select></label>`;
      }).join("");
      this.shadowRoot.innerHTML = `<style>
        label{display:flex;justify-content:space-between;align-items:center;gap:12px;margin:8px 0;font-size:14px}
        select,input{min-width:200px;padding:6px;font-size:14px}
        .order{margin-top:20px;padding-top:12px;border-top:1px solid var(--divider-color,#444);font-size:13px}
        .order .ord{display:flex;align-items:center;gap:6px;margin:4px 0;font-size:14px}
        .order .ord span{flex:1}.order .ord.hid{opacity:.5}
        .order button{padding:3px 9px;cursor:pointer}
        .vals{margin-top:20px;padding-top:12px;border-top:1px solid var(--divider-color,#444);font-size:13px}
        .vals details{border:1px solid var(--divider-color,#444);border-radius:8px;margin:6px 0;padding:0 10px}
        .vals summary{cursor:pointer;padding:9px 0;font-size:14px;font-weight:500}
        .vals summary .tag{font-weight:400;opacity:.65;margin-left:6px}
        .vals summary .mod{font-size:11px;background:#ffc400;color:#1a1a1a;border-radius:6px;padding:1px 6px;margin-left:6px}
        .vals .row{display:flex;justify-content:space-between;align-items:center;gap:12px;margin:6px 0;font-size:14px}
        .vals .row select,.vals .row input[type=text]{min-width:0;width:62%}
        .vals .sub{margin:12px 0 2px;font-size:13px;font-weight:600;opacity:.8}
        .vals .row.sep{margin-top:14px;padding-top:10px;border-top:1px solid rgba(127,127,127,.25)}
        .vals .row .dim{opacity:.6;font-size:12px;margin-left:6px;flex:1}
        .vals .dim2{opacity:.6;font-size:12px;margin:0 0 4px}
        .vals div.row{gap:8px}.vals .row .rl{flex:0 0 34%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
        .vals .row .ck{flex:0 0 18px;width:18px;min-width:0;height:18px;margin:0;padding:0}
        .vals div.row select,.vals div.row input[type=text]{flex:1;width:auto;min-width:0}
        .vals .hid{opacity:.5}
        .vals .ft{display:flex;justify-content:space-between;gap:8px;margin:8px 0 10px}
        .vals .ft button,.vals .add button{padding:5px 10px;cursor:pointer}
        .vals .add{display:flex;gap:8px;align-items:center;margin-top:10px}
        .vals .danger{background:#c62828;color:#fff;border:1px solid #c62828;border-radius:4px}
        /* on/off switch */
        label.tog{display:flex;flex-direction:row;align-items:center;justify-content:space-between;cursor:pointer;font-size:14px;margin:6px 0 22px;padding-bottom:16px;border-bottom:1px solid var(--divider-color,#444)}
        label.tog input{position:absolute;opacity:0;width:0;height:0}
        label.tog span{position:relative;flex:0 0 36px;height:14px;border-radius:7px;background:rgba(127,127,127,.5);transition:background .2s}
        label.tog span::after{content:"";position:absolute;left:-2px;top:-3px;width:20px;height:20px;border-radius:50%;background:#fafafa;box-shadow:0 1px 3px rgba(0,0,0,.4);transition:transform .2s,background .2s}
        label.tog input:checked + span{background:rgba(3,169,244,.5);background:color-mix(in srgb,var(--switch-checked-color,var(--primary-color,#03a9f4)) 50%,transparent)}
        label.tog input:checked + span::after{transform:translateX(20px);background:var(--switch-checked-color,var(--primary-color,#03a9f4))}
        label.tog input:focus-visible + span{outline:2px solid var(--primary-color,#03a9f4);outline-offset:3px}
        .report{margin-top:20px;padding-top:12px;border-top:1px solid var(--divider-color,#444);font-size:13px}
        .report button{padding:6px 12px;cursor:pointer}
      </style>
      <label class="tog">${T.snow}<input type="checkbox" id="snow" ${this._config.snow !== "off" ? "checked" : ""}><span></span></label>
      ${this._all && this._all.length > 1 && !this.fixedEntry ? `<label>${T.plant}<select id="entry">${this._all.map((e) =>
        `<option value="${e.title}" ${this._topo && this._topo.entry_id === e.entry_id ? "selected" : ""}>${e.title}</option>`).join("")}</select></label>` : ""}
      <label>${T.language}<select id="lang">${[["", T.lang_auto], ["de", "Deutsch"], ["en", "English"], ["it", "Italiano"]].map(([v, l]) =>
        `<option value="${v}" ${(this._config.language || "") === v ? "selected" : ""}>${l}</option>`).join("")}</select></label>
      <label>${T.title}<input id="title" value="${esc(this._config.title || "")}" placeholder="${esc((this._topo && this._topo.title) || "ETA")}"></label>
      ${rows || `<p>${this._all ? T.no_icons : T.loading}</p>`}
      ${this._topo ? this._orderHtml(T) : ""}
      ${this._topo ? this._valuesHtml() : ""}
      <div class="report">
        <b>${T.report}</b>
        <p>${T.report_text}</p>
        <button id="gh">${T.open_issue}</button>
      </div>`;
      this.shadowRoot.getElementById("lang").addEventListener("change", (ev) => {
        const cfg = { ...this._config, language: ev.target.value };
        if (!cfg.language) delete cfg.language;
        this._emit(cfg);
      });
      this.shadowRoot.getElementById("snow").addEventListener("change", (ev) => {
        // on is the default: only "off" is stored
        const cfg = { ...this._config, snow: "off" };
        if (ev.target.checked) delete cfg.snow;
        this._emit(cfg);
      });
      this.shadowRoot.getElementById("title").addEventListener("change", (ev) => {
        const cfg = { ...this._config, title: ev.target.value.trim() };
        if (!cfg.title) delete cfg.title;
        this._emit(cfg);
      });
      const entrySel = this.shadowRoot.getElementById("entry");
      if (entrySel) entrySel.addEventListener("change", (ev) => {
        this._topo = this._all.find((e) => e.title === ev.target.value) || null;
        this._cands = null;
        const cfg = { ...this._config, entry: ev.target.value };
        delete cfg.icons; // icon choices belong to the previous plant
        this._emit(cfg);
        this._render();
      });
      this.shadowRoot.querySelectorAll("[data-mv]").forEach((btn) => btn.addEventListener("click", () => {
        const ids = this._orderIds();
        const i = +btn.dataset.mv;
        const j = i + +btn.dataset.d;
        if (j < 0 || j >= ids.length) return;
        [ids[i], ids[j]] = [ids[j], ids[i]];
        this._emit({ ...this._config, order: ids });
        this._render();
      }));
      const ordreset = this.shadowRoot.getElementById("ordreset");
      if (ordreset) ordreset.addEventListener("click", () => {
        const cfg = { ...this._config };
        delete cfg.order;
        this._emit(cfg);
        this._render();
      });
      this.shadowRoot.querySelectorAll("select[data-b]").forEach((sel) => sel.addEventListener("change", (ev) => {
        const next = { ...(this._config.icons || {}) };
        if (ev.target.value) next[ev.target.dataset.b] = ev.target.value;
        else delete next[ev.target.dataset.b];
        const cfg = { ...this._config, icons: next };
        if (!Object.keys(next).length) delete cfg.icons;
        this._emit(cfg);
      }));
      if (this._topo) this._wireValues();
      this.shadowRoot.getElementById("gh").addEventListener("click", () => {
        // only the instance UUID goes into the public issue, the plant data comes via the upload
        const uuid = (this._topo && this._topo.instance_uuid) || "";
        window.open(`https://github.com/${REPORT_REPO}/issues/new?template=plant-card.yml`
          + `&title=${encodeURIComponent("Plant card: ")}&uuid=${encodeURIComponent(uuid)}`, "_blank");
      });
    }

    // ---- "Werte zuordnen": pick the entity of a value by hand ----
    _lg() {
      const h = this._hass || {};
      return langOf(this._config.language || (h.locale && h.locale.language) || h.language);
    }

    _blockList() {
      const b = [{ id: "plant", type: "plant", name: tx(this._lg(), "Ganze Anlage", "Whole plant", "Intero impianto"), roles: this._topo.plant || {}, entities: [] }];
      this._topo.blocks.filter((x) => EDIT_ROLES[x.type] || x.type === "unknown").forEach((x) => b.push(x));
      (this._config.extra || []).forEach((x) => b.push({ id: x.id, type: x.type, name: null, roles: {}, entities: [], manual: true }));
      return b;
    }

    _label(b) {
      const lab = LABELS[this._lg()];
      if (b.type === "plant") return b.name;
      let n = (b.name || "").split(">").pop().trim().replace(/\[/g, "(").replace(/\]/g, ")");
      const title = ((this._topo && this._topo.title) || "").trim();
      if (title && n.toLowerCase().startsWith(`${title.toLowerCase()} `)) n = n.slice(title.length + 1);
      return n || lab[b.type] || b.type;
    }

    // all ETA entities of this plant: those of the detected blocks plus every entity on the same devices
    _candidates() {
      if (this._cands) return this._cands;
      const ents = this._hass.entities || {};
      const set = new Set();
      this._topo.blocks.forEach((b) => b.entities.forEach((e) => set.add(e)));
      Object.values(this._topo.plant || {}).forEach((e) => set.add(e));
      const devices = new Set([...set].map((e) => ents[e] && ents[e].device_id).filter(Boolean));
      Object.values(ents).forEach((x) => {
        if (x.platform === "eta_webservices" && devices.has(x.device_id) && !x.entity_id.endsWith("_writable")) set.add(x.entity_id);
      });
      this._cands = [...set].filter((e) => this._hass.states[e]);
      return this._cands;
    }

    _fits(e, kind) {
      const st = this._hass.states[e];
      const unit = st.attributes.unit_of_measurement || "";
      const num = st.state !== "" && !Number.isNaN(Number(st.state));
      const dom = e.split(".")[0];
      if (kind === "temp") return unit === "°C" || unit === "K";
      if (kind === "bar") return unit === "bar";
      if (kind === "flow") return ["l/min", "l/h", "m³/h"].includes(unit);
      if (kind === "level") return ["kg", "%", "t"].includes(unit);
      if (kind === "power") return ["W", "kW", "MW"].includes(unit);
      if (kind === "energy") return ["Wh", "kWh", "MWh"].includes(unit);
      if (kind === "switch") return dom === "switch";
      if (kind === "text") return dom === "sensor" && !num && !unit;
      if (kind === "onoff") return dom === "switch" || dom === "binary_sensor" || (dom === "sensor" && (!unit || unit === "%"));
      return true;
    }

    _optText(e) {
      const st = this._hass.states[e];
      const name = String(st.attributes.friendly_name || e).split(">").slice(-2).map((x) => x.trim()).join(" › ");
      const unit = st.attributes.unit_of_measurement || "";
      const v = String(st.state).length > 24 ? `${String(st.state).slice(0, 24)}…` : st.state;
      // a "_writable" twin has the same name as its sensor: mark it
      const rw = e.endsWith("_writable") ? ` (${tx(this._lg(), "beschreibbar", "writable", "scrivibile")})` : "";
      return `${name} – ${v}${unit ? ` ${unit}` : ""}${rw}`;
    }

    // current order of the plant parts (detected and added, hidden ones included)
    _orderIds() {
      const list = this._blockList().filter((b) => b.type !== "plant");
      const order = this._config.order || [];
      const pos = (b, i) => { const k = order.indexOf(b.id); return k < 0 ? order.length + i : k; };
      const sorted = list.map((b, i) => [pos(b, i), b]).sort((x, y) => x[0] - y[0]).map(([, b]) => b);
      return placeHeat(sorted, order, this._config.icons).map((b) => b.id);
    }

    _orderHtml(T) {
      const byId = Object.fromEntries(this._blockList().map((b) => [b.id, b]));
      const hidden = new Set(this._config.hidden || []);
      const ids = this._orderIds();
      if (ids.length < 2) return "";
      const rows = ids.map((id, i) => `<div class="ord${hidden.has(id) ? " hid" : ""}"><span>${esc(this._label(byId[id]))}</span>
        <button data-mv="${i}" data-d="-1" title="${T.up}" ${i === 0 ? "disabled" : ""}>◀</button>
        <button data-mv="${i}" data-d="1" title="${T.down}" ${i === ids.length - 1 ? "disabled" : ""}>▶</button></div>`).join("");
      return `<div class="order"><b>${T.order}</b><p>${T.order_text}</p>${rows}
        ${this._config.order ? `<button id="ordreset">${T.order_reset}</button>` : ""}</div>`;
    }

    _valuesHtml() {
      const lg = this._lg();
      const ov = this._config.roles || {};
      const hidden = new Set(this._config.hidden || []);
      const open = this._open || (this._open = new Set());
      const items = this._blockList().map((b) => {
        const changed = Object.keys(ov[b.id] || {}).length || (this._config.names || {})[b.id] || hidden.has(b.id) || (this._config.top || {})[b.id];
        const tag = b.type === "plant" ? "" : `<span class="tag">${LABELS[lg][b.type] || ""}</span>`;
        return `<details data-bid="${b.id}" ${open.has(b.id) ? "open" : ""}>
          <summary class="${hidden.has(b.id) ? "hid" : ""}">${esc(this._label(b))}${tag}${changed ? `<span class="mod">${tx(lg, "angepasst", "changed", "modificato")}</span>` : ""}</summary>
          <div class="body">${open.has(b.id) ? this._blockBody(b) : ""}</div></details>`;
      }).join("");
      const types = ADD_TYPES.map((t) => `<option value="${t}">${LABELS[lg][t]}</option>`).join("");
      return `<div class="vals"><b>${tx(lg, "Werte manuell zuordnen", "Assign values manually", "Assegna valori manualmente")}</b>
        <p>${tx(lg,
          "Fehlt ein Wert, steht er an der falschen Stelle oder fehlt ein ganzes Anlagenteil? Klappe das Anlagenteil auf und wähle den passenden Wert aus der Liste. „Automatisch“ verwendet die Erkennung der Karte.",
          "Is a value missing, in the wrong place, or is a whole plant part missing? Open the plant part and pick the right value from the list. \u201cAutomatic\u201d uses the card's detection.",
          "Manca un valore, è nel posto sbagliato o manca un intero componente? Apri il componente e scegli il valore corretto dall'elenco. «Automatico» usa il rilevamento della scheda.")}</p>
        <label class="row">${tx(lg, "Werte per Entity-ID eingeben (zum Einfügen)", "Enter values as entity ID (for pasting)", "Inserisci valori tramite ID entità (per incollare)")}
          <input type="checkbox" id="txtmode" ${this._txt ? "checked" : ""}></label>
        ${this._txt ? `<datalist id="ents">${this._candidates().map((e) => `<option value="${e}">${esc(this._optText(e))}</option>`).join("")}</datalist>` : ""}
        ${items}
        <div class="add">${tx(lg, "Anlagenteil hinzufügen:", "Add plant part:", "Aggiungi componente:")} <select id="addtype">${types}</select>
          <button id="addbtn">${tx(lg, "Hinzufügen", "Add", "Aggiungi")}</button></div>
        ${this.fixedEntry ? "" : `<div class="ft"><span></span><button id="resetall" class="danger">${tx(lg, "Alles zurücksetzen", "Reset everything", "Ripristina tutto")}</button></div>`}</div>`;
    }

    _blockBody(b) {
      const lg = this._lg();
      const o = (this._config.roles || {})[b.id] || {};
      const cands = this._candidates();
      const own = new Set(b.entities || []);
      // tick in front of a value: show it on the plant page (default: the values the card shows anyway)
      const picked = (this._config.top || {})[b.id];
      const choices = b.type === "plant" ? [] : topChoices(b.type);
      const has = (r) => o[r] !== "-" && !!(o[r] || b.roles[r]);
      const tick = (r) => {
        if (!choices.includes(r)) return '<span class="ck"></span>';
        const on = has(r) && (picked ? picked.includes(r) : (TOP_VALUES[b.type] || []).includes(r));
        return `<input type="checkbox" class="ck" data-top="${r}" title="${tx(lg, "Auf der Seite Anlage anzeigen", "Show on the plant page", "Mostra nella pagina impianto")}"
          ${on ? "checked" : ""} ${has(r) ? "" : "disabled"}>`;
      };
      const rows = (EDIT_ROLES[b.type] || EDIT_ROLES.unknown).map((row) => {
        const [role, , , kind] = row;
        const lbl = `${tick(role)}<span class="rl">${roleText(lg, b.type, row)}</span>`;
        const cur = o[role] || "";
        const det = b.roles[role];
        const auto = det && this._hass.states[det] ? this._optText(det)
          : (b.unselected || {})[role] ? tx(lg, "in der Integration nicht ausgewählt", "not selected in the integration", "non selezionato nell'integrazione")
          : tx(lg, "nichts erkannt", "nothing detected", "nessun valore rilevato");
        const fit = cands.filter((e) => this._fits(e, kind));
        fit.sort((x, y) => (own.has(y) - own.has(x)) || this._optText(x).localeCompare(this._optText(y)));
        const rest = cands.filter((e) => !fit.includes(e)).sort((x, y) => this._optText(x).localeCompare(this._optText(y)));
        const opt = (e) => `<option value="${e}" ${cur === e ? "selected" : ""}>${esc(this._optText(e))}</option>`;
        if (this._txt) {
          const bad = cur && cur !== "-" && !this._hass.states[cur];
          return `<div class="row">${lbl}<input type="text" list="ents" data-role="${role}" value="${esc(cur)}"
            placeholder="${tx(lg, "leer = automatisch", "empty = automatic", "vuoto = automatico")} (${esc(det || "–")})"
            ${bad ? `style="border-color:#e53935" title="${tx(lg, "Entität nicht gefunden", "Entity not found", "Entità non trovata")}"` : ""}></div>`;
        }
        return `<div class="row">${lbl}<select data-role="${role}">
          <option value="">${tx(lg, "Automatisch", "Automatic", "Automatico")} (${esc(auto)})</option>
          <option value="-" ${cur === "-" ? "selected" : ""}>${tx(lg, "– nicht anzeigen –", "– do not show –", "– non mostrare –")}</option>
          ${fit.length ? `<optgroup label="${tx(lg, "Passende Werte", "Matching values", "Valori compatibili")}">${fit.map(opt).join("")}</optgroup>` : ""}
          ${rest.length ? `<optgroup label="${tx(lg, "Alle anderen Werte", "All other values", "Tutti gli altri valori")}">${rest.map(opt).join("")}</optgroup>` : ""}
        </select></div>`;
      }).join("");
      if (b.type === "plant") return rows;
      // numbered buffer sensors: a tick per sensor, the default is the spread of at most 4
      const keys = b.type === "buffer" ? bufferSensors(b.roles) : [];
      const def = defaultSensors(keys);
      const sensors = keys.length ? `<div class="sub">${tx(lg, "Pufferfühler im Tank (oben nach unten)", "Buffer sensors in the tank (top to bottom)", "Sonde del puffer (dall'alto in basso)")}</div>`
        + keys.map((r) => {
          const on = o[r] === "+" || (def.has(r) && o[r] !== "-");
          const e = b.roles[r];
          return `<label class="row">${tx(lg, "Fühler", "Sensor", "Sonda")} ${r.slice(7)}${this._hass.states[e] ? ` <span class="dim">${esc(this._optText(e))}</span>` : ""}
            <input type="checkbox" data-sensor="${r}" data-def="${def.has(r) ? 1 : 0}" ${on ? "checked" : ""}></label>`;
        }).join("") : "";
      const name = (this._config.names || {})[b.id] || "";
      const hidden = (this._config.hidden || []).includes(b.id);
      return `<label class="row">${tx(lg, "Name", "Name", "Nome")}<input type="text" data-name value="${esc(name)}" placeholder="${esc(this._label(b))}"></label>
        ${choices.length ? `<div class="dim2">${tx(lg, "☑ = auf der Seite Anlage anzeigen, so viele wie Platz haben. Die Bedienung zeigt immer alle.",
          "☑ = show on the plant page, as many as fit. The control tab always shows all of them.",
          "☑ = mostra nella pagina impianto, quanti ne entrano. La pagina controllo li mostra sempre tutti.")}</div>` : ""}${rows}${sensors}
        <label class="row${sensors ? " sep" : ""}">${tx(lg, "Auf der Karte anzeigen", "Show on the card", "Mostra sulla scheda")}<input type="checkbox" data-show ${hidden ? "" : "checked"}></label>
        <div class="ft"><button data-reset>${tx(lg, "Alles auf automatisch", "Reset to automatic", "Ripristina tutto su automatico")}</button>
          ${b.manual ? `<button data-remove>${tx(lg, "Anlagenteil entfernen", "Remove plant part", "Rimuovi componente")}</button>` : ""}</div>`;
    }

    _wireValues() {
      const root = this.shadowRoot;
      const set = (patch) => {
        const cfg = { ...this._config, ...patch };
        ["roles", "names", "hidden", "extra", "top"].forEach((k) => {
          const v = cfg[k];
          if (!v || (Array.isArray(v) ? !v.length : !Object.keys(v).length)) delete cfg[k];
        });
        this._emit(cfg);
        this._render();
      };
      root.querySelectorAll(".vals details").forEach((d) => {
        const bid = d.dataset.bid;
        d.addEventListener("toggle", () => {
          if (d.open) this._open.add(bid); else this._open.delete(bid);
          const body = d.querySelector(".body");
          if (d.open && !body.childElementCount) { this._render(); }
        });
        d.querySelectorAll("[data-role]").forEach((sel) => sel.addEventListener("change", () => {
          const roles = { ...(this._config.roles || {}) };
          const o = { ...(roles[bid] || {}) };
          const v = sel.value.trim();
          if (v) o[sel.dataset.role] = v; else delete o[sel.dataset.role];
          if (Object.keys(o).length) roles[bid] = o; else delete roles[bid];
          set({ roles });
        }));
        d.querySelectorAll("[data-sensor]").forEach((cb) => cb.addEventListener("change", () => {
          const roles = { ...(this._config.roles || {}) };
          const o = { ...(roles[bid] || {}) };
          if (cb.checked === (cb.dataset.def === "1")) delete o[cb.dataset.sensor];
          else o[cb.dataset.sensor] = cb.checked ? "+" : "-";
          if (Object.keys(o).length) roles[bid] = o; else delete roles[bid];
          set({ roles });
        }));
        d.querySelectorAll("[data-top]").forEach((cb) => cb.addEventListener("change", () => {
          const top = { ...(this._config.top || {}) };
          const b = this._blockList().find((x) => x.id === bid);
          const def = (TOP_VALUES[b.type] || []).filter((r) => d.querySelector(`[data-top="${r}"]:not(:disabled)`));
          const now = [...d.querySelectorAll("[data-top]")].filter((x) => x.checked).map((x) => x.dataset.top);
          // the default ticks need no entry
          if (now.length === def.length && now.every((r) => def.includes(r))) delete top[bid]; else top[bid] = now;
          set({ top });
        }));
        const nm = d.querySelector("[data-name]");
        if (nm) nm.addEventListener("change", () => {
          const names = { ...(this._config.names || {}) };
          if (nm.value.trim()) names[bid] = nm.value.trim(); else delete names[bid];
          set({ names });
        });
        const show = d.querySelector("[data-show]");
        if (show) show.addEventListener("change", () => {
          const hidden = (this._config.hidden || []).filter((x) => x !== bid);
          if (!show.checked) hidden.push(bid);
          set({ hidden });
        });
        const reset = d.querySelector("[data-reset]");
        if (reset) reset.addEventListener("click", () => {
          const roles = { ...(this._config.roles || {}) };
          const names = { ...(this._config.names || {}) };
          const top = { ...(this._config.top || {}) };
          delete roles[bid];
          delete names[bid];
          delete top[bid];
          set({ roles, names, top, hidden: (this._config.hidden || []).filter((x) => x !== bid) });
        });
        const rm = d.querySelector("[data-remove]");
        if (rm) rm.addEventListener("click", () => {
          const roles = { ...(this._config.roles || {}) };
          const names = { ...(this._config.names || {}) };
          delete roles[bid];
          delete names[bid];
          this._open.delete(bid);
          set({ roles, names, extra: (this._config.extra || []).filter((x) => x.id !== bid),
            hidden: (this._config.hidden || []).filter((x) => x !== bid) });
        });
      });
      const txt = root.getElementById("txtmode");
      if (txt) txt.addEventListener("change", () => { this._txt = txt.checked; this._render(); });
      const all = root.getElementById("resetall");
      if (all) all.addEventListener("click", () => this.resetValues());
      const add = root.getElementById("addbtn");
      if (add) add.addEventListener("click", () => {
        const id = `manual_${Date.now().toString(36)}`;
        this._open.add(id);
        set({ extra: [...(this._config.extra || []), { id, type: root.getElementById("addtype").value }] });
      });
    }

    // back to the automatic detection: drops all manual values, names, hidden and added parts
    resetValues() {
      if (!window.confirm(tx(this._lg(),
        "Alle manuellen Zuordnungen, Namen, Reihenfolge, ausgeblendeten und hinzugefügten Anlagenteile löschen und wieder die automatische Erkennung verwenden?",
        "Delete all manual values, names, order, hidden and added plant parts and use the automatic detection again?",
        "Eliminare tutte le assegnazioni manuali, i nomi, l'ordine e i componenti nascosti o aggiunti e tornare al rilevamento automatico?"))) return;
      const cfg = { ...this._config };
      ["roles", "names", "hidden", "extra", "order", "top"].forEach((k) => delete cfg[k]);
      this._open = new Set();
      this._emit(cfg);
      this._render();
    }

    _emit(config) {
      this._config = config;
      this.dispatchEvent(new CustomEvent("config-changed", { detail: { config }, bubbles: true, composed: true }));
    }
  }

  // Sidebar entry (one per plant): the card full screen; admins change its settings via the gear.
  class EtaPlantPanel extends HTMLElement {
    set hass(hass) {
      const adminChanged = this._hass?.user?.is_admin !== hass.user?.is_admin;
      const userChanged = this._hass?.user?.id !== hass.user?.id;
      this._hass = hass;
      if (this._card && (adminChanged || userChanged)) {
        this.shadowRoot.querySelector("dialog.users")?.close();
        this._adminTools();
      }
      if (this._card) this._card.hass = hass;
      if (this._editor) this._editor.hass = hass;
      if (this._entEditor) this._entEditor.hass = hass;
      if (this._menu) this._menu.hass = hass;
      this._init();
    }

    set narrow(narrow) {
      this._narrow = narrow;
      if (this._menu) this._menu.narrow = narrow;
    }

    set panel(panel) {
      this._panel = panel;
      this._init();
    }

    connectedCallback() {
      this._init();
    }

    disconnectedCallback() {
      this._stopLoadingSettings();
      this.shadowRoot?.querySelector("dialog.users")?.close();
    }

    _init() {
      if (this._cfg || !this.isConnected || !this._hass || !this._panel) return;
      const connection = this._hass.connection;
      const entry = this._panel.config.entry_id;
      if (this._settingsLoad?.connection === connection && this._settingsLoad.entry === entry) return;
      this._stopLoadingSettings();
      if (!this.shadowRoot) this._renderShell();
      const load = { connection, entry, onReady: () => this._loadSettings(load) };
      this._settingsLoad = load;
      connection.addEventListener("ready", load.onReady);
      this._loadSettings(load);
    }

    _stopLoadingSettings() {
      const load = this._settingsLoad;
      if (!load) return;
      load.connection.removeEventListener("ready", load.onReady);
      this._settingsLoad = null;
    }

    async _loadSettings(load) {
      if (this._settingsLoad !== load) return;
      if (load.pending) {
        // Home Assistant can reconnect before the previous read has settled.
        load.retry = true;
        return;
      }
      this._showSettingsStatus(load);
      if (!load.connection.connected) return;
      load.pending = true;
      load.retry = false;
      let stored;
      try {
        stored = await this._hass.callWS({ type: "eta_webservices/panel_config", entry_id: load.entry });
        if (!stored || typeof stored !== "object" || Array.isArray(stored)) {
          throw new Error("Expected a panel configuration object");
        }
      } catch {
        if (this._settingsLoad !== load) return;
        load.pending = false;
        if (load.retry && load.connection.connected) this._loadSettings(load);
        else this._showSettingsStatus(load, load.connection.connected);
        return;
      }
      if (this._settingsLoad !== load) return;
      this._entry = load.entry;
      this._cfg = { ...stored, entry: this._entry };
      this._stopLoadingSettings();
      this._mountPanel();
    }

    _showSettingsStatus(load, failed = false) {
      const T = this._texts();
      const body = this.shadowRoot.querySelector(".body");
      body.innerHTML = `<div class="status"><p role="status">${failed ? T.settings_error : T.settings_loading}</p>
        ${failed ? `<button class="retry" type="button">${T.retry}</button>` : ""}</div>`;
      body.querySelector(".retry")?.addEventListener("click", () => this._loadSettings(load));
    }

    _renderShell() {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.innerHTML = `<style>
        /* phone app: keep clear of the status bar and the home indicator */
        :host{--top:var(--safe-area-inset-top,env(safe-area-inset-top,0px));--bottom:var(--safe-area-inset-bottom,env(safe-area-inset-bottom,0px));
          --panel-height:100vh;display:block;min-height:var(--panel-height);box-sizing:border-box;
          padding:var(--top) 0 var(--bottom);background:var(--primary-background-color,#111)}
        @supports (height:100dvh){:host{--panel-height:100dvh}}
        .bar{display:flex;align-items:center;height:48px;padding:0 8px}
        .sp{flex:1}
        .gear{background:none;border:0;color:var(--primary-text-color,#ddd);cursor:pointer;padding:8px;line-height:0;border-radius:50%}
        .gear:hover{background:rgba(127,127,127,.2)}
        .gear[hidden]{display:none}
        .body{padding:0 12px 12px}
        .status{padding:0 8px}
        /* Size dialogs against the fixed overlay, which shrinks with visible browser bars. */
        .dlg{position:fixed;inset:0;padding:var(--top) 0 var(--bottom);background:rgba(0,0,0,.55);display:flex;align-items:center;justify-content:center;z-index:10}
        .dlg>div{background:var(--card-background-color,#1c1c1c);color:var(--primary-text-color,#ddd);border-radius:16px;
          padding:20px 24px;width:min(560px,calc(100vw - 32px));max-height:calc(100% - 48px);overflow:auto;box-sizing:border-box}
        .dlg h2{margin:0 0 8px;font-size:20px}
        .act{display:flex;justify-content:flex-end;gap:8px;margin-top:16px}
        .act button,.status button{padding:8px 16px;border-radius:8px;border:1px solid var(--divider-color,#444);background:none;color:inherit;cursor:pointer;font:inherit}
        .act .save{background:var(--primary-color,#03a9f4);border-color:transparent;color:#fff}
        .act .reset{background:#c62828;border-color:transparent;color:#fff}
        dialog.users{background:var(--card-background-color,#1c1c1c);color:var(--primary-text-color,#ddd);
          border:1px solid var(--divider-color,#444);border-radius:16px;padding:20px;box-sizing:border-box;
          width:min(560px,calc(100vw - 24px));max-height:calc(100% - var(--top) - var(--bottom) - 32px)}
        .users::backdrop{background:rgba(0,0,0,.55)}
        .users h2{margin:0;font-size:20px}
        .users p{color:var(--secondary-text-color,#aaa);line-height:1.45}
        .users table{width:100%;border-collapse:collapse;table-layout:fixed}
        .users th,.users td{padding:6px 2px;overflow-wrap:anywhere;text-align:center}
        .users th:first-child{text-align:left;width:38%}
        .users th:last-child{width:36px}
        .users thead,.users small{font-size:13px;color:var(--secondary-text-color,#aaa)}
        .users tbody th{font-weight:400}
        .users .all-users th{font-weight:600}
        .users tbody tr{border-top:1px solid var(--divider-color,#444)}
        .users input{width:20px;height:20px;accent-color:var(--primary-color,#03a9f4);cursor:pointer;margin:8px}
        .users .defaults{padding:6px;border:0;background:none;color:var(--secondary-text-color,#aaa);cursor:pointer;--mdc-icon-size:20px}
        .users button:disabled{opacity:.55;cursor:default}
        .users [role=alert]{color:var(--error-color,#f66)}
        @media(max-width:480px){dialog.users{padding:14px}.users th:first-child{width:32%}.users thead{font-size:12px}}
        .dlg.wide>div{width:min(1100px,calc(100vw - 16px));height:calc(100% - 32px);max-height:none;overflow:hidden;display:flex;flex-direction:column}
        .dlg.wide eta-entity-editor{flex:1;min-height:0}
        @media (max-width:600px){.dlg.wide>div{width:100vw;height:100%;border-radius:0;padding:12px}}
        .body.full{height:calc(var(--panel-height) - 60px - var(--top) - var(--bottom));display:flex;flex-direction:column;box-sizing:border-box}
        .body.full eta-entity-editor{flex:1;min-height:0}
      </style>
      <div class="bar"><ha-menu-button></ha-menu-button><span class="sp"></span></div>
      <div class="body"></div>`;
      this._menu = this.shadowRoot.querySelector("ha-menu-button");
      this._menu.hass = this._hass;
      this._menu.narrow = this._narrow;
    }

    _mountPanel() {
      this.shadowRoot.querySelector(".body").replaceChildren();
      if (this._panel.config.mode === "entities") {
        this._mountEditor();
        return;
      }
      this._adminTools();
      this._createCard();
    }

    _adminTools() {
      const bar = this.shadowRoot.querySelector(".bar");
      bar.querySelectorAll(".gear").forEach((button) => button.remove());
      if (this._hass.user?.is_admin) {
        if (this._panel.config.editor_js_url) {
          bar.insertAdjacentHTML("beforeend", `<button class="gear entities" title="${this._texts().entities}"><svg viewBox="0 0 24 24" width="24" height="24"><path fill="currentColor" d="M3,5H9V11H3V5M5,7V9H7V7H5M11,7H21V9H11V7M11,15H21V17H11V15M5,20L1.5,16.5L2.91,15.09L5,17.17L9.59,12.59L11,14L5,20Z"/></svg></button>`);
        }
        bar.insertAdjacentHTML("beforeend", `<button class="gear manage-users" title="${this._texts().users}" aria-label="${this._texts().users}"><ha-icon icon="mdi:account-group"></ha-icon></button>`);
        bar.insertAdjacentHTML("beforeend", `<button class="gear settings" title="${this._texts().settings}"><svg viewBox="0 0 24 24" width="24" height="24"><path fill="currentColor" d="M12,15.5A3.5,3.5 0 0,1 8.5,12A3.5,3.5 0 0,1 12,8.5A3.5,3.5 0 0,1 15.5,12A3.5,3.5 0 0,1 12,15.5M19.43,12.97C19.47,12.65 19.5,12.33 19.5,12C19.5,11.67 19.47,11.34 19.43,11L21.54,9.37C21.73,9.22 21.78,8.95 21.66,8.73L19.66,5.27C19.54,5.05 19.27,4.96 19.05,5.05L16.56,6.05C16.04,5.66 15.5,5.32 14.87,5.07L14.5,2.42C14.46,2.18 14.25,2 14,2H10C9.75,2 9.54,2.18 9.5,2.42L9.13,5.07C8.5,5.32 7.96,5.66 7.44,6.05L4.95,5.05C4.73,4.96 4.46,5.05 4.34,5.27L2.34,8.73C2.21,8.95 2.27,9.22 2.46,9.37L4.57,11C4.53,11.34 4.5,11.67 4.5,12C4.5,12.33 4.53,12.65 4.57,12.97L2.46,14.63C2.27,14.78 2.21,15.05 2.34,15.27L4.34,18.73C4.46,18.95 4.73,19.03 4.95,18.95L7.44,17.94C7.96,18.34 8.5,18.68 9.13,18.93L9.5,21.58C9.54,21.82 9.75,22 10,22H14C14.25,22 14.46,21.82 14.5,21.58L14.87,18.93C15.5,18.67 16.04,18.34 16.56,17.94L19.05,18.95C19.27,19.03 19.54,18.95 19.66,18.73L21.66,15.27C21.78,15.05 21.73,14.78 21.54,14.63L19.43,12.97Z"/></svg></button>`);
      }
      const users = this.shadowRoot.querySelector(".manage-users");
      if (users) users.addEventListener("click", () => this._openUsers());
      const gear = this.shadowRoot.querySelector(".settings");
      if (gear) gear.addEventListener("click", () => this._openSettings());
      const entities = this.shadowRoot.querySelector(".entities");
      if (entities) entities.addEventListener("click", () => this._openEntities());
      if (this._card?._setupShown) bar.querySelectorAll(".gear").forEach((button) => { button.hidden = true; });
    }

    // (re)create the card; a new card loads the topology again
    _createCard() {
      const body = this.shadowRoot.querySelector(".body");
      if (this._card) this._card.remove();
      this._card = document.createElement("eta-plant-card");
      // full page: the card fills the window height too
      this._card._fill = true;
      this._card.setConfig(this._cfg);
      this._card.hass = this._hass;
      // no settings or entity editor while the plant is still being set up
      this._card.addEventListener("eta-setup", (ev) => {
        this.shadowRoot.querySelectorAll(".bar .gear").forEach((b) => { b.hidden = ev.detail.pending; });
      });
      body.appendChild(this._card);
    }

    // entity editor as the page (own sidebar entry); recreated after saving or cancelling
    async _mountEditor() {
      const body = this.shadowRoot.querySelector(".body");
      body.classList.add("full");
      try {
        if (!customElements.get("eta-entity-editor")) await import(this._panel.config.editor_js_url);
      } catch (err) {
        body.textContent = String(err && err.message ? err.message : err);
        return;
      }
      if (this._entEditor) this._entEditor.remove();
      const editor = document.createElement("eta-entity-editor");
      editor.entryId = this._entry;
      if (this._cfg && this._cfg.language) editor.language = this._cfg.language;
      editor.hass = this._hass;
      editor.addEventListener("editor-closed", () => this._mountEditor());
      editor.addEventListener("editor-saved", (ev) => {
        const result = ev.detail && ev.detail.result;
        if (result && result.changed) this._refreshAfterReload(() => this._mountEditor());
        else this._mountEditor();
      });
      this._entEditor = editor;
      body.appendChild(editor);
    }

    // entity editor (admins): loaded on first use, served by the integration
    async _openEntities() {
      if (this._entitiesOpen) return;
      this._entitiesOpen = true;
      try {
        if (!customElements.get("eta-entity-editor")) await import(this._panel.config.editor_js_url);
      } catch (err) {
        this._entitiesOpen = false;
        window.alert(String(err && err.message ? err.message : err));
        return;
      }
      const dlg = document.createElement("div");
      dlg.className = "dlg wide";
      dlg.innerHTML = "<div></div>";
      const editor = document.createElement("eta-entity-editor");
      editor.entryId = this._entry;
      if (this._cfg && this._cfg.language) editor.language = this._cfg.language;
      editor.hass = this._hass;
      dlg.firstChild.appendChild(editor);
      const close = () => { dlg.remove(); this._entitiesOpen = false; };
      editor.addEventListener("editor-closed", close);
      editor.addEventListener("editor-saved", (ev) => {
        close();
        const result = ev.detail && ev.detail.result;
        if (result && result.changed) this._refreshAfterReload();
      });
      this.shadowRoot.appendChild(dlg);
    }

    // saving the entities reloads the config entry: show the new topology once it is loaded again
    async _refreshAfterReload(done = () => this._createCard()) {
      const deadline = Date.now() + 30000;
      let seenReload = false;
      while (Date.now() < deadline) {
        await new Promise((r) => setTimeout(r, 500));
        let entries = [];
        try {
          entries = await this._hass.callWS({ type: "config_entries/get", domain: "eta_webservices" });
        } catch (err) { break; }
        const entry = entries.find((e) => e.entry_id === this._entry);
        if (!entry) break;
        if (entry.state !== "loaded") seenReload = true;
        // the reload may already be over before the first poll
        else if (seenReload || Date.now() > deadline - 28000) break;
      }
      done();
    }

    // settings texts in the card language (panel setting, else Home Assistant)
    _texts() {
      const h = this._hass || {};
      return EDIT_TEXTS[langOf((this._cfg && this._cfg.language) || (h.locale && h.locale.language) || h.language)];
    }

    async _openUsers() {
      if (!this._hass.user?.is_admin || this.shadowRoot.querySelector("dialog.users")) return;
      const T = this._texts();
      const control = this._card._t(this._card._topo?.read_only ? "tab_ops" : "tab_ctl");
      const analytics = this._card._t("tab_stats");
      const dlg = document.createElement("dialog");
      dlg.className = "users";
      dlg.setAttribute("aria-labelledby", "users-title");
      dlg.innerHTML = `<h2 id="users-title">${T.users}</h2>
        <div class="content"><p role="status">${T.users_loading}</p></div>
        <p role="alert" hidden></p>
        <div class="act"><button class="reload" hidden>${T.reload}</button><span class="sp"></span>
          <button class="cancel">${T.cancel}</button><button class="save" disabled>${T.save}</button></div>`;
      const content = dlg.querySelector(".content");
      const save = dlg.querySelector(".save");
      const cancel = dlg.querySelector(".cancel");
      const reload = dlg.querySelector(".reload");
      const error = dlg.querySelector("[role=alert]");
      const showError = (message, needsReload) => {
        error.textContent = message;
        error.hidden = false;
        reload.hidden = !needsReload;
        save.hidden = save.disabled = needsReload;
      };
      dlg.addEventListener("cancel", (ev) => { if (cancel.disabled) ev.preventDefault(); });
      dlg.addEventListener("close", () => dlg.remove());
      cancel.addEventListener("click", () => dlg.close());
      reload.addEventListener("click", () => {
        dlg.close();
        dlg.remove();
        this._openUsers();
      });
      this.shadowRoot.appendChild(dlg);
      dlg.showModal();

      const entry_id = this._entry;
      let snapshot;
      try {
        snapshot = await this._hass.callWS({ type: "eta_webservices/tab_visibility/get", entry_id });
      } catch {
        content.replaceChildren();
        showError(T.users_error, true);
        return;
      }
      if (!dlg.open) return;
      const { users, revision } = snapshot;
      const reset = new Set();
      content.innerHTML = `<p>${T.users_info}</p><table>
        <thead><tr><th>${T.user}</th><th>${control}</th><th>${analytics}</th><th></th></tr></thead>
        <tbody><tr class="all-users">
          <th scope="row">${T.all_users}</th>
          <td><input type="checkbox" class="control" aria-label="${T.all_users} – ${control}"></td>
          <td><input type="checkbox" class="analytics" aria-label="${T.all_users} – ${analytics}"></td>
          <td></td>
        </tr>
        ${users.map((user) => `<tr class="account">
          <th scope="row">${esc(user.name)}${user.is_admin ? " <small>(Admin)</small>" : ""}</th>
          <td><input type="checkbox" class="control" aria-label="${esc(user.name)} – ${control}" ${user.control ? "checked" : ""}></td>
          <td><input type="checkbox" class="analytics" aria-label="${esc(user.name)} – ${analytics}" ${user.analytics ? "checked" : ""}></td>
          <td><button class="defaults" title="${T.reset_user}" aria-label="${T.reset_user} – ${esc(user.name)}"><ha-icon icon="mdi:restore"></ha-icon></button></td>
        </tr>`).join("")}</tbody></table>`;
      const rows = content.querySelectorAll("tr.account");
      const checked = (tab) => users.filter((user, i) => rows[i].querySelector(tab).checked).map((user) => user.id);
      const allUsers = content.querySelector(".all-users");
      const columns = [".control", ".analytics"];
      const updateAllUsers = () => {
        for (const tab of columns) {
          const box = allUsers.querySelector(tab);
          const count = checked(tab).length;
          box.checked = count > 0 && count === users.length;
          box.indeterminate = count > 0 && count < users.length;
        }
      };
      for (const tab of columns) {
        const box = allUsers.querySelector(tab);
        box.disabled = !users.length;
        box.addEventListener("change", () => {
          rows.forEach((row) => { row.querySelector(tab).checked = box.checked; });
        });
      }
      content.addEventListener("change", updateAllUsers);
      updateAllUsers();
      rows.forEach((row, i) => {
        row.querySelector(".defaults").addEventListener("click", () => {
          row.querySelector(".control").checked = users[i].is_admin;
          row.querySelector(".analytics").checked = true;
          reset.add(users[i].id);
          updateAllUsers();
        });
      });
      save.disabled = false;
      save.addEventListener("click", async () => {
        save.disabled = cancel.disabled = true;
        content.inert = true;
        error.hidden = true;
        try {
          await this._hass.callWS({
            type: "eta_webservices/tab_visibility/save", entry_id, revision,
            control: checked(".control"), analytics: checked(".analytics"), reset: [...reset],
          });
          dlg.close();
        } catch (err) {
          cancel.disabled = false;
          const stale = err?.code === "visibility_changed";
          content.inert = stale;
          showError(stale ? T.users_changed : T.users_save_error, stale);
        }
      });
    }

    _openSettings() {
      if (!this._cfg) return;
      const saved = this._cfg;
      const T = this._texts();
      let draft = { ...saved };
      const dlg = document.createElement("div");
      dlg.className = "dlg";
      dlg.innerHTML = `<div><h2>${T.settings}</h2><div class="ed"></div>
        <div class="act"><button class="reset">${T.reset_all}</button><span class="sp"></span><button class="cancel">${T.cancel}</button><button class="save">${T.save}</button></div></div>`;
      this._editor = document.createElement("eta-plant-card-editor");
      this._editor.fixedEntry = true;
      this._editor.setConfig(draft);
      this._editor.hass = this._hass;
      this._editor.addEventListener("config-changed", (ev) => {
        ev.stopPropagation();
        draft = { ...ev.detail.config, entry: this._entry };
        this._card.setConfig(draft); // live preview
      });
      dlg.querySelector(".ed").appendChild(this._editor);
      const close = () => { dlg.remove(); this._editor = null; };
      dlg.querySelector(".cancel").addEventListener("click", () => { this._card.setConfig(saved); close(); });
      dlg.querySelector(".reset").addEventListener("click", () => this._editor.resetValues());
      dlg.querySelector(".save").addEventListener("click", async () => {
        const { entry, ...config } = draft;
        await this._hass.callWS({ type: "eta_webservices/panel_config/save", entry_id: this._entry, config });
        this._cfg = draft;
        close();
      });
      this.shadowRoot.appendChild(dlg);
    }
  }

  if (!customElements.get("eta-plant-panel")) {
    customElements.define("eta-plant-panel", EtaPlantPanel);
  }

  if (!customElements.get("eta-plant-card-editor")) {
    customElements.define("eta-plant-card-editor", EtaPlantCardEditor);
  }

  if (!customElements.get("eta-plant-card")) {
    customElements.define("eta-plant-card", EtaPlantCard);
    window.customCards = window.customCards || [];
    window.customCards.push({
      type: "eta-plant-card",
      name: tx(langOf(document.documentElement.lang || navigator.language), "ETA Anlage", "ETA Plant", "Impianto ETA"),
      description: "Übersicht der ETA-Heizanlage mit Live-Werten und Bedienung.",
    });
  }
})();
