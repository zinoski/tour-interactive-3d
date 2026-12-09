const config = window.THREEDOUR_SUPABASE || {};
const BASE_URL = (config.url || "").replace(/\/$/, "");
const PUBLIC_KEY = config.publicKey || "";
export const promoterBackendReady = Boolean(BASE_URL && PUBLIC_KEY);

let currentSession = null;
const SESSION_KEY = "3ddour-promoter-session";

function readSession() {
  if (currentSession) return currentSession;
  try { currentSession = JSON.parse(sessionStorage.getItem(SESSION_KEY) || "null"); } catch { currentSession = null; }
  return currentSession;
}
function storeSession(session) {
  currentSession = session;
  if (session) sessionStorage.setItem(SESSION_KEY, JSON.stringify(session));
  else sessionStorage.removeItem(SESSION_KEY);
}
function headers(token = null) {
  const result = { apikey: PUBLIC_KEY, "Content-Type": "application/json" };
  // New publishable keys go in apikey only; authenticated sessions use the user's JWT.
  if (token) result.Authorization = `Bearer ${token}`;
  else if (PUBLIC_KEY.startsWith("eyJ")) result.Authorization = `Bearer ${PUBLIC_KEY}`; // legacy anon JWT
  return result;
}
async function request(url, options = {}) {
  const res = await fetch(url, options);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.message || body.msg || body.error_description || body.error || `Erreur serveur (${res.status})`);
  return body;
}
async function accessToken() {
  const session = readSession();
  if (!session?.access_token) throw new Error("Connectez-vous à nouveau.");
  if (session.expires_at && session.expires_at < Math.floor(Date.now() / 1000) + 30) {
    const renewed = await request(`${BASE_URL}/auth/v1/token?grant_type=refresh_token`, {
      method: "POST", headers: headers(), body: JSON.stringify({ refresh_token: session.refresh_token })
    });
    renewed.expires_at = renewed.expires_at || Math.floor(Date.now() / 1000) + (renewed.expires_in || 3600);
    storeSession(renewed);
    return renewed.access_token;
  }
  return session.access_token;
}

export async function loadApartmentDetails() {
  if (!promoterBackendReady) return [];
  return request(`${BASE_URL}/rest/v1/apartment_details?select=apartment_code,status,price,currency,architecture_notes,specific_info,payment_methods,updated_at&limit=1000`, {
    headers: headers()
  });
}

export async function promoterSignIn(email, password) {
  if (!promoterBackendReady) throw new Error("La base de données partagée n’est pas encore configurée.");
  const session = await request(`${BASE_URL}/auth/v1/token?grant_type=password`, {
    method: "POST", headers: headers(), body: JSON.stringify({ email, password })
  });
  session.expires_at = session.expires_at || Math.floor(Date.now() / 1000) + (session.expires_in || 3600);
  storeSession(session);
  try {
    const token = await accessToken();
    const membership = await request(`${BASE_URL}/rest/v1/promoter_admins?select=user_id&user_id=eq.${encodeURIComponent(session.user.id)}&limit=1`, {
      headers: headers(token)
    });
    if (!membership.length) throw new Error("Ce compte n’a pas le rôle promoteur.");
  } catch (error) {
    storeSession(null);
    throw error;
  }
}
export async function promoterSignOut() {
  const session = readSession();
  try {
    if (session?.access_token && promoterBackendReady) {
      await request(`${BASE_URL}/auth/v1/logout`, { method: "POST", headers: headers(await accessToken()) });
    }
  } catch { /* The local session is cleared even if the network is unavailable. */ }
  storeSession(null);
}
export function hasPromoterSession() {
  return Boolean(readSession()?.access_token);
}
export async function saveApartmentDetails(row) {
  if (!promoterBackendReady) throw new Error("La base de données partagée n’est pas encore configurée.");
  const token = await accessToken();
  return request(`${BASE_URL}/rest/v1/apartment_details?on_conflict=apartment_code`, {
    method: "POST",
    headers: { ...headers(token), Prefer: "resolution=merge-duplicates,return=representation" },
    body: JSON.stringify({ ...row, updated_at: new Date().toISOString() })
  });
}
