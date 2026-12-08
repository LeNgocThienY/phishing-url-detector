// Checks each top-level navigation against the local API and redirects to a
// warning page when the URL is classified as phishing.
const DEFAULT_API = "http://127.0.0.1:8000";
const cache = new Map(); // url -> response, lives as long as the service worker

async function apiBase() {
  const { apiUrl } = await chrome.storage.sync.get({ apiUrl: DEFAULT_API });
  return apiUrl.replace(/\/+$/, "");
}

async function bypassed(host) {
  const { bypass = [] } = await chrome.storage.session.get("bypass");
  const { trusted = [] } = await chrome.storage.sync.get("trusted");
  return bypass.includes(host) || trusted.includes(host);
}

async function classify(url) {
  if (cache.has(url)) return cache.get(url);
  const res = await fetch(`${await apiBase()}/predict`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  });
  if (!res.ok) throw new Error(`API ${res.status}`);
  const data = await res.json();
  if (cache.size > 2000) cache.clear();
  cache.set(url, data);
  return data;
}

function setBadge(tabId, label) {
  const style = {
    phishing: ["!", "#c62828"],
    unknown: ["?", "#f9a825"],
  }[label] || ["", "#000000"];
  chrome.action.setBadgeText({ tabId, text: style[0] });
  chrome.action.setBadgeBackgroundColor({ tabId, color: style[1] });
}

chrome.tabs.onUpdated.addListener(async (tabId, changeInfo) => {
  const url = changeInfo.url;
  if (!url || !/^https?:\/\//i.test(url)) return;

  const host = new URL(url).hostname;
  if (await bypassed(host)) return;

  try {
    const result = await classify(url);
    setBadge(tabId, result.label);
    if (result.label === "phishing") {
      const params = new URLSearchParams({
        url,
        p: String(result.probability ?? ""),
        r: JSON.stringify(result.reasons || []),
      });
      chrome.tabs.update(tabId, { url: chrome.runtime.getURL(`warning.html?${params}`) });
    }
  } catch (err) {
    console.warn("Phishing check failed:", err.message);
  }
});

// The warning page asks to let a host through: for this browser session (ALLOW_HOST)
// or permanently (TRUST_HOST, listed and removable on the options page).
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (!sender.url?.startsWith(chrome.runtime.getURL(""))) return;
  const [area, key] = { ALLOW_HOST: ["session", "bypass"], TRUST_HOST: ["sync", "trusted"] }[msg?.type] || [];
  if (!area) return;
  chrome.storage[area].get(key).then((stored) => {
    const list = stored[key] || [];
    if (!list.includes(msg.host)) list.push(msg.host);
    chrome.storage[area].set({ [key]: list }).then(() => sendResponse({ ok: true }));
  });
  return true;
});
