const params = new URLSearchParams(location.search);
const target = params.get("url") || "";
const prob = parseFloat(params.get("p"));
let reasons = [];
try { reasons = JSON.parse(params.get("r") || "[]"); } catch (_) { /* ignore */ }

document.getElementById("url").textContent = target;
if (!Number.isNaN(prob)) {
  document.getElementById("score").textContent = `Phishing score: ${(prob * 100).toFixed(1)}%`;
}
const list = document.getElementById("reasons");
for (const r of reasons) {
  const li = document.createElement("li");
  li.textContent = r;
  list.appendChild(li);
}

document.getElementById("back").addEventListener("click", () => {
  if (history.length > 2) history.go(-2); else window.close();
});

async function letThrough(type) {
  let parsed;
  try { parsed = new URL(target); } catch (_) { return; }
  if (!/^https?:$/.test(parsed.protocol)) return;
  await chrome.runtime.sendMessage({ type, host: parsed.hostname });
  location.replace(parsed.href);
}

document.getElementById("proceed").addEventListener("click", () => letThrough("ALLOW_HOST"));
document.getElementById("trust").addEventListener("click", () => letThrough("TRUST_HOST"));
