// M-Pesa STK Push flow: send prompt -> poll status -> show result.
(function () {
  const box = document.getElementById("pay-box");
  if (!box) return;
  const $ = (id) => document.getElementById(id);
  const states = box.querySelectorAll("[data-state]");
  const POLL_MS = 3000, MAX_POLLS = 40; // ~2 minutes
  let timer = null;

  function show(name) {
    states.forEach((s) => (s.hidden = s.dataset.state !== name));
  }
  function showError(msg) {
    const el = $("pay-error");
    el.textContent = msg;
    el.hidden = !msg;
  }

  async function api(url, options = {}) {
    const res = await fetch(url, {
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": SafariJet.getCookie("csrftoken") || "" },
      ...options,
    });
    let data = {};
    try { data = await res.json(); } catch (_) {}
    if (!res.ok) {
      const msg = data.detail || (data.phone && data.phone[0]) || Object.values(data)[0] || "Something went wrong.";
      throw new Error(Array.isArray(msg) ? msg[0] : msg);
    }
    return data;
  }

  async function startPayment() {
    showError("");
    const phone = $("phone").value.trim();
    if (!phone) return showError("Enter your M-Pesa phone number.");
    const btn = $("pay-btn");
    btn.disabled = true;
    try {
      const payment = await api(box.dataset.stkUrl, {
        method: "POST",
        body: JSON.stringify({ booking_reference: box.dataset.reference, phone }),
      });
      $("shown-phone").textContent = payment.phone.replace(/^254/, "0");
      show("waiting");
      poll(payment.id);
    } catch (err) {
      showError(err.message);
    } finally {
      btn.disabled = false;
    }
  }

  function poll(id) {
    let n = 0;
    clearInterval(timer);
    timer = setInterval(async () => {
      n += 1;
      $("countdown").textContent = `(${Math.max(0, MAX_POLLS - n) * POLL_MS / 1000}s left)`;
      try {
        const p = await api(box.dataset.statusUrl.replace("/0/", `/${id}/`));
        if (p.status === "SUCCESS") {
          clearInterval(timer);
          $("receipt").textContent = p.mpesa_receipt || "(arriving shortly)";
          show("success");
          setTimeout(() => (window.location.href = box.dataset.ticketUrl), 2000);
        } else if (p.status === "FAILED" || p.status === "CANCELLED") {
          clearInterval(timer);
          $("fail-msg").textContent = p.status === "CANCELLED"
            ? "You cancelled the request on your phone."
            : (p.result_desc || "The payment did not go through.");
          show("failed");
        }
      } catch (_) { /* transient network error - keep polling */ }
      if (n >= MAX_POLLS) {
        clearInterval(timer);
        $("fail-msg").textContent = "We haven't received confirmation yet. If money left your account, your booking will confirm shortly. Check 'My trips'.";
        show("failed");
      }
    }, POLL_MS);
  }

  $("pay-btn").addEventListener("click", startPayment);
  $("retry-btn").addEventListener("click", () => { showError(""); show("idle"); });
  $("phone").addEventListener("keydown", (e) => { if (e.key === "Enter") startPayment(); });
})();
