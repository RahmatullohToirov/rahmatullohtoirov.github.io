// Show all four thresholds together. The highlighted row also drives the summary.
(() => {
  const form = document.querySelector(".filters");
  const panel = JSON.parse(document.getElementById("panel").textContent);
  const el = (id) => document.getElementById(id);
  const body = document.querySelector(".threshold-table tbody");
  const signed = (n) => (n > 0 ? "+" + n : String(n));
  function update() {
    const { agent, control, plan, minimum } = Object.fromEntries(new FormData(form));
    const rows = panel.filter((r) => r.agent === agent && r.control === control && r.plan === plan);
    const active = rows.find((r) => r.minimum === Number(minimum));
    const delta = active.workflow - active.standard;
    const flips = active.gained + active.lost;
    const result =
      delta === 0
        ? "No net change"
        : Math.abs(delta) +
          (delta > 0 ? " more" : " fewer") +
          (Math.abs(delta) === 1 ? " task passed" : " tasks passed");
    const setting = [
      agent,
      control === "solo" ? "Solo" : "Shared",
      plan === "none" ? "No plan" : "Supplied plan",
    ].join(" / ");
    el("selected-setting").textContent = setting;
    el("before").textContent = active.standard;
    el("after").textContent = active.workflow;
    el("explorer").hash = [agent, control, plan].join("/");
    body.replaceChildren();
    for (const row of rows) {
      const tr = body.insertRow();
      if (row === active) tr.setAttribute("aria-current", "true");
      const th = document.createElement("th");
      th.scope = "row";
      th.textContent = row.minimum + "/4";
      tr.append(th);
      for (const value of [
        row.standard,
        row.workflow,
        row.gained,
        row.lost,
        signed(row.workflow - row.standard),
      ])
        tr.insertCell().textContent = value;
    }
    el("outcome").textContent =
      "At least " +
      minimum +
      " of 4 successes. " +
      result +
      ". " +
      flips +
      (flips === 1 ? " task switched" : " tasks switched") +
      " outcomes.";
  }
  form.addEventListener("change", update);
  window.addEventListener("pageshow", update);
  update();
  form.hidden = false;
})();
