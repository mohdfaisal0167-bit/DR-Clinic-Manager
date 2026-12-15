// Confirm dialogs for dangerous actions
document.querySelectorAll("form[data-confirm]").forEach(f =>
  f.addEventListener("submit", e => { if (!confirm(f.dataset.confirm)) e.preventDefault(); }));

// Severe / Proliferative DR should automatically suggest a referral
const sev = document.getElementById("sev"), ref = document.getElementById("ref");
if (sev && ref) sev.addEventListener("change", () => {
  if (["Severe", "Proliferative"].includes(sev.value) && ref.value === "Not Needed") ref.value = "Pending";
});

// Auto-hide success messages
setTimeout(() => document.querySelectorAll(".flash.ok").forEach(el => el.style.display = "none"), 6000);
