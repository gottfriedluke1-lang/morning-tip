/* Peek panel: links open inside the page instead of leaving it.
   - Player/coach names: a quick card from the morning's data, plus the profile page when the site allows framing.
   - Other links: shown in the panel when the site allows framing, otherwise an "Open" button.
   Profiles come from <script id="profiles" type="application/json">, written by render.py. */
(function () {
  // Sites that allow being shown inside another page. Others block it (X, CBS, most school sites).
  var FRAMEABLE = ["espn.com", "sports-reference.com", "youtube.com", "youtube-nocookie.com", "barttorvik.com", "ncaa.com"];
  var profiles = {};
  try { profiles = JSON.parse(document.getElementById("profiles").textContent || "{}"); } catch (e) {}

  var sheet = document.createElement("div");
  sheet.className = "peek";
  sheet.hidden = true;
  sheet.setAttribute("role", "dialog");
  sheet.setAttribute("aria-modal", "true");
  sheet.innerHTML =
    '<div class="peek-backdrop" data-close></div>' +
    '<div class="peek-panel">' +
    '  <div class="peek-bar"><span class="peek-title"></span>' +
    '    <a class="peek-open" target="_blank" rel="noopener">Open ↗</a>' +
    '    <button class="peek-close" type="button" data-close aria-label="Close">✕</button></div>' +
    '  <div class="peek-card"></div>' +
    '  <div class="peek-frame-wrap"><iframe class="peek-frame" title="Linked page" referrerpolicy="no-referrer"></iframe></div>' +
    '  <p class="peek-blocked" hidden>This site doesn\'t allow previews inside other pages. Use <b>Open ↗</b> to view it.</p>' +
    '</div>';
  document.body.appendChild(sheet);
  var title = sheet.querySelector(".peek-title"), open = sheet.querySelector(".peek-open"),
      card = sheet.querySelector(".peek-card"), frame = sheet.querySelector(".peek-frame"),
      wrap = sheet.querySelector(".peek-frame-wrap"), blocked = sheet.querySelector(".peek-blocked");

  function host(u) { try { return new URL(u).hostname.replace(/^www\./, ""); } catch (e) { return ""; } }
  function frameable(u) { var h = host(u); return FRAMEABLE.some(function (d) { return h === d || h.endsWith("." + d); }); }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function frameSrc(u) {
    var m = u.match(/youtube\.com\/watch\?v=([A-Za-z0-9_-]{11})/) || u.match(/youtu\.be\/([A-Za-z0-9_-]{11})/);
    return m ? "https://www.youtube-nocookie.com/embed/" + m[1] + "?autoplay=1" : u;
  }

  function renderCard(p) {
    var rows = (p.facts || []).map(function (f) { return '<div><span class="k">' + esc(f[0]) + '</span> ' + esc(f[1]) + "</div>"; }).join("");
    return '<div class="peek-name">' + esc(p.name) + '</div>' +
      (p.sub ? '<div class="peek-sub">' + esc(p.sub) + "</div>" : "") +
      (rows ? '<div class="peek-facts">' + rows + "</div>" : "");
  }

  function show(a) {
    var url = a.href, p = profiles[url];
    title.textContent = p ? p.name : (a.textContent || host(url)).trim().slice(0, 80);
    open.href = url;
    card.innerHTML = p ? renderCard(p) : "";
    card.hidden = !p;
    if (frameable(url)) {
      frame.src = frameSrc(url); wrap.hidden = false; blocked.hidden = true;
    } else {
      frame.removeAttribute("src"); wrap.hidden = true; blocked.hidden = false;
    }
    sheet.hidden = false;
    document.documentElement.classList.add("peek-on");
    sheet.querySelector(".peek-close").focus();
  }
  function hide() {
    sheet.hidden = true; frame.removeAttribute("src");
    document.documentElement.classList.remove("peek-on");
  }

  document.addEventListener("click", function (e) {
    if (e.target.closest("[data-close]")) { hide(); return; }
    var a = e.target.closest("a[href^='http']");
    if (!a || a.closest(".peek") || a.closest(".twitter-tweet") || e.metaKey || e.ctrlKey || e.shiftKey) return;
    if (a.classList.contains("no-peek") || host(a.href) === location.hostname) return;
    e.preventDefault();
    show(a);
  });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && !sheet.hidden) hide(); });
})();
