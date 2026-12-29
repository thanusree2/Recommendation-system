const API_BASE = "/api/v1";
const TOKEN_KEY = "aarogya_marg_token";
const CONVERSATION_KEY = "aarogya_marg_conversation";
const SVG_NS = "http://www.w3.org/2000/svg";

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

const els = {
  searchForm: $("#search-form"),
  queryInput: $("#query-input"),
  searchSubmit: $("#search-submit"),
  searchHint: $("#search-hint"),
  apiState: $("#api-state"),
  apiStateText: $("#api-state-text"),
  statHospitals: $("#stat-hospitals"),
  statDoctors: $("#stat-doctors"),
  statCpu: $("#stat-cpu"),
  boardNote: $("#board-note"),
  matches: $("#matches"),
  matchesTitle: $("#matches-title"),
  compareBadges: $("#compare-badges"),
  matchesSummary: $("#matches-summary"),
  matchesGroups: $("#matches-groups"),
  matchesDisclaimer: $("#matches-disclaimer"),
  directorySearch: $("#directory-search"),
  directoryTabs: $("#directory-tabs"),
  directoryGrid: $("#directory-grid"),
  directoryEmpty: $("#directory-empty"),
  directoryClear: $("#directory-clear"),
  directorySummary: $("#directory-summary"),
  chatMessages: $("#chat-messages"),
  chatForm: $("#chat-form"),
  chatInput: $("#chat-input"),
  chatSend: $("#chat-send"),
  chatSendLabel: $("#chat-send span"),
  chatProvider: $("#chat-provider"),
  chatSafety: $("#chat-safety"),
  newChatButton: $("#new-chat-button"),
  accountButton: $("#account-button"),
  signoutButton: $("#signout-button"),
  visitsButton: $("#visits-button"),
  visitCount: $("#visit-count"),
  authDialog: $("#auth-dialog"),
  authClose: $("#auth-close"),
  authTitle: $("#auth-title"),
  authLede: $("#auth-lede"),
  loginForm: $("#login-form"),
  registerForm: $("#register-form"),
  loginEmail: $("#login-email"),
  loginPassword: $("#login-password"),
  loginError: $("#login-error"),
  loginSubmit: $("#login-submit"),
  registerName: $("#register-name"),
  registerEmail: $("#register-email"),
  registerPassword: $("#register-password"),
  registerError: $("#register-error"),
  registerSubmit: $("#register-submit"),
  visitsDialog: $("#visits-dialog"),
  visitsClose: $("#visits-close"),
  visitsList: $("#visits-list"),
  visitsEmpty: $("#visits-empty"),
  visitsError: $("#visits-error"),
  toast: $("#toast"),
};

const authTabs = $$("[data-auth-tab]", els.authDialog);
let toastTimer = null;

const state = {
  token: storageGet(TOKEN_KEY),
  user: null,
  facilities: [],
  doctors: [],
  specialties: [],
  directoryLoaded: false,
  directoryError: null,
  directoryFilter: "all",
  directoryQuery: "",
  performance: null,
  appointments: [],
  conversationId: parseConversationId(storageGet(CONVERSATION_KEY)),
  lastChatProvider: null,
  chatLoading: false,
  searchLoading: false,
  pendingIntent: null,
};

const boardParts = {
  offline: false,
  directory: null,
  performance: null,
};

const MATCH_GROUPS = [
  { key: "places", title: "Places to go", types: ["hospital", "clinic"] },
  { key: "doctors", title: "Doctors to see", types: ["doctor"] },
  { key: "watch", title: "Watch first", types: ["video"] },
  { key: "learn", title: "Read & try", types: ["article", "nutrition", "fitness", "other"] },
];

const TYPE_LABELS = {
  hospital: "Hospital",
  clinic: "Clinic",
  doctor: "Doctor",
  video: "Video",
  article: "Article",
  nutrition: "Nutrition",
  fitness: "Fitness",
  other: "Resource",
  resource: "Resource",
};

class ApiError extends Error {
  constructor(message, status = 0, payload = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.payload = payload;
  }
}

function storageGet(key) {
  try {
    return window.localStorage.getItem(key);
  } catch (error) {
    return null;
  }
}

function storageSet(key, value) {
  try {
    window.localStorage.setItem(key, String(value));
  } catch (error) {
    return;
  }
}

function storageRemove(key) {
  try {
    window.localStorage.removeItem(key);
  } catch (error) {
    return;
  }
}

function parseConversationId(value) {
  const id = Number(value);
  return Number.isInteger(id) && id > 0 ? id : null;
}

function setText(target, text) {
  if (!target) return;
  target.textContent = text == null ? "" : String(text);
}

function appendChildren(parent, children) {
  children.flat(Infinity).forEach((child) => {
    if (child === null || child === undefined || child === false) return;
    if (child instanceof Node) {
      parent.append(child);
    } else {
      parent.append(document.createTextNode(String(child)));
    }
  });
}

function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  Object.entries(props || {}).forEach(([key, value]) => {
    if (value === null || value === undefined || value === false) return;
    if (key === "class") {
      node.className = value;
    } else if (key === "text") {
      node.textContent = String(value);
    } else if (key === "dataset") {
      Object.assign(node.dataset, value);
    } else if (key === "attrs") {
      Object.entries(value).forEach(([attr, attrValue]) => {
        if (attrValue === null || attrValue === undefined || attrValue === false) return;
        node.setAttribute(attr, attrValue === true ? "" : String(attrValue));
      });
    } else if (key === "on") {
      Object.entries(value).forEach(([eventName, handler]) => {
        node.addEventListener(eventName, handler);
      });
    } else if (key in node) {
      node[key] = value;
    } else {
      node.setAttribute(key, value === true ? "" : String(value));
    }
  });
  appendChildren(node, children);
  return node;
}

function makeIcon(name, className = "icon") {
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("class", className);
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("focusable", "false");
  const use = document.createElementNS(SVG_NS, "use");
  use.setAttribute("href", `#i-${name}`);
  svg.append(use);
  return svg;
}

function makeButton(label, options = {}) {
  const { variant = "button", iconName = null, onClick = null, type = "button" } = options;
  const button = h("button", { type, class: variant });
  if (iconName) button.append(makeIcon(iconName));
  button.append(h("span", { text: label }));
  if (onClick) button.addEventListener("click", onClick);
  return button;
}

function extractErrorMessage(data, status) {
  if (data && typeof data === "object") {
    const detail = data.detail;
    if (typeof detail === "string" && detail.trim()) return detail;
    if (Array.isArray(detail)) {
      const message = detail
        .map((item) => (item && typeof item === "object" && item.msg ? item.msg : String(item)))
        .filter(Boolean)
        .join("; ");
      if (message) return message;
    }
    if (detail && typeof detail === "object" && typeof detail.message === "string") {
      return detail.message;
    }
    if (typeof data.message === "string" && data.message.trim()) return data.message;
  }
  if (typeof data === "string" && data.trim()) return data;
  return `Request failed (${status}).`;
}

async function api(path, options = {}) {
  const { method = "GET", body, auth = true } = options;
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (auth && state.token) headers.Authorization = `Bearer ${state.token}`;

  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (error) {
    throw new ApiError(
      "Cannot reach the backend. Start the API with run-api.ps1, then try again.",
      0,
    );
  }

  let data = null;
  if (response.status !== 204) {
    const text = await response.text();
    if (text) {
      try {
        data = JSON.parse(text);
      } catch (error) {
        data = text;
      }
    }
  }

  if (!response.ok) {
    throw new ApiError(extractErrorMessage(data, response.status), response.status, data);
  }
  return data;
}

function setToken(token) {
  state.token = token || null;
  if (state.token) {
    storageSet(TOKEN_KEY, state.token);
  } else {
    storageRemove(TOKEN_KEY);
  }
}

function isSignedIn() {
  return Boolean(state.token && state.user);
}

function userDisplayName() {
  if (!state.user) return "";
  return (state.user.full_name || "").trim() || state.user.email || "";
}

function setApiState(mode) {
  const labels = { online: "API online", offline: "API offline", connecting: "Connecting" };
  els.apiState.dataset.state = mode;
  setText(els.apiStateText, labels[mode] || "Checking");
  if (mode === "online") {
    els.apiState.title = "Backend connection is healthy";
  } else if (mode === "offline") {
    els.apiState.title = "Cannot reach the backend";
  } else {
    els.apiState.title = "Checking the backend connection";
  }
}

function renderBoardNote() {
  if (boardParts.offline) {
    setText(els.boardNote, "Backend offline. Start the API with run-api.ps1, then refresh.");
    return;
  }
  const parts = [boardParts.directory, boardParts.performance].filter(Boolean);
  setText(
    els.boardNote,
    parts.length ? `${parts.join(" · ")}.` : "Loading the directory and measured benchmark…",
  );
}

async function loadHealth() {
  setApiState("connecting");
  try {
    await api("/health", { auth: false });
    boardParts.offline = false;
    setApiState("online");
  } catch (error) {
    boardParts.offline = true;
    setApiState("offline");
  }
  renderBoardNote();
}

function formatMs(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return `${number < 10 ? number.toFixed(2) : number.toFixed(1)} ms`;
}

function formatCount(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return String(value);
  return new Intl.NumberFormat().format(number);
}

async function loadPerformance() {
  try {
    const performance = await api("/engine/performance", { auth: false });
    state.performance = performance;
    if (!performance.available) {
      setText(els.statCpu, "—");
      boardParts.performance = "No benchmark artifact yet";
      renderBoardNote();
      return;
    }

    const rows = Array.isArray(performance.rows) ? performance.rows : [];
    const cpu = rows.find(
      (row) => String(row.device).toLowerCase() === "cpu" && Number.isFinite(Number(row.total_ms)),
    );
    const gpu = rows.find(
      (row) => String(row.device).toLowerCase() === "cuda" && Number.isFinite(Number(row.total_ms)),
    );

    if (!cpu) {
      setText(els.statCpu, "—");
      boardParts.performance = "CPU benchmark row is missing";
      renderBoardNote();
      return;
    }

    setText(els.statCpu, formatMs(cpu.total_ms));
    let note = `CPU top-k benchmark ${formatMs(cpu.total_ms)}`;
    if (cpu.n) note += ` at n=${formatCount(cpu.n)}`;
    if (performance.gpu_available && gpu) {
      note += ` · CUDA ${formatMs(gpu.total_ms)}`;
    } else {
      note += " · CUDA unavailable on this host";
    }
    boardParts.performance = note;
  } catch (error) {
    setText(els.statCpu, "—");
    boardParts.performance = "Benchmark data unavailable";
  }
  renderBoardNote();
}

function typeLabel(type) {
  const key = String(type || "resource").toLowerCase();
  if (TYPE_LABELS[key]) return TYPE_LABELS[key];
  return key
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function initials(name) {
  const letters = String(name || "")
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0])
    .join("")
    .toUpperCase();
  return letters || "•";
}

function baseDirectorySummary() {
  const placeWord = state.facilities.length === 1 ? "place" : "places";
  const doctorWord = state.doctors.length === 1 ? "doctor" : "doctors";
  const specialtyWord = state.specialties.length === 1 ? "specialty" : "specialties";
  return `${state.facilities.length} ${placeWord} · ${state.doctors.length} ${doctorWord} across ${state.specialties.length} ${specialtyWord}.`;
}

function setDirectoryFilter(filter) {
  state.directoryFilter = filter;
  $$("[data-filter]", els.directoryTabs).forEach((button) => {
    const active = button.dataset.filter === filter;
    button.classList.toggle("is-active", active);
    button.setAttribute("aria-selected", active ? "true" : "false");
  });
}

function directoryFacilityMatches(facility, query) {
  if (!query) return true;
  const haystack = [
    facility.name,
    facility.resource_type,
    facility.city,
    facility.state,
    facility.country,
    facility.address,
  ]
    .filter(Boolean)
    .join(" ")
    .toLowerCase();
  return haystack.includes(query);
}

function directoryDoctorMatches(doctor, query) {
  if (!query) return true;
  const affiliationText = (doctor.affiliations || [])
    .map((item) => [item.facility && item.facility.name, item.department, item.role].filter(Boolean).join(" "))
    .join(" ");
  const haystack = [
    doctor.name,
    doctor.specialty,
    doctor.summary,
    doctor.city,
    doctor.state,
    doctor.country,
    affiliationText,
  ]
    .filter(Boolean)
    .join(" ")
    .toLowerCase();
  return haystack.includes(query);
}

function buildEmptyState(mark, title, text, extraClass = "") {
  return h(
    "div",
    { class: `empty-state${extraClass ? ` ${extraClass}` : ""}` },
    h("span", { class: "empty-state__mark", text: mark }),
    h("h3", { text: title }),
    h("p", { text }),
  );
}

function buildDirectoryError() {
  return buildEmptyState(
    "!",
    "The directory is offline.",
    "The website could not load places and doctors. Start the backend with run-api.ps1, then refresh this page.",
  );
}

function renderDirectory() {
  els.directoryGrid.replaceChildren();

  if (state.directoryError) {
    els.directoryEmpty.hidden = true;
    els.directoryGrid.append(buildDirectoryError());
    setText(els.directorySummary, "Directory unavailable. Start the API and refresh.");
    return;
  }

  if (!state.directoryLoaded) return;

  const query = state.directoryQuery.trim().toLowerCase();
  const filter = state.directoryFilter;
  const facilities = state.facilities.filter((facility) => {
    if (filter === "doctor") return false;
    if (filter !== "all" && facility.resource_type !== filter) return false;
    return directoryFacilityMatches(facility, query);
  });
  const doctors = state.doctors.filter((doctor) => {
    if (filter === "hospital") return false;
    return directoryDoctorMatches(doctor, query);
  });

  const results = [];
  facilities.forEach((facility) => results.push({ kind: "facility", data: facility }));
  doctors.forEach((doctor) => results.push({ kind: "doctor", data: doctor }));

  results.forEach((entry, index) => {
    const card =
      entry.kind === "facility"
        ? renderFacilityCard(entry.data, index)
        : renderDoctorCard(entry.data, index);
    els.directoryGrid.append(card);
  });

  els.directoryEmpty.hidden = results.length > 0;
  const total = state.facilities.length + state.doctors.length;
  if (query || filter !== "all") {
    setText(els.directorySummary, `Showing ${results.length} of ${total} directory entries.`);
  } else {
    setText(els.directorySummary, baseDirectorySummary());
  }
}

function renderFacilityCard(facility, index) {
  const type = String(facility.resource_type || "hospital").toLowerCase();
  const card = h("article", { class: "directory-card place-card" });
  card.style.setProperty("--delay", `${Math.min(index * 28, 280)}ms`);

  const countBits = [typeLabel(type)];
  if (Number(facility.doctor_count) > 0) {
    countBits.push(`${facility.doctor_count} doctor${Number(facility.doctor_count) === 1 ? "" : "s"}`);
  }
  if (facility.accepting_new_patients === true) countBits.push("Accepting new patients");

  const mark = h("span", {
    class: `place-card__mark${type === "clinic" ? " place-card__mark--clinic" : ""}`,
    text: initials(facility.name),
  });
  const heading = h(
    "div",
    { class: "place-card__title" },
    h("h3", { text: facility.name || "Unnamed facility" }),
    h("span", { class: "place-card__count", text: countBits.join(" · ") }),
  );
  card.append(h("div", { class: "place-card__head" }, mark, heading));
  card.append(
    h("p", {
      class: "place-card__address",
      text: facility.address || "Address not listed in the demo directory.",
    }),
  );

  const location = [facility.city, facility.state, facility.country].filter(Boolean).join(", ");
  if (location) {
    card.append(h("p", { class: "meta-line" }, makeIcon("pin"), h("span", { text: location })));
  }

  card.append(
    h(
      "div",
      { class: "directory-card__actions" },
      h("span", { class: "demo-tag", text: "Synthetic place" }),
      createVisitButton({ kind: "facility", id: facility.id, name: facility.name }),
    ),
  );
  return card;
}

function renderDoctorCard(doctor, index) {
  const card = h("article", { class: "directory-card doctor-card" });
  card.style.setProperty("--delay", `${Math.min(index * 28, 280)}ms`);

  card.append(h("span", { class: "doctor-avatar", text: initials(doctor.name) }));

  const body = h(
    "div",
    { class: "doctor-card__body" },
    h("h3", { text: doctor.name || "Unnamed doctor" }),
    h("p", { class: "doctor-card__specialty", text: doctor.specialty || "General physician" }),
    h("p", {
      class: "doctor-card__summary",
      text: doctor.summary || "Profile summary is not available in the demo directory.",
    }),
  );
  card.append(body);

  const affiliations = Array.isArray(doctor.affiliations) ? doctor.affiliations : [];
  const primary = affiliations.find((item) => item.is_primary) || affiliations[0];
  const metaBits = [];
  if (doctor.city) metaBits.push(doctor.city);
  if (primary && primary.facility && primary.facility.name) {
    metaBits.push(`at ${primary.facility.name}`);
  }
  if (doctor.accepting_new_patients === true) metaBits.push("Accepting new patients");
  if (metaBits.length) {
    card.append(
      h("p", { class: "meta-line" }, makeIcon("pin"), h("span", { text: metaBits.join(" · ") })),
    );
  }

  card.append(
    h(
      "div",
      { class: "directory-card__actions" },
      h("span", { class: "demo-tag", text: "Synthetic clinician" }),
      createVisitButton({ kind: "doctor", id: doctor.id, name: doctor.name }),
    ),
  );
  return card;
}

async function loadDirectory() {
  try {
    const [facilityResponse, doctorResponse, specialtyResponse] = await Promise.all([
      api("/directory/facilities", { auth: false }),
      api("/directory/doctors?limit=100", { auth: false }),
      api("/directory/specialties", { auth: false }),
    ]);

    state.facilities = Array.isArray(facilityResponse.items) ? facilityResponse.items : [];
    state.doctors = Array.isArray(doctorResponse.items) ? doctorResponse.items : [];
    state.specialties = Array.isArray(specialtyResponse.items) ? specialtyResponse.items : [];
    state.directoryLoaded = true;
    state.directoryError = null;

    const hospitalCount = state.facilities.filter(
      (facility) => facility.resource_type === "hospital",
    ).length;
    setText(els.statHospitals, hospitalCount);
    setText(els.statDoctors, state.doctors.length);
    boardParts.directory = `${hospitalCount} hospitals and ${state.doctors.length} doctors in the demo directory`;
    renderDirectory();
  } catch (error) {
    state.directoryLoaded = false;
    state.directoryError = error.message;
    boardParts.directory = "Directory unavailable";
    renderDirectory();
  }
  renderBoardNote();
}

function visitKey(kind, id) {
  return `${kind}:${id}`;
}

function visitKeyFromAppointment(appointment) {
  if (appointment.doctor_id != null) return visitKey("doctor", appointment.doctor_id);
  if (appointment.resource_id != null) return visitKey("facility", appointment.resource_id);
  if (appointment.facility_id != null) return visitKey("facility", appointment.facility_id);
  return null;
}

function isVisitSaved(key) {
  return state.appointments.some(
    (appointment) => appointment.status === "planned" && visitKeyFromAppointment(appointment) === key,
  );
}

function createVisitButton(provider) {
  const { kind, id, name } = provider;
  const key = visitKey(kind, id);
  const button = h("button", {
    type: "button",
    class: "button button--subtle",
    dataset: {
      visitKey: key,
      visitKind: kind,
      visitId: String(id),
      visitName: name || "",
    },
  });
  button.append(makeIcon("bookmark"), h("span", { class: "visit-btn-label", text: "Add to visit list" }));
  button.addEventListener("click", () => handleVisitClick(button));
  syncVisitButton(button);
  return button;
}

function syncVisitButton(button) {
  const saved = isVisitSaved(button.dataset.visitKey);
  button.classList.toggle("button--saved", saved);
  button.classList.toggle("button--subtle", !saved);
  button.setAttribute("aria-pressed", saved ? "true" : "false");
  const label = $(".visit-btn-label", button);
  if (label) label.textContent = saved ? "In visit list" : "Add to visit list";
  const iconUse = $("use", button);
  if (iconUse) iconUse.setAttribute("href", saved ? "#i-check" : "#i-bookmark");
}

function syncVisitButtons() {
  $$("[data-visit-key]", document).forEach((button) => syncVisitButton(button));
}

async function addVisitFromKey(key, name = "") {
  const [kind, idText] = String(key).split(":");
  const id = Number(idText);
  if (!Number.isInteger(id) || id <= 0) {
    throw new ApiError("This item could not be added to your visit list.");
  }

  let payload;
  if (kind === "doctor") {
    payload = { doctor_id: id };
  } else {
    const facility = state.facilities.find((item) => item.id === id);
    payload = {
      resource_id: id,
      provider_name: (name || (facility && facility.name) || "Saved place").trim(),
    };
  }

  const appointment = await api("/appointments", { method: "POST", body: payload });
  state.appointments = [
    appointment,
    ...state.appointments.filter((item) => item.id !== appointment.id),
  ];
  updateVisitUI();
  return appointment;
}

async function handleVisitClick(button) {
  const { visitKey: key, visitName: name } = button.dataset;
  if (isVisitSaved(key)) {
    openVisitsDialog();
    return;
  }

  if (!isSignedIn()) {
    state.pendingIntent = { kind: "visit", visitKey: key, visitName: name };
    openAuthDialog("login", "Sign in to save this to your visit list.");
    return;
  }

  button.disabled = true;
  try {
    await addVisitFromKey(key, name);
    showToast("Added to your visit list.");
  } catch (error) {
    if (error.status === 401) {
      clearSession();
      state.pendingIntent = { kind: "visit", visitKey: key, visitName: name };
      openAuthDialog("login", "Your session ended. Sign in again to save this.");
    } else {
      showToast(error.message, { error: true });
    }
  } finally {
    button.disabled = false;
  }
}

function formatDate(value) {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

function renderVisits() {
  hideFormError(els.visitsError);
  els.visitsList.replaceChildren();

  if (!state.appointments.length) {
    els.visitsEmpty.hidden = false;
    return;
  }

  els.visitsEmpty.hidden = true;
  state.appointments.forEach((appointment) => {
    els.visitsList.append(renderVisitCard(appointment));
  });
}

function renderVisitCard(appointment) {
  const info = h("div");
  info.append(h("h3", { text: appointment.provider_name || "Saved provider" }));

  const metaBits = [
    appointment.specialty,
    appointment.facility_name,
    formatDate(appointment.scheduled_at),
  ].filter(Boolean);
  if (metaBits.length) {
    info.append(h("p", { class: "visit-card__meta", text: metaBits.join(" · ") }));
  }
  if (appointment.notes) {
    info.append(h("p", { class: "visit-card__meta", text: appointment.notes }));
  }

  const statusClass =
    appointment.status === "completed"
      ? " visit-card__status--completed"
      : appointment.status === "cancelled"
        ? " visit-card__status--cancelled"
        : "";
  const status = h("span", {
    class: `visit-card__status${statusClass}`,
    text: appointment.status,
  });

  const actions = h("div", { class: "visit-card__actions" });
  if (appointment.status === "planned") {
    actions.append(
      makeButton("Mark done", {
        variant: "button button--subtle",
        iconName: "check",
        onClick: () => changeVisit(appointment.id, { status: "completed" }),
      }),
    );
  }
  actions.append(
    makeButton("Remove", {
      variant: "button button--subtle",
      iconName: "close",
      onClick: () => removeVisit(appointment),
    }),
  );

  return h("article", { class: "visit-card" }, info, status, actions);
}

function showVisitsError(message) {
  setText(els.visitsError, message);
  els.visitsError.hidden = false;
}

function handleVisitActionError(error) {
  if (error.status === 401) {
    if (els.visitsDialog.open) els.visitsDialog.close();
    clearSession();
    openAuthDialog("login", "Your session ended. Sign in again to manage your visit list.");
    return;
  }
  showVisitsError(error.message);
  showToast(error.message, { error: true });
}

async function changeVisit(id, payload) {
  hideFormError(els.visitsError);
  try {
    const updated = await api(`/appointments/${id}`, { method: "PATCH", body: payload });
    state.appointments = state.appointments.map((item) => (item.id === id ? updated : item));
    updateVisitUI();
    showToast(payload.status === "completed" ? "Marked as done." : "Visit updated.");
  } catch (error) {
    handleVisitActionError(error);
  }
}

async function removeVisit(appointment) {
  const label = appointment.provider_name || "this provider";
  if (!window.confirm(`Remove “${label}” from your visit list?`)) return;
  hideFormError(els.visitsError);
  try {
    await api(`/appointments/${appointment.id}`, { method: "DELETE" });
    state.appointments = state.appointments.filter((item) => item.id !== appointment.id);
    updateVisitUI();
    showToast("Removed from your visit list.");
  } catch (error) {
    handleVisitActionError(error);
  }
}

function updateVisitUI() {
  const plannedCount = state.appointments.filter((item) => item.status === "planned").length;
  setText(els.visitCount, plannedCount);
  els.visitsButton.hidden = !isSignedIn();
  if (els.visitsDialog.open) renderVisits();
  syncVisitButtons();
}

async function loadAppointments() {
  if (!isSignedIn()) return;
  try {
    const data = await api("/appointments");
    state.appointments = Array.isArray(data.items) ? data.items : [];
    updateVisitUI();
  } catch (error) {
    if (error.status === 401) clearSession();
  }
}

function openVisitsDialog() {
  if (!isSignedIn()) {
    openAuthDialog("login", "Sign in to see your visit list.");
    return;
  }
  renderVisits();
  if (!els.visitsDialog.open) els.visitsDialog.showModal();
  void loadAppointments();
}

function hideFormError(element) {
  if (!element) return;
  element.hidden = true;
  element.textContent = "";
}

function showFormError(element, message) {
  if (!element) return;
  element.textContent = message;
  element.hidden = false;
}

function setPlainButtonBusy(button, busy, busyLabel) {
  if (!button) return;
  if (!button.dataset.idleLabel) button.dataset.idleLabel = button.textContent.trim();
  button.disabled = busy;
  button.textContent = busy ? busyLabel : button.dataset.idleLabel;
}

function setAuthTab(tab) {
  const isRegister = tab === "register";
  authTabs.forEach((button) => {
    const active = button.dataset.authTab === tab;
    button.classList.toggle("is-active", active);
    button.setAttribute("aria-selected", active ? "true" : "false");
  });
  els.loginForm.hidden = isRegister;
  els.registerForm.hidden = !isRegister;
  setText(
    els.authTitle,
    isRegister ? "Create your care account." : "Sign in to keep your place.",
  );
  setText(
    els.authLede,
    isRegister
      ? "Create a demo account to save useful places, doctors, and assistant conversations."
      : "Search matches, assistant chats, and your visit list are saved to your account.",
  );
  hideFormError(els.loginError);
  hideFormError(els.registerError);
}

function openAuthDialog(tab = "login", message = null) {
  setAuthTab(tab);
  if (message) setText(els.authLede, message);
  if (!els.authDialog.open) els.authDialog.showModal();
  window.requestAnimationFrame(() => {
    const target = tab === "register" ? els.registerName : els.loginEmail;
    if (target) target.focus();
  });
}

function clearSession() {
  state.token = null;
  state.user = null;
  state.appointments = [];
  state.conversationId = null;
  state.lastChatProvider = null;
  state.pendingIntent = null;
  storageRemove(TOKEN_KEY);
  storageRemove(CONVERSATION_KEY);
  if (els.visitsDialog.open) els.visitsDialog.close();
  updateAccountUI();
  updateVisitUI();
  resetChatUI();
  hideChatSafety();
  updateChatProvider();
}

function updateAccountUI() {
  const signedIn = isSignedIn();
  els.accountButton.hidden = signedIn;
  els.signoutButton.hidden = !signedIn;
  els.visitsButton.hidden = !signedIn;
}

async function refreshSession() {
  try {
    const user = await api("/auth/me");
    state.user = user;
    updateAccountUI();
    updateVisitUI();
    return true;
  } catch (error) {
    if (error.status === 401) clearSession();
    return false;
  }
}

async function handleLogin(event) {
  event.preventDefault();
  hideFormError(els.loginError);
  const email = els.loginEmail.value.trim();
  const password = els.loginPassword.value;
  if (!email || !password) {
    showFormError(els.loginError, "Enter your email and password.");
    return;
  }

  const pendingBefore = state.pendingIntent;
  let tokenSet = false;
  setPlainButtonBusy(els.loginSubmit, true, "Signing in…");
  try {
    const token = await api("/auth/login", {
      method: "POST",
      body: { email, password },
      auth: false,
    });
    if (!token || !token.access_token) {
      throw new ApiError("Sign-in did not return an access token.");
    }
    setToken(token.access_token);
    tokenSet = true;
    const loaded = await refreshSession();
    if (!loaded) throw new ApiError("Signed in, but your profile could not be loaded.");
    els.loginForm.reset();
    els.authDialog.close();
    await afterAuthentication();
    const label = userDisplayName();
    showToast(label ? `Signed in as ${label}.` : "Signed in.");
  } catch (error) {
    if (tokenSet) {
      clearSession();
      state.pendingIntent = pendingBefore;
    }
    showFormError(els.loginError, error.message);
  } finally {
    setPlainButtonBusy(els.loginSubmit, false, "");
  }
}

async function handleRegister(event) {
  event.preventDefault();
  hideFormError(els.registerError);
  const fullName = els.registerName.value.trim();
  const email = els.registerEmail.value.trim();
  const password = els.registerPassword.value;
  if (!email || !password) {
    showFormError(els.registerError, "Enter your email and a password.");
    return;
  }
  if (password.length < 8) {
    showFormError(els.registerError, "Use a password of at least 8 characters.");
    return;
  }

  const pendingBefore = state.pendingIntent;
  let tokenSet = false;
  setPlainButtonBusy(els.registerSubmit, true, "Creating account…");
  try {
    await api("/auth/register", {
      method: "POST",
      body: { email, password, full_name: fullName || null },
      auth: false,
    });
    const token = await api("/auth/login", {
      method: "POST",
      body: { email, password },
      auth: false,
    });
    if (!token || !token.access_token) {
      throw new ApiError("Your account was created, but sign-in failed. Try signing in.");
    }
    setToken(token.access_token);
    tokenSet = true;
    const loaded = await refreshSession();
    if (!loaded) throw new ApiError("Account created, but your profile could not be loaded.");
    els.registerForm.reset();
    els.authDialog.close();
    await afterAuthentication();
    showToast("Account created. Welcome to Aarogya Marg.");
  } catch (error) {
    if (tokenSet) {
      clearSession();
      state.pendingIntent = pendingBefore;
    }
    showFormError(els.registerError, error.message);
  } finally {
    setPlainButtonBusy(els.registerSubmit, false, "");
  }
}

async function handleLogout() {
  try {
    await api("/auth/logout", { method: "POST" });
  } catch (error) {
    // A stateless logout still succeeds locally when the token is already gone.
  }
  clearSession();
  showToast("Signed out.");
}

async function afterAuthentication() {
  const pending = state.pendingIntent;
  state.pendingIntent = null;
  updateAccountUI();
  await Promise.allSettled([loadAppointments(), restoreConversation()]);
  updateVisitUI();
  updateChatProvider();
  if (pending) await resumePendingIntent(pending);
}

async function resumePendingIntent(intent) {
  if (intent.kind === "search") {
    els.queryInput.value = intent.query || "";
    await runSearch(intent.query || "");
    return;
  }
  if (intent.kind === "chat") {
    els.chatInput.value = intent.text || "";
    autoGrow();
    await sendChat(intent.text || "");
    return;
  }
  if (intent.kind === "visit") {
    try {
      await addVisitFromKey(intent.visitKey, intent.visitName);
      showToast("Added to your visit list.");
    } catch (error) {
      if (error.status === 401) {
        clearSession();
        state.pendingIntent = intent;
        openAuthDialog("login", "Your session ended. Sign in again to save this.");
      } else {
        showToast(error.message, { error: true });
      }
    }
  }
}

function prefersReducedMotion() {
  return Boolean(
    window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches,
  );
}

function setSearchHint(message, isError = false) {
  setText(els.searchHint, message);
  els.searchHint.classList.toggle("is-error", Boolean(isError));
}

function setSearchBusy(busy) {
  els.searchSubmit.disabled = busy;
  const label = els.searchSubmit.querySelector("span");
  if (label) label.textContent = busy ? "Searching…" : "Find my care";
}

function makeCompareBadge(text, variant = "") {
  return h("span", { class: `compare-badge${variant ? ` ${variant}` : ""}`, text });
}

function renderMatchesLoading(query) {
  els.matches.hidden = false;
  els.matchesTitle.textContent = "Looking for the right door.";
  els.compareBadges.replaceChildren();
  setText(els.matchesSummary, `Checking places, doctors, videos, and reading for “${query}”…`);
  els.matchesGroups.replaceChildren(
    buildEmptyState(
      "…",
      "Ranking your matches",
      "The CPU path is scoring the demo care library. This usually takes a moment.",
    ),
  );
  setText(
    els.matchesDisclaimer,
    "Results are ranked educational and directory matches, not a diagnosis.",
  );
}

function renderMatchesError(query, message) {
  els.matches.hidden = false;
  els.matchesTitle.textContent = "Could not load matches.";
  els.compareBadges.replaceChildren();
  setText(els.matchesSummary, `No results were loaded for “${query}”.`);
  els.matchesGroups.replaceChildren(
    buildEmptyState(
      "!",
      "Something got in the way.",
      message || "Check that the backend is running, then try the search again.",
    ),
  );
  setText(
    els.matchesDisclaimer,
    "No matches are being shown. Check the API connection and try again.",
  );
}

function matchGroupFor(type) {
  const key = String(type || "").toLowerCase();
  const group = MATCH_GROUPS.find((item) => item.types.includes(key));
  return group ? group.key : "learn";
}

function renderMatchCard(item, index) {
  const type = String(item.resource_type || "resource").toLowerCase();
  const card = h("article", { class: "match-card" });
  card.style.setProperty("--delay", `${Math.min(index * 45, 320)}ms`);

  const badge = h("span", { class: "type-badge", text: typeLabel(type) });
  badge.dataset.type = type;
  const score = Number(item.score);
  const top = h(
    "div",
    { class: "match-card__top" },
    badge,
    h("span", {
      class: "score",
      text: Number.isFinite(score) ? `score ${score.toFixed(2)}` : "",
    }),
  );
  card.append(top);
  card.append(h("h4", { text: item.title || "Untitled resource" }));
  card.append(
    h("p", {
      class: "match-card__summary",
      text: item.summary || item.why || "No summary is available for this resource.",
    }),
  );

  const metaBits = [];
  if (item.specialty) metaBits.push(item.specialty);
  if (item.resource_type) metaBits.push(typeLabel(type));
  if (item.source_name) metaBits.push(item.source_name);
  if (item.provenance_status) metaBits.push(item.provenance_status.replace(/_/g, " "));
  card.append(h("p", { class: "match-card__meta", text: metaBits.join(" · ") || "Demo resource" }));

  const actions = h("div", { class: "match-card__actions" });
  if (["hospital", "clinic", "doctor"].includes(type) && item.resource_id != null) {
    actions.append(
      createVisitButton({
        kind: type === "doctor" ? "doctor" : "facility",
        id: item.resource_id,
        name: item.title,
      }),
    );
  }
  actions.append(
    makeButton("Ask assistant", {
      variant: "button button--subtle",
      iconName: "spark",
      onClick: () => askAboutResource(item.title || "this resource"),
    }),
  );
  card.append(actions);
  return card;
}

function renderMatches(data, query) {
  const items = data && data.cpu && Array.isArray(data.cpu.items) ? data.cpu.items : [];
  const cpu = data && data.cpu ? data.cpu : {};
  const gpu = data && data.gpu ? data.gpu : null;
  const gpuAvailable = Boolean(data && data.gpu_available && gpu);

  els.matches.hidden = false;
  els.matchesTitle.textContent = "Start here.";
  els.compareBadges.replaceChildren();
  els.compareBadges.append(
    makeCompareBadge(`CPU ${formatMs(cpu.elapsed_ms)} · ${cpu.backend || "numpy"}`, "compare-badge--dark"),
  );
  if (gpuAvailable) {
    els.compareBadges.append(
      makeCompareBadge(`GPU ${formatMs(gpu.elapsed_ms)} · ${gpu.backend || "cuda"}`, "compare-badge--warm"),
    );
    if (typeof data.topk_match === "boolean") {
      els.compareBadges.append(
        makeCompareBadge(data.topk_match ? "Top-k agreed" : "Top-k differed"),
      );
    }
  } else {
    els.compareBadges.append(makeCompareBadge("GPU unavailable", "compare-badge--off"));
  }

  let summary = `${items.length} match${items.length === 1 ? "" : "es"} for “${query}”. CPU ranking took ${formatMs(cpu.elapsed_ms)}`;
  if (gpuAvailable) {
    summary += `; CUDA took ${formatMs(gpu.elapsed_ms)}`;
    if (data.topk_match === true) summary += " and the top results agreed";
    if (data.topk_match === false) summary += " but the top-k order differed";
  } else {
    summary += ". CUDA is unavailable on this host, so no GPU time is shown; CPU results are used";
  }
  summary += ".";
  setText(els.matchesSummary, summary);

  els.matchesGroups.replaceChildren();
  if (!items.length) {
    els.matchesGroups.append(
      buildEmptyState(
        "0",
        "No matches yet.",
        "Try fewer words, a different specialty, or a plain-language concern such as “blood pressure”.",
      ),
    );
  } else {
    const grouped = new Map(
      MATCH_GROUPS.map((group) => [group.key, { ...group, items: [] }]),
    );
    items.forEach((item) => grouped.get(matchGroupFor(item.resource_type)).items.push(item));

    let cardIndex = 0;
    grouped.forEach((group) => {
      if (!group.items.length) return;
      const grid = h("div", { class: "match-grid" });
      group.items.forEach((item) => {
        grid.append(renderMatchCard(item, cardIndex));
        cardIndex += 1;
      });
      const header = h(
        "div",
        { class: "match-group__head" },
        h("h3", { text: group.title }),
        h("span", { text: `${group.items.length} match${group.items.length === 1 ? "" : "es"}` }),
      );
      els.matchesGroups.append(h("div", { class: "match-group" }, header, grid));
    });
  }

  const disclaimerBits = [];
  if (data && data.safety_note) disclaimerBits.push(data.safety_note);
  disclaimerBits.push(
    "This is a synthetic demo directory. Confirm any care decision and provider detail directly.",
  );
  setText(els.matchesDisclaimer, disclaimerBits.join(" "));
  syncVisitButtons();
}

async function runSearch(rawQuery) {
  const query = String(rawQuery || "").trim();
  if (!query) {
    setSearchHint("Describe what is going on in a few words, then try again.", true);
    els.queryInput.focus();
    return;
  }
  if (state.searchLoading) return;
  if (!isSignedIn()) {
    state.pendingIntent = { kind: "search", query };
    setSearchHint("Sign in to run this care search.", false);
    openAuthDialog("login", "Sign in to see ranked care matches for your question.");
    return;
  }

  state.searchLoading = true;
  setSearchBusy(true);
  setSearchHint("Ranking the demo directory for your question…", false);
  renderMatchesLoading(query);
  els.matches.scrollIntoView({
    behavior: prefersReducedMotion() ? "auto" : "smooth",
    block: "start",
  });

  try {
    const data = await api("/recommendations/compare", {
      method: "POST",
      body: { query_text: query, top_k: 8 },
    });
    renderMatches(data, query);
    setSearchHint("Matches are ready below. Review the places, people, and resources.", false);
  } catch (error) {
    if (error.status === 401) {
      clearSession();
      state.pendingIntent = { kind: "search", query };
      setSearchHint("Your session ended. Sign in to run the search.", true);
      openAuthDialog("login", "Your session ended. Sign in again to continue.");
    } else {
      renderMatchesError(query, error.message);
      setSearchHint(error.message, true);
      showToast(error.message, { error: true });
    }
  } finally {
    state.searchLoading = false;
    setSearchBusy(false);
  }
}

function askAboutResource(title) {
  const prompt = `Tell me more about "${title}" and which specialist or next step fits.`;
  els.chatInput.value = prompt;
  autoGrow();
  const assistant = $("#assistant");
  if (assistant) {
    assistant.scrollIntoView({
      behavior: prefersReducedMotion() ? "auto" : "smooth",
      block: "start",
    });
  }
  window.setTimeout(() => els.chatInput.focus(), 350);
}

function usableUrl(value) {
  if (!value || typeof value !== "string") return null;
  try {
    const url = new URL(value, window.location.origin);
    if (!["http:", "https:"].includes(url.protocol)) return null;
    if (url.hostname === "example.invalid" || url.hostname.endsWith(".invalid")) return null;
    return url.href;
  } catch (error) {
    return null;
  }
}

function buildChatEmpty() {
  return h(
    "div",
    { class: "chat-empty", id: "chat-empty" },
    h("p", { class: "chat-empty__title", text: "A calm first question is enough." }),
    h("p", {
      text: "Try one of the prompts on the left, or ask about a symptom, specialty, hospital, or health topic.",
    }),
  );
}

function clearChatEmpty() {
  const empty = $("#chat-empty", els.chatMessages);
  if (empty) empty.remove();
}

function resetChatUI() {
  els.chatMessages.replaceChildren(buildChatEmpty());
  els.chatInput.value = "";
  autoGrow();
}

function scrollChatToBottom() {
  els.chatMessages.scrollTop = els.chatMessages.scrollHeight;
}

function renderChatSources(sources) {
  const wrap = h("div", { class: "chat-sources" });
  sources.slice(0, 6).forEach((source) => {
    if (!source) return;
    const title = source.title || "Source";
    const type = source.resource_type || "source";
    const content = [
      h("span", { class: "source-chip__type", text: typeLabel(type) }),
      h("span", { text: title }),
    ];
    const url = usableUrl(source.booking_url) || usableUrl(source.website);
    const chip = url
      ? h(
          "a",
          {
            class: "source-chip",
            attrs: { href: url, target: "_blank", rel: "noopener noreferrer" },
          },
          content,
        )
      : h("span", { class: "source-chip" }, content);
    wrap.append(chip);
  });
  return wrap;
}

function appendChatMessage({ role, content, sources = [], meta = null }) {
  clearChatEmpty();
  const message = h("div", { class: `chat-message chat-message--${role}` });
  message.append(h("div", { class: "chat-message__bubble", text: content || "" }));
  if (role === "assistant" && Array.isArray(sources) && sources.length) {
    message.append(renderChatSources(sources));
  }
  message.append(
    h("div", {
      class: "chat-message__meta",
      text: meta || (role === "user" ? "You" : "Care assistant"),
    }),
  );
  els.chatMessages.append(message);
  scrollChatToBottom();
  return message;
}

function showChatSafety(message) {
  setText(els.chatSafety, message);
  els.chatSafety.hidden = false;
}

function hideChatSafety() {
  setText(els.chatSafety, "");
  els.chatSafety.hidden = true;
}

function providerLabel(provider) {
  const labels = {
    mock: "Offline guide · RAG sources",
    openai_compatible: "Connected LLM · RAG sources",
    mock_fallback: "Fallback guide · provider unavailable",
  };
  return labels[provider] || (provider ? `Provider: ${provider}` : "Care assistant");
}

function updateChatProvider() {
  if (state.chatLoading) {
    setText(els.chatProvider, "Thinking…");
    return;
  }
  if (!isSignedIn()) {
    setText(els.chatProvider, "Sign in to begin");
    return;
  }
  if (state.lastChatProvider) {
    setText(els.chatProvider, providerLabel(state.lastChatProvider));
    return;
  }
  if (state.conversationId) {
    setText(els.chatProvider, "Saved conversation · RAG sources");
    return;
  }
  setText(els.chatProvider, "Ready when you are · RAG sources");
}

function updateChatBusy(busy) {
  els.chatSend.disabled = busy;
  if (els.chatSendLabel) els.chatSendLabel.textContent = busy ? "Thinking…" : "Send";
  els.chatMessages.setAttribute("aria-busy", busy ? "true" : "false");
}

function autoGrow() {
  els.chatInput.style.height = "auto";
  const height = Math.min(els.chatInput.scrollHeight, 132);
  els.chatInput.style.height = `${Math.max(height, 44)}px`;
}

async function restoreConversation() {
  const id = state.conversationId;
  if (!id || !isSignedIn()) {
    updateChatProvider();
    return;
  }
  try {
    const conversation = await api(`/chat/conversations/${id}`);
    state.conversationId = conversation.id;
    state.lastChatProvider = null;
    els.chatMessages.replaceChildren();
    hideChatSafety();

    const messages = Array.isArray(conversation.messages) ? conversation.messages : [];
    if (!messages.length) {
      els.chatMessages.append(buildChatEmpty());
    } else {
      messages.forEach((message) => {
        appendChatMessage({
          role: message.role === "user" ? "user" : "assistant",
          content: message.content,
          sources: message.role === "assistant" ? message.sources || [] : [],
          meta: message.role === "user" ? "You" : "Saved answer",
        });
      });
    }
    updateChatProvider();
  } catch (error) {
    if (error.status === 404) {
      state.conversationId = null;
      storageRemove(CONVERSATION_KEY);
      resetChatUI();
      updateChatProvider();
    }
  }
}

async function requestChatReply(text) {
  let conversationId = state.conversationId;
  if (!conversationId) {
    const conversation = await api("/chat/conversations", {
      method: "POST",
      body: { title: text.slice(0, 80) },
    });
    conversationId = conversation.id;
    state.conversationId = conversationId;
    storageSet(CONVERSATION_KEY, String(conversationId));
  }
  const reply = await api(`/chat/conversations/${conversationId}/messages`, {
    method: "POST",
    body: { content: text },
  });
  if (reply && reply.conversation_id) {
    state.conversationId = reply.conversation_id;
    storageSet(CONVERSATION_KEY, String(reply.conversation_id));
  }
  return reply;
}

async function sendChat(rawText) {
  const text = String(rawText || "").trim();
  if (!text || state.chatLoading) return;

  if (!isSignedIn()) {
    state.pendingIntent = { kind: "chat", text };
    openAuthDialog("login", "Sign in to ask the care assistant.");
    return;
  }

  state.chatLoading = true;
  updateChatBusy(true);
  updateChatProvider();
  hideChatSafety();
  els.chatInput.value = "";
  autoGrow();
  appendChatMessage({ role: "user", content: text, meta: "You" });
  const typing = appendChatMessage({
    role: "assistant",
    content: "Looking through the care library…",
    meta: "Care assistant",
  });

  try {
    let reply;
    try {
      reply = await requestChatReply(text);
    } catch (error) {
      if (error.status === 404 && state.conversationId) {
        state.conversationId = null;
        storageRemove(CONVERSATION_KEY);
        reply = await requestChatReply(text);
      } else {
        throw error;
      }
    }

    typing.remove();
    state.lastChatProvider = reply.provider || null;
    const answer = reply.message && reply.message.content ? reply.message.content : "";
    appendChatMessage({
      role: "assistant",
      content: answer || "The assistant returned an empty answer. Try rephrasing your question.",
      sources: Array.isArray(reply.sources) ? reply.sources : (reply.message && reply.message.sources) || [],
      meta: providerLabel(reply.provider),
    });
    if (reply.emergency_warning) {
      showChatSafety(`${reply.emergency_warning} ${reply.disclaimer || ""}`.trim());
    } else {
      hideChatSafety();
    }
  } catch (error) {
    typing.remove();
    if (error.status === 401) {
      state.chatLoading = false;
      updateChatBusy(false);
      clearSession();
      state.pendingIntent = { kind: "chat", text };
      openAuthDialog("login", "Your session ended. Sign in again to continue your question.");
      return;
    }
    appendChatMessage({
      role: "assistant",
      content: `The assistant could not answer just now. ${error.message}`,
      meta: "Assistant unavailable",
    });
    showToast(error.message, { error: true });
  } finally {
    state.chatLoading = false;
    updateChatBusy(false);
    updateChatProvider();
  }
}

function startNewChat() {
  if (state.chatLoading) return;
  state.conversationId = null;
  state.lastChatProvider = null;
  storageRemove(CONVERSATION_KEY);
  els.chatMessages.replaceChildren(buildChatEmpty());
  hideChatSafety();
  els.chatInput.value = "";
  autoGrow();
  updateChatProvider();
  if (isSignedIn()) els.chatInput.focus();
}

function showToast(message, options = {}) {
  const { error = false, duration = 3800 } = options;
  if (!els.toast) return;
  window.clearTimeout(toastTimer);
  els.toast.textContent = message;
  els.toast.classList.toggle("is-error", Boolean(error));
  els.toast.hidden = false;
  toastTimer = window.setTimeout(() => {
    els.toast.hidden = true;
  }, duration);
}

function bindEvents() {
  els.searchForm.addEventListener("submit", (event) => {
    event.preventDefault();
    void runSearch(els.queryInput.value);
  });

  $$(".chip[data-query]").forEach((chip) => {
    chip.addEventListener("click", () => {
      els.queryInput.value = chip.dataset.query || "";
      void runSearch(els.queryInput.value);
    });
  });

  els.directorySearch.addEventListener("input", () => {
    state.directoryQuery = els.directorySearch.value || "";
    renderDirectory();
  });

  els.directoryTabs.addEventListener("click", (event) => {
    const button = event.target.closest("[data-filter]");
    if (!button) return;
    setDirectoryFilter(button.dataset.filter || "all");
    renderDirectory();
  });

  els.directoryClear.addEventListener("click", () => {
    els.directorySearch.value = "";
    state.directoryQuery = "";
    setDirectoryFilter("all");
    renderDirectory();
    els.directorySearch.focus();
  });

  authTabs.forEach((button) => {
    button.addEventListener("click", () => setAuthTab(button.dataset.authTab || "login"));
  });
  els.accountButton.addEventListener("click", () => openAuthDialog("login"));
  els.authClose.addEventListener("click", () => els.authDialog.close());
  els.loginForm.addEventListener("submit", (event) => void handleLogin(event));
  els.registerForm.addEventListener("submit", (event) => void handleRegister(event));
  els.signoutButton.addEventListener("click", () => void handleLogout());

  els.authDialog.addEventListener("click", (event) => {
    if (event.target === els.authDialog) els.authDialog.close();
  });

  els.visitsButton.addEventListener("click", openVisitsDialog);
  els.visitsClose.addEventListener("click", () => els.visitsDialog.close());
  els.visitsDialog.addEventListener("click", (event) => {
    if (event.target === els.visitsDialog) els.visitsDialog.close();
  });

  els.chatForm.addEventListener("submit", (event) => {
    event.preventDefault();
    void sendChat(els.chatInput.value);
  });

  els.chatInput.addEventListener("input", autoGrow);
  els.chatInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      void sendChat(els.chatInput.value);
    }
  });

  $$(".prompt[data-prompt]").forEach((promptButton) => {
    promptButton.addEventListener("click", () => {
      void sendChat(promptButton.dataset.prompt || promptButton.textContent.trim());
    });
  });

  els.newChatButton.addEventListener("click", startNewChat);
}

async function initialiseAccount() {
  if (!state.token) {
    updateAccountUI();
    updateVisitUI();
    resetChatUI();
    updateChatProvider();
    return;
  }
  const loaded = await refreshSession();
  if (!loaded) {
    updateAccountUI();
    updateVisitUI();
    resetChatUI();
    updateChatProvider();
    return;
  }
  await Promise.allSettled([loadAppointments(), restoreConversation()]);
  updateVisitUI();
  updateChatProvider();
}

function init() {
  bindEvents();
  updateAccountUI();
  updateVisitUI();
  resetChatUI();
  updateChatProvider();
  autoGrow();
  void Promise.allSettled([
    loadHealth(),
    loadDirectory(),
    loadPerformance(),
    initialiseAccount(),
  ]);
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", init, { once: true });
} else {
  init();
}
