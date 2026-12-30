"use strict";

const oidcCallbackParameters = new URLSearchParams(window.location.search);
if (oidcCallbackParameters.has("code") || oidcCallbackParameters.has("error")) {
  // Strip one-time OAuth response values before this page makes any network request.
  window.history.replaceState(null, "", window.location.pathname + window.location.hash);
}

const state = {
  token: null,
  oidcConfig: null,
  oidcCallbackParameters,
  queueLoaded: false,
  queueError: null,
  lastUpdatedAt: null,
  limit: 50,
  offset: 0,
  total: 0,
  cases: [],
  selectedCaseId: null,
  detail: null,
  loading: false,
};

const elements = {
  accessForm: document.querySelector("#accessForm"),
  accessToken: document.querySelector("#accessToken"),
  connectButton: document.querySelector("#connectButton"),
  oidcLoginButton: document.querySelector("#oidcLoginButton"),
  accessHint: document.querySelector("#accessHint"),
  disconnectButton: document.querySelector("#disconnectButton"),
  sidebarConnection: document.querySelector("#sidebarConnection"),
  navQueueCount: document.querySelector("#navQueueCount"),
  metricTotal: document.querySelector("#metricTotal"),
  metricWaiting: document.querySelector("#metricWaiting"),
  metricReady: document.querySelector("#metricReady"),
  metricUpdated: document.querySelector("#metricUpdated"),
  metricLoaded: document.querySelector("#metricLoaded"),
  queueError: document.querySelector("#queueError"),
  queueErrorCopy: document.querySelector("#queueErrorCopy"),
  queueErrorMeta: document.querySelector("#queueErrorMeta"),
  queueEmptyTitle: document.querySelector("#queueEmptyTitle"),
  queueEmptyCopy: document.querySelector("#queueEmptyCopy"),
  accessMessage: document.querySelector("#accessMessage"),
  connectionState: document.querySelector("#connectionState"),
  workspace: document.querySelector("#workspace"),
  queueList: document.querySelector("#queueList"),
  queueCount: document.querySelector("#queueCount"),
  queueEmpty: document.querySelector("#queueEmpty"),
  queueSearch: document.querySelector("#queueSearch"),
  statusFilter: document.querySelector("#statusFilter"),
  loadMoreButton: document.querySelector("#loadMoreButton"),
  refreshButton: document.querySelector("#refreshButton"),
  detailPlaceholder: document.querySelector("#detailPlaceholder"),
  detailContent: document.querySelector("#detailContent"),
};

function node(tag, className, text) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  if (text !== undefined && text !== null) item.textContent = String(text);
  return item;
}

function formatDate(value) {
  if (!value) return "Non disponible";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return new Intl.DateTimeFormat("fr-FR", { dateStyle: "medium", timeStyle: "short" }).format(date);
}

function statusLabel(value) {
  const labels = {
    waiting_for_evidence: "En attente",
    ready_for_reevaluation: "Prêt à réévaluer",
    resolved: "Résolu",
    superseded: "Remplacé",
    explicit: "Explicite",
    inferred: "Inféré",
    missing: "Absent",
    conflicting: "Contradictoire",
    insufficient_evidence: "Preuves insuffisantes",
    internal_conflict: "Conflit interne",
    uncertain: "Incertain",
    decisive_same: "Même opportunité",
    decisive_distinct: "Opportunités distinctes",
  };
  return labels[value] || String(value || "Inconnu").replaceAll("_", " ");
}

function statusClass(value) {
  if (value === "waiting_for_evidence") return "status--waiting";
  if (value === "ready_for_reevaluation") return "status--ready";
  if (value === "resolved") return "status--resolved";
  if (["explicit", "inferred", "missing", "conflicting"].includes(value)) return "status--" + value;
  return "status--unknown";
}

function statusPill(value) {
  return node("span", "status-pill " + statusClass(value), statusLabel(value));
}

function setMessage(message, kind) {
  elements.accessMessage.textContent = message;
  elements.accessMessage.className = "access-message" + (kind ? " is-" + kind : "");
}

const OIDC_STATE_KEY = "eventlink.owner-console.oidc-state";
const OIDC_VERIFIER_KEY = "eventlink.owner-console.pkce-verifier";

function base64Url(bytes) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/, "");
}

function randomUrlSafeValue() {
  const bytes = new Uint8Array(32);
  crypto.getRandomValues(bytes);
  return base64Url(bytes);
}

function oidcRedirectUri() {
  const callback = new URL(window.location.href);
  callback.search = "";
  callback.hash = "";
  return callback.toString();
}

function configureLoginControls() {
  const oidcEnabled = Boolean(state.oidcConfig && state.oidcConfig.enabled);
  const connected = Boolean(state.token);
  elements.accessToken.hidden = connected || oidcEnabled;
  elements.connectButton.hidden = connected || oidcEnabled;
  elements.oidcLoginButton.hidden = connected || !oidcEnabled;
  elements.accessToken.required = !connected && !oidcEnabled;
  if (oidcEnabled) {
    elements.accessHint.textContent = "Authentification via ZITADEL avec Authorization Code + PKCE.";
  } else {
    elements.accessHint.textContent = "Mode manuel : collez un jeton propriétaire. Il reste uniquement en mémoire dans cet onglet.";
  }
}

async function startOidcLogin() {
  if (!state.oidcConfig || !state.oidcConfig.enabled) {
    setMessage("La connexion ZITADEL n’est pas configurée.", "error");
    return;
  }
  if (!window.isSecureContext || !crypto.subtle) {
    setMessage("PKCE nécessite HTTPS ou une origine locale sécurisée (localhost / 127.0.0.1).", "error");
    return;
  }

  elements.oidcLoginButton.disabled = true;
  try {
    const verifier = randomUrlSafeValue();
    const challengeBytes = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier));
    const challenge = base64Url(new Uint8Array(challengeBytes));
    const authorization = new URL(state.oidcConfig.authorization_url);
    const loginState = randomUrlSafeValue();
    const redirectUri = oidcRedirectUri();

    sessionStorage.setItem(OIDC_STATE_KEY, loginState);
    sessionStorage.setItem(OIDC_VERIFIER_KEY, verifier);
    authorization.searchParams.set("response_type", "code");
    authorization.searchParams.set("client_id", state.oidcConfig.client_id);
    authorization.searchParams.set("redirect_uri", redirectUri);
    authorization.searchParams.set("scope", state.oidcConfig.scopes.join(" "));
    authorization.searchParams.set("state", loginState);
    authorization.searchParams.set("code_challenge", challenge);
    authorization.searchParams.set("code_challenge_method", "S256");
    window.location.assign(authorization.toString());
  } catch (error) {
    sessionStorage.removeItem(OIDC_STATE_KEY);
    sessionStorage.removeItem(OIDC_VERIFIER_KEY);
    setMessage("Impossible de démarrer la connexion PKCE : " + error.message, "error");
    elements.oidcLoginButton.disabled = false;
  }
}

async function completeOidcCallback() {
  const parameters = state.oidcCallbackParameters;
  const code = parameters.get("code");
  const providerError = parameters.get("error");
  const returnedState = parameters.get("state");
  const errorDescription = parameters.get("error_description");
  parameters.delete("code");
  parameters.delete("error");
  parameters.delete("state");
  parameters.delete("error_description");
  if (!code && !providerError) return false;

  const expectedState = sessionStorage.getItem(OIDC_STATE_KEY);
  const verifier = sessionStorage.getItem(OIDC_VERIFIER_KEY);
  sessionStorage.removeItem(OIDC_STATE_KEY);
  sessionStorage.removeItem(OIDC_VERIFIER_KEY);

  if (!expectedState || !returnedState || returnedState !== expectedState || !verifier) {
    setMessage("Connexion refusée : état OAuth invalide ou session PKCE expirée. Recommencez.", "error");
    return true;
  }
  if (providerError) {
    const description = errorDescription || providerError;
    setMessage("Connexion ZITADEL interrompue : " + description, "error");
    return true;
  }
  if (!state.oidcConfig || !state.oidcConfig.enabled || !code) {
    setMessage("Configuration OIDC indisponible pour terminer la connexion.", "error");
    return true;
  }

  setMessage("Échange du code d’autorisation…");
  try {
    const body = new URLSearchParams({
      grant_type: "authorization_code",
      code,
      redirect_uri: oidcRedirectUri(),
      client_id: state.oidcConfig.client_id,
      code_verifier: verifier,
    });
    const response = await fetch(state.oidcConfig.token_url, {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/x-www-form-urlencoded",
      },
      body,
      credentials: "omit",
      cache: "no-store",
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) {
      const reason = payload.error_description || payload.error || "HTTP " + response.status;
      throw new Error("Le fournisseur a refusé l’échange du code : " + reason);
    }
    if (!payload.access_token || (payload.token_type && payload.token_type.toLowerCase() !== "bearer")) {
      throw new Error("La réponse OIDC ne contient pas de jeton Bearer exploitable.");
    }

    // Access tokens are deliberately kept in memory only, never in web storage.
    state.token = payload.access_token;
    await loadOpenCases(false);
    if (state.token) {
      setConnected(true);
      if (state.queueError) {
        setMessage("Connexion propriétaire établie, mais la file est indisponible. Consulte le diagnostic affiché.", "error");
      } else {
        setMessage("Connexion propriétaire établie. Les données restent en lecture seule.", "success");
      }
    }
  } catch (error) {
    state.token = null;
    setConnected(false);
    const detail = error instanceof TypeError
      ? "Échange réseau impossible. Vérifiez l’origine autorisée dans les paramètres CORS de ZITADEL."
      : error.message;
    setMessage(detail, "error");
  }
  return true;
}

async function initializeAuthentication() {
  try {
    const response = await fetch("/api/v1/auth/owner-console-config", {
      headers: { Accept: "application/json" },
      cache: "no-store",
      credentials: "same-origin",
    });
    if (!response.ok) throw new Error("Configuration d’authentification indisponible.");
    state.oidcConfig = await response.json();
    configureLoginControls();
    if (state.oidcConfig.enabled) {
      const callbackHandled = await completeOidcCallback();
      if (!callbackHandled && !state.token) {
        setMessage("Connectez-vous avec le compte propriétaire ZITADEL.");
      }
    } else {
      setMessage("OIDC non configuré : la connexion par jeton reste disponible.");
    }
  } catch (error) {
    state.oidcConfig = { enabled: false };
    configureLoginControls();
    setMessage(error.message + " La connexion par jeton reste disponible.", "error");
  }
}

async function api(path) {
  const response = await fetch(path, {
    method: "GET",
    headers: { Authorization: "Bearer " + state.token, Accept: "application/json" },
    cache: "no-store",
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof payload.detail === "string" ? payload.detail : "Erreur HTTP " + response.status;
    const error = new Error(detail);
    error.status = response.status;
    throw error;
  }
  return payload;
}

function setConnected(connected) {
  elements.connectionState.textContent = connected ? "Connecté" : "Non connecté";
  elements.sidebarConnection.textContent = connected ? "Connecté · propriétaire" : "Non connecté";
  elements.workspace.hidden = !connected;
  elements.disconnectButton.hidden = !connected;
  if (connected) elements.accessToken.value = "";
  configureLoginControls();
}

function showPlaceholder(title, copy) {
  elements.detailContent.hidden = true;
  elements.detailPlaceholder.hidden = false;
  elements.detailPlaceholder.querySelector("h2").textContent = title;
  elements.detailPlaceholder.querySelector("p").textContent = copy;
}

function queueMatches(item) {
  const query = elements.queueSearch.value.trim().toLowerCase();
  const status = elements.statusFilter.value;
  const idMatches = !query || String(item.case_id).toLowerCase().includes(query);
  return idMatches && (status === "all" || item.status === status);
}

function renderMetrics() {
  const available = state.queueLoaded && !state.queueError;
  const waiting = state.cases.filter((item) => item.status === "waiting_for_evidence").length;
  const ready = state.cases.filter((item) => item.status === "ready_for_reevaluation").length;

  elements.metricTotal.textContent = available ? String(state.total) : "—";
  elements.metricWaiting.textContent = available ? String(waiting) : "—";
  elements.metricReady.textContent = available ? String(ready) : "—";
  elements.metricUpdated.textContent = state.lastUpdatedAt
    ? new Intl.DateTimeFormat("fr-FR", { hour: "2-digit", minute: "2-digit" }).format(state.lastUpdatedAt)
    : state.queueError ? "Échec" : "En attente";
  elements.metricLoaded.textContent = state.queueError
    ? "API indisponible"
    : available ? state.cases.length + " dossier(s) chargés" : "Aucun résultat chargé";
  elements.navQueueCount.textContent = available ? String(state.total) : "—";
}

function renderQueue() {
  elements.queueList.replaceChildren();
  const filtered = state.cases.filter(queueMatches);
  const available = state.queueLoaded && !state.queueError;
  elements.queueCount.textContent = available ? String(state.total) : "—";
  elements.queueError.hidden = !state.queueError;
  elements.queueErrorCopy.textContent = state.queueError
    ? (state.queueError.status === 500
      ? "La session propriétaire est valide, mais l’API ne parvient pas à lire les dossiers. La structure de la base doit être mise à niveau pour activer cette vue."
      : state.queueError.message)
    : "";
  elements.queueErrorMeta.textContent = state.queueError
    ? (state.queueError.status ? "Erreur HTTP " + state.queueError.status : "Erreur de communication avec l’API")
    : "";
  elements.queueEmpty.hidden = !available || state.queueError !== null || filtered.length > 0;
  if (available && filtered.length === 0) {
    const filteredBySearch = state.cases.length > 0;
    elements.queueEmptyTitle.textContent = filteredBySearch ? "Aucun résultat" : "Aucun dossier ouvert";
    elements.queueEmptyCopy.textContent = filteredBySearch
      ? "Aucun dossier ne correspond à tes critères de recherche."
      : "La file ne contient aucun dossier en attente de preuves ou prêt à réévaluer. Les dossiers résolus ne sont pas affichés ici.";
  }
  elements.loadMoreButton.hidden = !available || state.cases.length >= state.total || state.total === 0;
  elements.loadMoreButton.disabled = state.loading;
  elements.loadMoreButton.textContent = state.loading ? "Chargement…" : "Charger la suite";
  elements.refreshButton.disabled = state.loading;
  renderMetrics();

  for (const item of filtered) {
    const button = node("button", "queue-card" + (item.case_id === state.selectedCaseId ? " is-selected" : ""));
    button.type = "button";
    button.setAttribute("aria-pressed", item.case_id === state.selectedCaseId ? "true" : "false");
    const top = node("div", "queue-card-top");
    top.append(node("span", "queue-card-id", item.case_id), statusPill(item.status));
    const title = node("div", "queue-card-title", item.rationale || "Rapprochement à examiner");
    const reason = node("div", "queue-card-reason", statusLabel(item.trigger_reason) + " · " + statusLabel(item.evaluation_status));
    const meta = node("div", "queue-card-meta");
    meta.append(node("span", "", "Révision " + item.revision), node("span", "", formatDate(item.updated_at)));
    button.append(top, title, reason, meta);
    button.addEventListener("click", () => loadDetail(item.case_id));
    elements.queueList.append(button);
  }
}

function fieldValue(value) {
  if (Array.isArray(value)) return value.join(", ");
  if (value === null || value === undefined) return "Non renseigné";
  if (typeof value === "boolean") return value ? "Oui" : "Non";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function sourceLink(source) {
  if (!source || !source.original_url) return null;
  try {
    const url = new URL(source.original_url);
    if (url.protocol !== "http:" && url.protocol !== "https:") return null;
    const link = node("a", "source-link", source.title || url.hostname);
    link.href = url.href;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    return link;
  } catch {
    return null;
  }
}

function renderAssertion(assertion) {
  const item = node("div", "assertion-item");
  item.append(node("div", "assertion-value", fieldValue(assertion.value)));
  const confidence = Number(assertion.confidence);
  const metaParts = [];
  if (Number.isFinite(confidence)) metaParts.push("Confiance : " + Math.round(confidence * 100) + " %");
  if (assertion.inference_rule) metaParts.push("Règle : " + assertion.inference_rule);
  metaParts.push("Extrait le " + formatDate(assertion.extracted_at));
  item.append(node("div", "assertion-meta", metaParts.join(" · ")));

  for (const observation of assertion.evidence || []) {
    const quote = observation.quote || observation.observed_value;
    if (quote) item.append(node("blockquote", "evidence-quote", "« " + quote + " »"));
    item.append(node("div", "assertion-meta", (observation.locator_kind || "Observation") + " · " + (observation.locator || "")));
  }
  return item;
}

function renderAssessments(assessments, assertions, compact) {
  const grid = node("div", "assessment-grid");
  const fieldAssertions = (assessments || []).flatMap((field) => field.assertions || []);
  const assertionById = new Map(
    [...(assertions || []), ...fieldAssertions].map((item) => [String(item.assertion_id), item]),
  );
  for (const field of assessments || []) {
    const outcome = field.status || "unknown";
    const card = node("article", "assessment-card is-" + outcome);
    const top = node("div", "assessment-card-top");
    top.append(node("div", "field-path", field.field_path), statusPill(outcome));
    card.append(top);

    if (outcome === "missing") {
      card.append(node("p", "field-reason", field.reason || "Aucune raison détaillée n’a été fournie."));
      card.append(node("div", "no-assertion", "Aucune valeur n’a été établie pour ce champ."));
    } else {
      const list = node("div", "assertion-list");
      for (const identifier of field.assertion_ids || []) {
        const assertion = assertionById.get(String(identifier));
        if (assertion) list.append(renderAssertion(assertion));
      }
      if (!list.childElementCount) list.append(node("div", "no-assertion", "Aucune assertion associée."));
      card.append(list);
    }

    if (!compact && field.source) {
      const link = sourceLink(field.source);
      if (link) card.append(link);
      card.append(node("div", "version-line", "Publication v" + field.source.source_item_version + " · " + field.analyzer_version + " · " + field.prompt_version + " · " + field.schema_version));
    }
    grid.append(card);
  }
  if (!grid.childElementCount) grid.append(node("p", "small-muted", "Aucune évaluation de champ n’est rattachée à cette évaluation."));
  return grid;
}

function summaryCell(label, value) {
  const cell = node("div", "summary-cell");
  cell.append(node("span", "", label), node("strong", "", value));
  return cell;
}

function renderHistory(history) {
  const list = node("div", "history-list");
  for (const revision of history || []) {
    const details = node("details", "history-item");
    const summary = node("summary");
    summary.append(
      node("span", "", "Révision " + revision.revision + " · " + statusLabel(revision.event_type)),
      node("span", "small-muted", formatDate(revision.occurred_at)),
    );
    details.append(summary);
    const body = node("div", "history-item-body");
    const evaluation = revision.evaluation || {};
    body.append(node("p", "small-muted", evaluation.rationale || "Aucune justification enregistrée."));
    const grid = node("div", "summary-grid");
    grid.append(
      summaryCell("Évaluation", statusLabel(evaluation.status)),
      summaryCell("Résultat proposé", statusLabel(evaluation.suggested_outcome)),
      summaryCell("Version", evaluation.evaluation_version || "—"),
    );
    body.append(grid, node("div", "section-title", "Évaluations des champs"));
    body.append(renderAssessments(evaluation.field_assessments, evaluation.assertions, true));
    details.append(body);
    list.append(details);
  }
  if (!list.childElementCount) list.append(node("p", "small-muted", "Aucun événement historique."));
  return list;
}

function renderAttempts(attempts) {
  const list = node("div", "attempt-list");
  for (const attempt of attempts || []) {
    const row = node("div", "attempt-row");
    const left = node("div");
    left.append(
      node("strong", "", attempt.connector_id + " · tentative " + attempt.attempt_number),
      node("div", "small-muted", statusLabel(attempt.outcome) + " · " + attempt.result_count + " résultat(s)"),
    );
    row.append(left, node("div", "small-muted", formatDate(attempt.started_at)));
    list.append(row);
  }
  if (!list.childElementCount) list.append(node("p", "small-muted", "Aucune tentative enregistrée pour ce dossier."));
  return list;
}

function renderDetail(detail) {
  const item = detail.case;
  elements.detailPlaceholder.hidden = true;
  elements.detailContent.hidden = false;
  elements.detailContent.replaceChildren();

  const header = node("div", "detail-header");
  const heading = node("div");
  heading.append(
    node("p", "eyebrow", "DOSSIER DE RAPPROCHEMENT"),
    node("h2", "", item.case_id),
    node("p", "detail-subtitle", "Publication " + item.source_item_id + " · version " + item.source_item_version),
  );
  const statuses = node("div", "detail-statuses");
  statuses.append(statusPill(item.status), statusPill(item.evaluation_status));
  header.append(heading, statuses);
  elements.detailContent.append(header);

  const summary = node("section", "section-block");
  summary.append(node("div", "section-title", "Résumé de l’évaluation"));
  const grid = node("div", "summary-grid");
  grid.append(
    summaryCell("Opportunité cible", item.opportunity_id),
    summaryCell("Révision", item.revision),
    summaryCell("Résultat proposé", statusLabel(item.suggested_outcome)),
    summaryCell("Publications comparées", item.compared_source_item_count),
    summaryCell("Récupération", item.retrieval_version),
    summaryCell("Mise à jour", formatDate(item.updated_at)),
  );
  summary.append(grid, node("div", "rationale", item.rationale || "Aucune justification enregistrée."));
  elements.detailContent.append(summary);

  const assessments = node("section", "section-block");
  const assessmentTitle = node("div", "section-title");
  assessmentTitle.append(
    node("h3", "", "Évaluations des champs"),
    node("span", "", (detail.current_field_assessments || []).length + " champ(s)"),
  );
  assessments.append(assessmentTitle);
  assessments.append(renderAssessments(detail.current_field_assessments, detail.current_assertions, false));
  elements.detailContent.append(assessments);

  const history = node("section", "section-block");
  const historyTitle = node("div", "section-title");
  historyTitle.append(
    node("h3", "", "Historique"),
    node("span", "", (detail.history_total_count || 0) + " révision(s)"),
  );
  history.append(historyTitle, renderHistory(detail.history));
  elements.detailContent.append(history);

  const attempts = node("section", "section-block");
  const attemptsTitle = node("div", "section-title");
  attemptsTitle.append(
    node("h3", "", "Tentatives d’acquisition"),
    node("span", "", (detail.acquisition_attempt_total_count || 0) + " tentative(s)"),
  );
  attempts.append(attemptsTitle, renderAttempts(detail.acquisition_attempts));
  elements.detailContent.append(attempts);
}

async function loadOpenCases(append) {
  if (!state.token || state.loading) return;
  state.loading = true;
  renderQueue();
  try {
    const offset = append ? state.offset : 0;
    const payload = await api("/api/v1/admin/match-resolution-cases/open?limit=" + state.limit + "&offset=" + offset);
    state.total = payload.total_count;
    state.offset = payload.offset + payload.items.length;
    state.cases = append ? state.cases.concat(payload.items) : payload.items;
    state.queueLoaded = true;
    state.queueError = null;
    state.lastUpdatedAt = new Date();
    renderQueue();
    if (!append && state.cases.length && !state.selectedCaseId) {
      await loadDetail(state.cases[0].case_id);
    } else if (!state.cases.length) {
      showPlaceholder("Aucun dossier ouvert", "La file ne contient actuellement aucun dossier en attente ou prêt à être réévalué.");
    }
  } catch (error) {
    state.queueError = {
      status: error.status || 0,
      message: error.message || "La file n’a pas pu être chargée.",
    };
    state.queueLoaded = false;
    if (error.status === 401 || error.status === 403 || error.status === 503) {
      disconnect();
      setMessage(error.message, "error");
    } else {
      setMessage("Authentification valide, mais file indisponible : " + state.queueError.message, "error");
      if (error.status === 500) {
        showPlaceholder(
          "Données non disponibles",
          "La session propriétaire fonctionne, mais le serveur ne peut pas lire les dossiers. Le schéma de la base doit être vérifié avant de poursuivre.",
        );
      }
    }
    renderQueue();
  } finally {
    state.loading = false;
    renderQueue();
  }
}

async function loadDetail(caseId) {
  if (!state.token) return;
  state.selectedCaseId = caseId;
  renderQueue();
  elements.detailContent.hidden = true;
  elements.detailPlaceholder.hidden = false;
  elements.detailPlaceholder.querySelector("h2").textContent = "Chargement du dossier…";
  elements.detailPlaceholder.querySelector("p").textContent = caseId;
  try {
    const detail = await api("/api/v1/admin/match-resolution-cases/" + encodeURIComponent(caseId) + "?history_limit=100&attempt_limit=100");
    state.detail = detail;
    renderDetail(detail);
    renderQueue();
  } catch (error) {
    if (error.status === 401 || error.status === 403 || error.status === 503) {
      disconnect();
    }
    showPlaceholder("Impossible de charger ce dossier", error.message);
    setMessage(error.message, "error");
  }
}

function disconnect() {
  state.token = null;
  state.cases = [];
  state.total = 0;
  state.offset = 0;
  state.selectedCaseId = null;
  state.detail = null;
  state.queueLoaded = false;
  state.queueError = null;
  state.lastUpdatedAt = null;
  state.total = 0;
  state.offset = 0;
  elements.accessToken.value = "";
  sessionStorage.removeItem(OIDC_STATE_KEY);
  sessionStorage.removeItem(OIDC_VERIFIER_KEY);
  setConnected(false);
  elements.queueList.replaceChildren();
  elements.queueCount.textContent = "—";
  showPlaceholder("Sélectionnez un dossier", "Connectez-vous avec le compte propriétaire, puis choisissez un dossier dans la file.");
  setMessage("Session fermée.");
}

elements.accessForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const token = elements.accessToken.value.trim().replace(/^Bearer\s+/i, "");
  if (!token) {
    setMessage("Saisissez un jeton d’accès.", "error");
    return;
  }
  state.token = token;
  elements.connectButton.disabled = true;
  setMessage("Vérification des droits propriétaire…");
  try {
    await loadOpenCases(false);
    if (state.token) {
      setConnected(true);
      if (state.queueError) {
        setMessage("Jeton valide, mais file indisponible. Consulte le diagnostic affiché.", "error");
      } else {
        setMessage("Connexion établie. Les données sont consultées en lecture seule.", "success");
      }
    }
  } finally {
    elements.connectButton.disabled = false;
  }
});

elements.oidcLoginButton.addEventListener("click", startOidcLogin);

elements.disconnectButton.addEventListener("click", disconnect);
elements.refreshButton.addEventListener("click", async () => {
  const selectedCaseId = state.selectedCaseId;
  elements.refreshButton.disabled = true;
  try {
    await loadOpenCases(false);
    if (selectedCaseId && state.token) await loadDetail(selectedCaseId);
  } finally {
    elements.refreshButton.disabled = false;
  }
});
elements.loadMoreButton.addEventListener("click", () => loadOpenCases(true));
elements.queueSearch.addEventListener("input", renderQueue);
elements.statusFilter.addEventListener("change", renderQueue);

showPlaceholder("Sélectionnez un dossier", "Connectez-vous avec le compte propriétaire, puis choisissez un dossier dans la file.");
configureLoginControls();
void initializeAuthentication();
