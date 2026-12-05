// Phones: a slim bar at the bottom shows the main result while the results card is off screen.
(function () {
  var grid = document.querySelector(".calc-grid");
  if (!grid || !("IntersectionObserver" in window)) return;
  var val = grid.querySelector(".result-value[data-primary]") || grid.querySelector(".result-value");
  if (!val) return;
  var card = val.closest(".calc-card") || grid;
  var row = val.closest(".result-row");
  var labelEl = row && row.querySelector(".result-label");
  var label = labelEl ? labelEl.childNodes[0].textContent.trim() : "Result";

  var bar = document.createElement("div");
  bar.className = "result-bar";
  bar.setAttribute("aria-hidden", "true");
  bar.innerHTML = '<span class="result-bar-label"></span><span class="result-bar-value"></span><span class="result-bar-go">All results ↓</span>';
  bar.querySelector(".result-bar-label").textContent = label;
  document.body.appendChild(bar);

  var mq = window.matchMedia("(max-width: 760px)");
  var gridVisible = false, cardVisible = false;

  function render() {
    var v = val.textContent.trim();
    bar.querySelector(".result-bar-value").textContent = v;
    var show = mq.matches && gridVisible && !cardVisible && v !== "" && v !== "—";
    bar.classList.toggle("is-visible", show);
  }

  new IntersectionObserver(function (e) { gridVisible = e[0].isIntersecting; render(); }).observe(grid);
  new IntersectionObserver(function (e) { cardVisible = e[0].isIntersecting; render(); }, { threshold: 0.2 }).observe(card);
  new MutationObserver(render).observe(val, { childList: true, characterData: true, subtree: true });
  if (mq.addEventListener) mq.addEventListener("change", render);

  bar.addEventListener("click", function () {
    card.scrollIntoView({ behavior: "smooth", block: "start" });
  });
})();
