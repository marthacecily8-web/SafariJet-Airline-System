// Site-wide helpers: mobile nav, dismissible alerts, confirm dialogs, print buttons.
(function () {
  const toggle = document.querySelector("[data-nav-toggle]");
  const nav = document.querySelector("[data-nav]");
  if (toggle && nav) toggle.addEventListener("click", () => nav.classList.toggle("open"));

  document.addEventListener("click", (e) => {
    const dismiss = e.target.closest("[data-dismiss]");
    if (dismiss) dismiss.parentElement.remove();
    if (e.target.closest("[data-print]")) window.print();
  });

  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (e) => {
      if (!window.confirm(form.dataset.confirm)) e.preventDefault();
    });
  });

  // Auto-hide success alerts
  document.querySelectorAll(".alert-success").forEach((a) => setTimeout(() => a.remove(), 7000));
})();

// Shared utility available to other scripts
window.SafariJet = {
  getCookie(name) {
    const m = document.cookie.match(new RegExp("(?:^|; )" + name + "=([^;]*)"));
    return m ? decodeURIComponent(m[1]) : null;
  },
  kes(n) {
    return "KES " + Number(n).toLocaleString("en-KE", { maximumFractionDigits: 0 });
  },
};
