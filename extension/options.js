const input = document.getElementById("api");
chrome.storage.sync.get({ apiUrl: "http://127.0.0.1:8000" }).then(({ apiUrl }) => { input.value = apiUrl; });
document.getElementById("save").addEventListener("click", async () => {
  await chrome.storage.sync.set({ apiUrl: input.value.trim() });
  document.getElementById("status").textContent = "Saved";
});

async function renderTrusted() {
  const { trusted = [] } = await chrome.storage.sync.get("trusted");
  const list = document.getElementById("trusted");
  list.replaceChildren();
  document.getElementById("empty").hidden = trusted.length > 0;
  for (const host of trusted) {
    const li = document.createElement("li");
    li.textContent = host;
    const btn = document.createElement("button");
    btn.textContent = "Remove";
    btn.addEventListener("click", async () => {
      await chrome.storage.sync.set({ trusted: trusted.filter((h) => h !== host) });
      renderTrusted();
    });
    li.appendChild(btn);
    list.appendChild(li);
  }
}
renderTrusted();
