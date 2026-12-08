const input = document.getElementById("api");
chrome.storage.sync.get({ apiUrl: "http://127.0.0.1:8000" }).then(({ apiUrl }) => { input.value = apiUrl; });
document.getElementById("save").addEventListener("click", async () => {
  await chrome.storage.sync.set({ apiUrl: input.value.trim() });
  document.getElementById("status").textContent = "Saved";
});
