"""Exercise the sidebar panel lifecycle with a stub DOM and WebSocket."""

import json
from pathlib import Path

import pytest
import quickjs

PANEL_SCRIPT = (
    Path(__file__).parents[3]
    / "custom_components/eta_webservices/plant_card/www/eta-plant-card.js"
)

DOM = """
globalThis.HTMLElement = class {
  attachShadow() {
    const menu = {};
    const bar = {
      html: "",
      insertAdjacentHTML(position, html) { this.html += html; },
      querySelectorAll() { return [{ remove: () => { this.html = ""; } }]; },
    };
    const gear = { addEventListener() {} };
    const body = {
      innerHTML: "",
      classList: { add() {} },
      appendChild(element) { this.child = element; },
      replaceChildren() { this.innerHTML = ""; this.child = undefined; },
      querySelector(selector) {
        if (selector !== ".retry" || !this.innerHTML.includes('class="retry"')) return null;
        return { addEventListener: (event, listener) => { this.retry = listener; } };
      },
    };
    this.shadowRoot = {
      body, bar,
      querySelector(selector) {
        if (selector === ".settings" && bar.html.includes('class="gear settings"')) return gear;
        return { "ha-menu-button": menu, ".bar": bar, ".body": body }[selector] || null;
      },
    };
  }
};

const elements = new Map();
globalThis.customElements = {
  get: (name) => elements.get(name),
  define: (name, klass) => elements.set(name, klass),
};
globalThis.window = {};
globalThis.document = {
  documentElement: { lang: "en" },
  createElement(tag) {
    if (tag !== "eta-plant-card" && tag !== "eta-entity-editor") throw new Error(tag);
    return { tag, setConfig(config) { this.config = config; }, addEventListener() {} };
  },
};
"""

PANEL = """
const readyListeners = new Set();
const connection = {
  connected: false,
  addEventListener(type, listener) { if (type === "ready") readyListeners.add(listener); },
  removeEventListener(type, listener) { if (type === "ready") readyListeners.delete(listener); },
  ready() {
    this.connected = true;
    for (const listener of [...readyListeners]) listener(this);
  },
};
const requests = [];
const hass = {
  connection,
  user: { is_admin: true },
  callWS(message) {
    return new Promise((resolve, reject) => requests.push({ message, resolve, reject }));
  },
};
const panel = new (customElements.get("eta-plant-panel"))();
panel.hass = hass;
panel.panel = { config: { entry_id: "plant" } };
function attach() {
  panel.isConnected = true;
  panel.connectedCallback();
}
function detach() {
  panel.isConnected = false;
  panel.disconnectedCallback();
}
function hasGear() {
  return Boolean(panel.shadowRoot.querySelector(".settings"));
}
const stored = {
  title: "My ETA", snow: false, order: ["buffer", "boiler"],
  top: { buffer: ["charge", "status"] },
};
"""


@pytest.fixture
def js():
    """Load the real custom element with the browser APIs it uses in these tests."""
    context = quickjs.Context()
    context.eval(DOM)
    context.eval(PANEL_SCRIPT.read_text(encoding="utf-8"))
    context.eval(PANEL)
    return context


def _settle(js):
    while js.execute_pending_job():
        pass


def test_panel_waits_for_connection_and_renders_saved_settings(js):
    """Start the read on reconnect and render the saved preferences."""
    js.eval("attach();")
    assert js.eval("requests.length") == 0
    assert js.eval('panel.shadowRoot.body.innerHTML.includes("Loading plant settings")')
    assert not js.eval("hasGear() || Boolean(panel.shadowRoot.body.child)")

    js.eval("connection.ready(); panel.hass = hass;")
    assert json.loads(js.eval("JSON.stringify(requests[0].message)")) == {
        "type": "eta_webservices/panel_config",
        "entry_id": "plant",
    }
    js.eval("requests[0].resolve(stored);")
    _settle(js)

    assert js.eval("hasGear()")
    assert js.eval("panel.shadowRoot.bar.html.includes('mdi:account-group')")
    assert js.eval(
        "JSON.stringify(panel.shadowRoot.body.child.config) === "
        'JSON.stringify({ ...stored, entry: "plant" })'
    )
    assert js.eval("readyListeners.size") == 0
    js.eval("connection.ready(); panel.hass = hass;")
    assert js.eval("requests.length") == 1


@pytest.mark.parametrize("early_ready", [False, True])
def test_panel_recovers_when_settings_read_loses_connection(js, early_ready):
    """Recover whether ready fires before or after the read rejects."""
    js.eval("connection.connected = true; attach(); connection.connected = false;")
    if early_ready:
        js.eval("connection.ready();")
        assert js.eval("requests.length") == 1
    js.eval('requests[0].reject(new Error("Connection lost"));')
    _settle(js)
    if not early_ready:
        assert js.eval("requests.length") == 1
        js.eval("connection.ready();")
    assert js.eval("requests.length") == 2
    assert not js.eval("hasGear() || Boolean(panel.shadowRoot.body.child)")

    js.eval("requests[1].resolve(stored);")
    _settle(js)
    assert js.eval("panel.shadowRoot.body.child.config.title") == "My ETA"
    assert js.eval("hasGear()")


@pytest.mark.parametrize(
    "complete_read",
    ['requests[0].reject(new Error("Server error"))', "requests[0].resolve(null)"],
    ids=["server-error", "invalid-settings"],
)
def test_panel_retry_after_failed_read_can_load_empty_settings(js, complete_read):
    """Keep settings closed after failure and accept a confirmed empty response."""
    js.eval('hass.locale = { language: "de" }; connection.connected = true; attach();')
    js.eval(complete_read)
    _settle(js)
    assert js.eval(
        'panel.shadowRoot.body.innerHTML.includes("konnten nicht geladen werden")'
    )
    assert js.eval('panel.shadowRoot.body.innerHTML.includes("Erneut versuchen")')
    assert not js.eval("hasGear() || Boolean(panel.shadowRoot.body.child)")
    js.eval("panel._openSettings(); panel.hass = hass;")
    assert js.eval("requests.length") == 1

    js.eval("panel.shadowRoot.body.retry();")
    assert js.eval("requests.length") == 2
    js.eval("requests[1].resolve({});")
    _settle(js)
    assert json.loads(
        js.eval("JSON.stringify(panel.shadowRoot.body.child.config)")
    ) == {"entry": "plant"}
    assert js.eval("hasGear()")


def test_panel_ignores_a_late_response_after_detaching(js):
    """Clean up the listener and discard a response from the previous mount."""
    js.eval("connection.connected = true; attach(); detach();")
    assert js.eval("readyListeners.size") == 0
    js.eval("connection.ready();")
    assert js.eval("requests.length") == 1

    js.eval('attach(); requests[0].resolve({ title: "Old title" });')
    _settle(js)
    assert not js.eval("hasGear() || Boolean(panel.shadowRoot.body.child)")

    js.eval("requests[1].resolve(stored);")
    _settle(js)
    assert js.eval("panel.shadowRoot.body.child.config.title") == "My ETA"


def test_entity_editor_uses_saved_panel_language(js):
    """Pass the loaded language to the standalone editor."""
    js.eval("""
      customElements.define("eta-entity-editor", class {});
      panel.panel = { config: { entry_id: "plant", mode: "entities" } };
      attach();
      connection.ready();
      requests[0].resolve({ language: "it" });
    """)
    _settle(js)
    assert js.eval("panel.shadowRoot.body.child.tag") == "eta-entity-editor"
    assert js.eval("panel.shadowRoot.body.child.language") == "it"
    assert not js.eval("hasGear()")


def test_user_management_tracks_admin_status(js):
    """Show the account button only when Home Assistant reports an admin."""
    js.eval("""
      panel.hass = { ...hass, user: { is_admin: false } };
      attach();
      connection.ready();
      requests[0].resolve({});
    """)
    _settle(js)
    assert not js.eval("panel.shadowRoot.bar.html.includes('manage-users')")
    js.eval("panel._openUsers();")
    assert js.eval("requests.length") == 1
    js.eval("panel.hass = hass;")
    assert js.eval("panel.shadowRoot.bar.html.includes('manage-users')")
    js.eval("panel.hass = { ...hass, user: { is_admin: false } };")
    assert not js.eval("panel.shadowRoot.bar.html.includes('manage-users')")


@pytest.fixture
def card(js):
    """Use the real card rendering and subscription lifecycle with a minimal canvas."""
    js.eval("""
      const subscriptions = [];
      const stopped = [];
      const cleared = [];
      globalThis.clearTimeout = (timer) => cleared.push(timer);
      connection.subscribeMessage = (send, message) => new Promise((resolve) => {
        subscriptions.push({ send, message, resolve });
      });
      const canvas = {
        querySelectorAll() { return []; },
        querySelector() { return null; },
      };
      const card = new (customElements.get("eta-plant-card"))();
      card.shadowRoot = {
        set innerHTML(value) { this.box = { innerHTML: "" }; },
        querySelector(selector) {
          if (selector === ".cv") return canvas;
          if (selector === ".pg.stats .stw" && canvas.innerHTML.includes('class="stw"')) return this.box;
          return null;
        },
        contains(element) { return element === this.box; },
        replaceChildren() { this.box = null; canvas.innerHTML = ""; },
      };
      card._ro = {};
      card._update = card._fit = card._snowSync = () => {};
      window.innerWidth = 390;
      card.setConfig({entry: "plant"});
      card.isConnected = true;
      card.hass = { ...hass, states: {}, language: "en" };
      const both = { control: true, analytics: true };
      const neither = { control: false, analytics: false };
      const plant = {
        entry_id: "plant", read_only: true,
        blocks: [{ id: "a", type: "boiler", roles: {}, entities: [] }],
        tab_visibility: neither,
      };
      requests[0].resolve([plant]);
    """)
    _settle(js)
    assert js.eval("card._built")
    assert js.eval("subscriptions[0].message.entry_id") == "plant"
    return js


def test_live_card_visibility(card):
    """Build only visible pages, retain valid selection and cancel delayed writes."""
    assert 'class="pg plant' in card.eval("canvas.innerHTML")
    assert 'class="tabs"' not in card.eval("canvas.innerHTML")
    assert 'class="pg ctl' not in card.eval("canvas.innerHTML")
    assert 'class="pg stats' not in card.eval("canvas.innerHTML")
    card.eval("subscriptions[0].send(both);")
    assert ">Operation</button>" in card.eval("canvas.innerHTML")
    assert ">Analytics</button>" in card.eval("canvas.innerHTML")
    card.eval("""
      card._tab = "ctl";
      subscriptions[0].send({control: true, analytics: false});
      card.setConfig({entry: "plant", title: "Customized"});
    """)
    assert card.eval("card._tab") == "ctl"
    assert 'class="pg stats' not in card.eval("canvas.innerHTML")
    card.eval("card._shTimer = { test: 42 }; subscriptions[0].send(neither);")
    assert card.eval("card._tab") == "plant"
    assert card.eval("cleared.includes(42)")
    card.eval("card._loadStats();")
    _settle(card)
    assert card.eval("requests.length") == 1


def test_analytics_revoked_while_loading(card):
    """A late Analytics response cannot repopulate a hidden tab's cache."""
    card.eval('card._tab = "stats"; subscriptions[0].send(both);')
    assert card.eval("requests[1].message.type") == "eta_webservices/analytics"
    card.eval("subscriptions[0].send(neither); requests[1].resolve({costs: []});")
    _settle(card)
    assert card.eval("card._tab") == "plant"
    assert card.eval("card._stats === null")


def test_card_keeps_equipment_rules_and_plant_fallback(card):
    """Permission alone cannot create controls and missing visibility shows Plant."""
    card.eval("""
      card._topo.blocks = [];
      subscriptions[0].send(both);
    """)
    assert 'class="pg ctl' not in card.eval("canvas.innerHTML")
    assert 'class="pg stats' in card.eval("canvas.innerHTML")
    card.eval("""
      delete card._topo.tab_visibility;
      card._tab = "stats";
      card._build();
    """)
    assert card.eval("card._tab") == "plant"
    assert 'class="tabs"' not in card.eval("canvas.innerHTML")
    assert card.eval("requests.length") == 1


def test_in_progress_mode_change_survives_rebuild(card):
    """An already submitted mode change finishes on the original connection."""
    card.eval("""
      const writes = [];
      const button = { isConnected: true, classList: { add() {}, remove() {} } };
      globalThis.setTimeout = () => {};
      card._hass.callService = async (domain, action, data) => writes.push(data.entity_id);
      card._call(button, "switch.auto", "turn_on", ["switch.heat"]);
      button.isConnected = false;
      card._hass = { ...card._hass, callService: () => writes.push("wrong session") };
    """)
    _settle(card)
    assert json.loads(card.eval("JSON.stringify(writes)")) == [
        "switch.heat",
        "switch.auto",
    ]


def test_card_ignores_old_subscription(card):
    """Detach before acknowledgement, reconnect, and ignore old events."""
    card.eval("""
      card.isConnected = false;
      card.disconnectedCallback();
      card.isConnected = true;
      card.connectedCallback();
      subscriptions[0].resolve(() => stopped.push(0));
      subscriptions[1].resolve(() => stopped.push(1));
      subscriptions[1].send(both);
      subscriptions[0].send(neither);
    """)
    _settle(card)
    assert card.eval("JSON.stringify(stopped)") == "[0]"
    assert ">Operation</button>" in card.eval("canvas.innerHTML")
    card.eval("card.setConfig({ entry: 'other' }); subscriptions[1].send(both);")
    _settle(card)
    assert card.eval("JSON.stringify(stopped)") == "[0,1]"
    assert card.eval("canvas.innerHTML") == ""
