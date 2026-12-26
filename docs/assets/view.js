"use strict";
const byId = (id) => document.getElementById(id);
const limit = byId("limit"),
  select = byId("question");
const positions = ranks.map(() => {
  const el = document.createElement("i");
  byId("dots").append(el);
  return el;
});
let expanded = false;
function category([id, source, a, b, c, d], k) {
  if ((a !== b && Math.min(a, b) <= k) || (c !== d && Math.min(c, d) <= k)) return "visible";
  return a !== b || c !== d ? "below" : "same";
}
const cutoff = () => (limit ? Number(limit.value) : 10);
function draw() {
  const k = cutoff();
  const n = { visible: 0, below: 0, same: 0 };
  ranks.forEach((r, i) => {
    const group = category(r, k);
    n[group] += 1;
    positions[i].className = group;
  });
  byId("dots").classList.toggle("expanded", expanded);
  byId("all").setAttribute("aria-pressed", String(expanded));
  byId("top").setAttribute("aria-pressed", String(!expanded));
  byId("visible").textContent = n.visible;
  byId("hiddenCount").textContent = n.below;
  byId("same").textContent = n.same;
  byId("total").textContent = n.visible + (expanded ? n.below : 0);
  byId("scope").textContent = expanded
    ? "queries changed rank overall"
    : "queries changed score in the top " + k;
  byId("kkey").textContent = byId("ktoggle").textContent = k;
  byId("summary").textContent = expanded
    ? "Each dot is one query. For " +
      n.below +
      " queries, the source passage moved only below the cutoff."
    : "Each dot is one query. Changing only the apostrophes moved the source passage in 601 of 900 searches.";
  if (limit) {
    byId("value").value = k;
    show();
  }
}
function show() {
  const r = ranks[select.selectedIndex];
  byId("caption").textContent = r[0] + " · Source " + r[1];
  const tbody = byId("pairs");
  tbody.replaceChildren();
  ["E5", "MiniLM"].forEach((name, j) => {
    const a = r[2 + 2 * j],
      b = r[3 + 2 * j],
      gain = a - b;
    const row = tbody.insertRow();
    const th = document.createElement("th");
    th.scope = "row";
    th.textContent = name;
    row.append(th);
    for (const value of [a, b, (gain > 0 ? "+" : "") + gain]) row.insertCell().textContent = value;
  });
  const k = cutoff();
  byId("interpret").textContent = {
    visible: "At least one encoder’s nDCG@" + k + " changed.",
    below: "The passage moved, but neither encoder’s nDCG@" + k + " changed.",
    same: "Both encoders kept the passage in the same position across spellings.",
  }[category(r, k)];
}
byId("all").onclick = () => {
  expanded = true;
  draw();
};
byId("top").onclick = () => {
  expanded = false;
  draw();
};
if (limit) {
  for (const row of ranks) select.add(new Option(row[0], row[0]));
  const readHash = () => {
    select.value = ranks.some((r) => r[0] === location.hash.slice(1))
      ? location.hash.slice(1)
      : "q325";
    show();
  };
  readHash();
  window.addEventListener("hashchange", readHash);
  function pick(by) {
    select.selectedIndex = (select.selectedIndex + by + ranks.length) % ranks.length;
    history.replaceState(null, "", "#" + select.value);
    show();
  }
  byId("prev").onclick = () => pick(-1);
  byId("next").onclick = () => pick(1);
  select.onchange = () => pick(0);
  limit.oninput = draw;
  byId("reset").onclick = () => {
    limit.value = 10;
    expanded = false;
    draw();
  };
}
draw();
