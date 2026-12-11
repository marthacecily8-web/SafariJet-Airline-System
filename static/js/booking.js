// Dynamic passenger rows + live price summary on the booking page.
(function () {
  const form = document.getElementById("booking-form");
  if (!form) return;
  const list = document.getElementById("passenger-list");
  const tpl = document.getElementById("passenger-template");
  const addBtn = document.getElementById("add-passenger");
  const cabin = document.getElementById("cabin");
  const prices = { ECONOMY: +form.dataset.economy, BUSINESS: +form.dataset.business };
  const seats = +form.dataset.seats;
  const max = Math.min(+form.dataset.max, seats);
  const warn = document.getElementById("seat-warning");

  function refresh() {
    const rows = list.querySelectorAll(".passenger-row");
    rows.forEach((row, i) => {
      row.querySelector(".pr-num").textContent = i + 1;
      row.querySelector("[data-remove]").hidden = rows.length === 1;
    });
    const fare = prices[cabin.value] || 0;
    document.getElementById("sum-fare").textContent = SafariJet.kes(fare);
    document.getElementById("sum-count").textContent = rows.length;
    document.getElementById("sum-total").textContent = SafariJet.kes(fare * rows.length);
    addBtn.disabled = rows.length >= max;
    warn.hidden = seats > 9;
    warn.textContent = seats <= 9 ? `Only ${seats} seat${seats === 1 ? "" : "s"} left on this flight.` : "";
  }

  addBtn.addEventListener("click", () => {
    if (list.children.length >= max) return;
    list.appendChild(tpl.content.cloneNode(true));
    refresh();
    list.lastElementChild.querySelector("input").focus();
  });
  list.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-remove]");
    if (btn && list.children.length > 1) { btn.closest(".passenger-row").remove(); refresh(); }
  });
  cabin.addEventListener("change", refresh);
  refresh();
})();
