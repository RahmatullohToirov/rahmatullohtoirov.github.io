// The page replays measured values, with no model downloads or network calls.
(() => {
  const study = window.lossStudy;
  if (!study) return;
  const { records, reference, losses } = study;
  const byId = id => document.getElementById(id);
  const tiles = document.querySelectorAll(".slots > div");
  const slider = byId("permutation");
  const values = records.map(row => row[1]);
  function show(index, updateUrl = true) {
    const [ids, original, proposed] = records[index];
    const order = ids.slice(0, 5);
    tiles.forEach((tile, i) => {
      tile.firstElementChild.textContent = ids[i];
      tile.lastElementChild.textContent = losses[ids[i]].toFixed(4);
    });
    byId("repeat-text").textContent =
      `${ids[5]}, ${ids[6]} and ${ids[7]} repeat to fill the last batch. Each tile shows one sequence and its loss.`;
    byId("original").textContent = original.toFixed(6);
    byId("proposed").textContent = proposed.toFixed(6);
    const delta = original - reference;
    byId("effect").textContent =
      `In order ${order}, the original is ${Math.abs(delta).toFixed(6)} ${delta > 0 ? "above" : "below"} the reference.`;
    byId("letters").textContent = order;
    byId("which").textContent = index + 1;
    slider.value = index + 1;
    slider.setAttribute("aria-valuetext", `${index + 1} of 120, ${order.split("").join(", ")}`);
    if (updateUrl) history.replaceState(null, "", "#" + order);
  }
  function fromUrl() {
    const key = location.hash.slice(1);
    const index = records.findIndex(([ids]) => ids.slice(0, 5) === key);
    show(Math.max(index, 0), false);
  }
  slider.oninput = () => show(slider.valueAsNumber - 1);
  byId("lowest").onclick = () => show(values.indexOf(Math.min(...values)));
  byId("highest").onclick = () => show(values.indexOf(Math.max(...values)));
  byId("first").onclick = () => show(0);
  window.addEventListener("hashchange", fromUrl);
  fromUrl();
  byId("order-controls").hidden = false;
})();
