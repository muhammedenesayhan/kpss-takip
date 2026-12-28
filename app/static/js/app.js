/* Kamu Fırsat Public Web & PWA Interactive Engine (Zero Unsafe HTML, LocalStorage Favorites, AdSense Consent) */
(function () {
  "use strict";

  var THEME_KEY = "kf_theme";
  var PALETTE_KEY = "kf_palette";
  var CONSENT_KEY = "kf_cookie_consent";
  var FAV_LISTINGS_KEY = "kf_fav_listings_v1";
  var FAV_CENTRAL_KEY = "kf_fav_central_v1";

  var ALLOWED_THEMES = ["light", "dark", "amoled"];
  var ALLOWED_PALETTES = ["crimson", "cobalt", "emerald", "amber"];
  var LIGHT_THEME_COLORS = {
    crimson: "#B91C1C",
    cobalt: "#1D4ED8",
    emerald: "#047857",
    amber: "#B45309"
  };

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function trLower(value) {
    return String(value || "").toLocaleLowerCase("tr-TR");
  }

  function safeJsonParse(raw, fallback) {
    try {
      var parsed = JSON.parse(raw);
      return parsed == null ? fallback : parsed;
    } catch (_e) {
      return fallback;
    }
  }

  function readFavMap(key) {
    var raw = "";
    try {
      raw = localStorage.getItem(key) || "";
    } catch (_e) {
      return {};
    }
    var obj = safeJsonParse(raw, {});
    return obj && typeof obj === "object" && !Array.isArray(obj) ? obj : {};
  }

  function writeFavMap(key, map) {
    try {
      localStorage.setItem(key, JSON.stringify(map));
    } catch (_e) {
      // ignore storage quota failures
    }
  }

  var toastTimer = null;
  function showToast(message) {
    var el = document.getElementById("kf-toast");
    if (!el) return;
    el.textContent = message;
    el.hidden = false;
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      el.hidden = true;
    }, 2600);
  }

  function copyToClipboard(text, successMsg) {
    var value = String(text || "").trim();
    if (!value) return;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(value).then(function () {
        showToast(successMsg || "Kopyalandı: " + value);
      }).catch(function () {
        fallbackCopy(value, successMsg);
      });
    } else {
      fallbackCopy(value, successMsg);
    }
  }

  function fallbackCopy(value, successMsg) {
    var ta = document.createElement("textarea");
    ta.value = value;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try {
      document.execCommand("copy");
      showToast(successMsg || "Kopyalandı: " + value);
    } catch (_e) {
      showToast("Kod: " + value);
    }
    document.body.removeChild(ta);
  }

  /* ---- Theme & Palette Controls ---- */
  function updateThemeColorMeta(theme, palette) {
    var meta = document.querySelector('meta[name="theme-color"]');
    if (!meta) return;
    if (theme === "amoled") {
      meta.setAttribute("content", "#000000");
    } else if (theme === "dark") {
      meta.setAttribute("content", "#0B111E");
    } else {
      meta.setAttribute("content", LIGHT_THEME_COLORS[palette] || "#B91C1C");
    }
  }

  function applyThemeAndPalette(theme, palette) {
    var t = ALLOWED_THEMES.indexOf(theme) >= 0 ? theme : "light";
    var p = ALLOWED_PALETTES.indexOf(palette) >= 0 ? palette : "crimson";
    document.documentElement.setAttribute("data-theme", t);
    document.documentElement.setAttribute("data-palette", p);
    updateThemeColorMeta(t, p);
    try {
      localStorage.setItem(THEME_KEY, t);
      localStorage.setItem(PALETTE_KEY, p);
    } catch (_e) {}
    var themeSel = document.getElementById("kf-theme-select");
    if (themeSel) themeSel.value = t;
    var palSel = document.getElementById("kf-palette-select");
    if (palSel) palSel.value = p;
    var tBtns = document.querySelectorAll("[data-set-theme]");
    for (var i = 0; i < tBtns.length; i++) {
      var activeT = tBtns[i].getAttribute("data-set-theme") === t;
      tBtns[i].classList.toggle("active", activeT);
      tBtns[i].setAttribute("aria-pressed", activeT ? "true" : "false");
    }
    var pBtns = document.querySelectorAll("[data-set-palette]");
    for (var j = 0; j < pBtns.length; j++) {
      var activeP = pBtns[j].getAttribute("data-set-palette") === p;
      pBtns[j].classList.toggle("active", activeP);
      pBtns[j].setAttribute("aria-pressed", activeP ? "true" : "false");
    }
  }

  function initThemeControls() {
    var curTheme = "light";
    var curPalette = "crimson";
    try {
      curTheme = localStorage.getItem(THEME_KEY) || "light";
      curPalette = localStorage.getItem(PALETTE_KEY) || "crimson";
    } catch (_e) {}
    applyThemeAndPalette(curTheme, curPalette);

    var themeSel = document.getElementById("kf-theme-select");
    if (themeSel) {
      themeSel.addEventListener("change", function () {
        applyThemeAndPalette(themeSel.value, document.documentElement.getAttribute("data-palette") || "crimson");
      });
    }
    var palSel = document.getElementById("kf-palette-select");
    if (palSel) {
      palSel.addEventListener("change", function () {
        applyThemeAndPalette(document.documentElement.getAttribute("data-theme") || "light", palSel.value);
      });
    }
  }

  /* ---- CSP-Safe Logo Fallback & Auto-Submit / Multi-Code Chips ---- */
  function initLogoErrorFallback() {
    document.addEventListener("error", function (ev) {
      var target = ev.target;
      if (!target || target.tagName !== "IMG" || !target.classList.contains("inst-logo-img")) {
        return;
      }
      target.hidden = true;
      var box = target.parentElement;
      if (!box) return;
      var fallback = box.querySelector(".inst-logo-fallback");
      if (fallback) fallback.hidden = false;
    }, true);
  }

  function parseCodeList(raw) {
    var parts = String(raw || "").split(/[\s,;]+/);
    var out = [];
    for (var i = 0; i < parts.length; i++) {
      var c = parts[i].trim();
      if (c && out.indexOf(c) === -1) out.push(c);
    }
    return out;
  }

  function initFilterEnhancements() {
    document.addEventListener("change", function (ev) {
      var target = ev.target;
      if (!target || !target.hasAttribute("data-auto-submit")) return;
      if (target.form) target.form.submit();
    });

    document.addEventListener("click", function (ev) {
      var target = ev.target;
      if (!target) return;
      var chip = target.closest("[data-toggle-qual-code]");
      if (!chip) return;
      var toggleCode = (chip.getAttribute("data-toggle-qual-code") || "").trim();
      if (!toggleCode) return;
      var form = chip.closest("form");
      if (!form) return;
      var codeInput = form.querySelector('input[name="code"]');
      if (!codeInput) return;
      var codes = parseCodeList(codeInput.value);
      var idx = codes.indexOf(toggleCode);
      if (idx >= 0) {
        codes.splice(idx, 1);
      } else {
        codes.push(toggleCode);
      }
      codeInput.value = codes.join(",");
      form.submit();
    });
  }

  /* ---- Favorites Drawer & Toggle ---- */
  function refreshFavBadges() {
    var lMap = readFavMap(FAV_LISTINGS_KEY);
    var cMap = readFavMap(FAV_CENTRAL_KEY);
    var total = Object.keys(lMap).length + Object.keys(cMap).length;
    var badges = document.querySelectorAll("[data-kf-fav-count]");
    for (var i = 0; i < badges.length; i++) {
      badges[i].textContent = String(total);
    }

    var btns = document.querySelectorAll("[data-fav-toggle]");
    for (var j = 0; j < btns.length; j++) {
      var btn = btns[j];
      var kind = btn.getAttribute("data-fav-kind");
      var id = btn.getAttribute("data-fav-id");
      var active = kind === "central" ? Boolean(cMap[id]) : Boolean(lMap[id]);
      btn.setAttribute("aria-pressed", active ? "true" : "false");
      btn.textContent = active ? "★ Kayıtlı" : "☆ Kaydet";
    }
  }

  function renderFavDrawer() {
    var body = document.getElementById("kf-fav-drawer-body");
    if (!body) return;
    var lMap = readFavMap(FAV_LISTINGS_KEY);
    var cMap = readFavMap(FAV_CENTRAL_KEY);
    var lKeys = Object.keys(lMap);
    var cKeys = Object.keys(cMap);

    if (lKeys.length === 0 && cKeys.length === 0) {
      body.innerHTML =
        '<div class="info-box">Henüz tarayıcınıza kayıtlı ilan veya ÖSYM kadrosu yok. Herhangi bir ilan veya kadrodaki <strong>☆ Kaydet</strong> düğmesine basarak giriş yapmadan listenizi oluşturabilirsiniz.</div>';
      return;
    }

    var html = "";
    if (cKeys.length > 0) {
      html += '<h3 style="margin:6px 0 8px;">KPSS-2026/2 Merkezi Atama Kadrolarım (' + cKeys.length + ")</h3>";
      html += '<div style="display:flex;flex-direction:column;gap:8px;margin-bottom:16px;">';
      cKeys.forEach(function (code) {
        var item = cMap[code] || {};
        html += '<div class="card" style="padding:12px;">';
        html += '<div style="display:flex;justify-content:space-between;gap:8px;align-items:flex-start;">';
        html += '<div><strong>' + escapeHtml(item.institution || "Kurum") + '</strong>';
        html += '<div class="inst-meta">' + escapeHtml(item.title || "") + " · " + escapeHtml(item.province || "") + "</div>";
        html += '<div class="pills-row" style="margin-top:6px;"><span class="qual-code-tag">' + escapeHtml(code) + "</span></div></div>";
        html += '<div style="display:flex;gap:6px;">';
        html += '<button type="button" class="btn btn-soft btn-sm" data-copy-code="' + escapeHtml(code) + '">Kodu Kopyala</button>';
        html += '<button type="button" class="btn btn-outline btn-sm" data-fav-remove-kind="central" data-fav-remove-id="' + escapeHtml(code) + '">Kaldır</button>';
        html += "</div></div></div>";
      });
      html += "</div>";
    }

    if (lKeys.length > 0) {
      html += '<h3 style="margin:6px 0 8px;">Güncel Kamu İlanlarım (' + lKeys.length + ")</h3>";
      html += '<div style="display:flex;flex-direction:column;gap:8px;">';
      lKeys.forEach(function (id) {
        var item = lMap[id] || {};
        html += '<div class="card" style="padding:12px;">';
        html += '<div style="display:flex;justify-content:space-between;gap:8px;align-items:flex-start;">';
        html += '<div><a href="/ilan/' + encodeURIComponent(id) + '"><strong>' + escapeHtml(item.title || "İlan #" + id) + "</strong></a>";
        html += '<div class="inst-meta">' + escapeHtml(item.institution || "") + " · " + escapeHtml(item.locations || "") + "</div></div>";
        html += '<button type="button" class="btn btn-outline btn-sm" data-fav-remove-kind="listing" data-fav-remove-id="' + escapeHtml(id) + '">Kaldır</button>';
        html += "</div></div>";
      });
      html += "</div>";
    }
    body.innerHTML = html;
  }

  function openFavDrawer() {
    var modal = document.getElementById("kf-fav-modal");
    if (!modal) return;
    renderFavDrawer();
    modal.hidden = false;
  }

  function closeModals() {
    var modals = document.querySelectorAll(".backdrop");
    for (var i = 0; i < modals.length; i++) {
      modals[i].hidden = true;
    }
  }

  /* ---- Cookie Consent & Google AdSense ---- */
  var adsenseScriptLoaded = false;
  function loadAdsenseWithConsent(consentValue) {
    var cfg = window.__KF_ADSENSE__ || {};
    var clientId = String(cfg.clientId || "").trim();
    if (!clientId || clientId.indexOf("ca-pub-") !== 0) return;

    var slots = document.querySelectorAll("ins.adsbygoogle");
    if (!slots.length) return;

    if (consentValue !== "all") {
      window.adsbygoogle = window.adsbygoogle || [];
      window.adsbygoogle.requestNonPersonalizedAds = 1;
    }

    if (!adsenseScriptLoaded) {
      adsenseScriptLoaded = true;
      var existingScript = document.querySelector('script[src*="pagead2.googlesyndication.com/pagead/js/adsbygoogle.js"]');
      if (!existingScript) {
        var s = document.createElement("script");
        s.async = true;
        s.src = "https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=" + encodeURIComponent(clientId);
        s.crossOrigin = "anonymous";
        document.head.appendChild(s);
      }
    }

    for (var i = 0; i < slots.length; i++) {
      if (!slots[i].getAttribute("data-kf-pushed")) {
        slots[i].setAttribute("data-kf-pushed", "1");
        try {
          (window.adsbygoogle = window.adsbygoogle || []).push({});
        } catch (_e) {}
      }
    }
  }

  function initConsentAndAds() {
    var bar = document.getElementById("kf-consent-bar");
    var saved = "";
    try {
      saved = localStorage.getItem(CONSENT_KEY) || "";
    } catch (_e) {}

    if (saved === "all" || saved === "essential") {
      if (bar) bar.hidden = true;
      loadAdsenseWithConsent(saved);
    } else if (bar) {
      bar.hidden = false;
    }

    var acceptBtn = document.getElementById("kf-consent-accept");
    var essentialBtn = document.getElementById("kf-consent-essential");
    var reopenBtns = document.querySelectorAll("[data-kf-open-consent]");

    if (acceptBtn) {
      acceptBtn.addEventListener("click", function () {
        try { localStorage.setItem(CONSENT_KEY, "all"); } catch (_e) {}
        if (bar) bar.hidden = true;
        loadAdsenseWithConsent("all");
        showToast("Çerez ve reklam tercihleri kaydedildi.");
      });
    }
    if (essentialBtn) {
      essentialBtn.addEventListener("click", function () {
        try { localStorage.setItem(CONSENT_KEY, "essential"); } catch (_e) {}
        if (bar) bar.hidden = true;
        loadAdsenseWithConsent("essential");
        showToast("Yalnızca zorunlu çerezler ve kişiselleştirilmemiş reklam seçildi.");
      });
    }
    for (var i = 0; i < reopenBtns.length; i++) {
      reopenBtns[i].addEventListener("click", function (ev) {
        ev.preventDefault();
        if (bar) bar.hidden = false;
      });
    }
  }

  /* ---- Interactive Merkezi Atama Position Detail Modal ---- */
  function openCentralPositionModal(pos, triggerEl) {
    var modal = document.getElementById("kf-central-modal");
    var body = document.getElementById("kf-central-modal-body");
    if (!modal || !body || !pos) return;

    var periodWrap = triggerEl && triggerEl.closest ? triggerEl.closest("[data-period-ended]") : null;
    var isPeriodOpen = periodWrap ? periodWrap.getAttribute("data-period-ended") === "0" : false;
    var resultsUrl = periodWrap ? (periodWrap.getAttribute("data-results-url") || "").trim() : "";
    var applyUrl = (periodWrap && periodWrap.getAttribute("data-apply-url")) || "https://ais.osym.gov.tr";

    var qHtml = "";
    var quals = pos.qualifications || [];
    if (quals.length === 0) {
      qHtml = '<div class="info-box">Özel nitelik kodu bulunmamaktadır.</div>';
    } else {
      qHtml = '<div style="display:flex;flex-direction:column;gap:8px;">';
      quals.forEach(function (q) {
        qHtml += '<div class="card" style="padding:12px;">';
        qHtml += '<div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:6px;">';
        qHtml += '<span class="qual-code-tag">' + escapeHtml(q.code) + "</span>";
        qHtml += '<span class="pill pill-neutral">' + escapeHtml(categoryLabel(q.category)) + "</span>";
        qHtml += '<a class="btn btn-outline btn-sm" href="/nitelik-kodu/' + encodeURIComponent(q.code) + '">Kod Sayfası</a>';
        qHtml += "</div>";
        qHtml += '<div style="font-size:0.9rem;color:var(--text);">' + escapeHtml(q.summary) + "</div>";
        if (q.extended_detail) {
          qHtml += '<div class="info-box" style="margin-top:8px;font-size:0.83rem;white-space:pre-line;"><strong>Kılavuz Özel Şart Ayrıntısı:</strong>\n' + escapeHtml(q.extended_detail) + "</div>";
        }
        if (q.related_programs && q.related_programs.length) {
          qHtml += '<div style="margin-top:8px;font-size:0.81rem;color:var(--text-muted);"><strong>İlgili Alan / Programlar:</strong> ' + escapeHtml(q.related_programs.slice(0, 12).join(", ")) + (q.related_programs.length > 12 ? " (+" + (q.related_programs.length - 12) + " program)" : "") + "</div>";
        }
        qHtml += "</div>";
      });
      qHtml += "</div>";
    }

    var docsHtml = '<ul style="margin:6px 0 0 18px;padding:0;">';
    (pos.required_documents || []).forEach(function (d) {
      docsHtml += '<li style="margin-bottom:4px;font-size:0.87rem;">' + escapeHtml(d) + "</li>";
    });
    docsHtml += "</ul>";

    var cMap = readFavMap(FAV_CENTRAL_KEY);
    var isSaved = Boolean(cMap[pos.osym_code]);

    var statusPill = isPeriodOpen ? "" : '<span class="pill pill-warn">Sona Erdi · Arşiv</span>';
    var codeLabel = isPeriodOpen ? "ÖSYM Tercih Kodu" : "ÖSYM Kadro Kodu";
    var footerCtas = isPeriodOpen
      ? '<a href="' + escapeHtml(applyUrl) + '" target="_blank" rel="noopener noreferrer" class="btn btn-primary">ÖSYM AİS\'te Tercih Yap</a>' +
        '<a href="/merkezi-atama/rehber" class="btn btn-outline">Gerekli Belgeler Rehberi</a>'
      : '<a href="/merkezi-atama?view=min_scores" class="btn btn-primary">Taban Puanları</a>' +
        (resultsUrl ? '<a href="' + escapeHtml(resultsUrl) + '" target="_blank" rel="noopener noreferrer" class="btn btn-soft">ÖSYM Sonuç Sistemi</a>' : "") +
        '<a href="/merkezi-atama/rehber" class="btn btn-outline">Gerekli Belgeler Rehberi</a>';

    body.innerHTML =
      '<div class="pills-row" style="margin-bottom:8px;">' +
      '<span class="pill pill-accent">KPSS ' + escapeHtml(pos.kpss_score_type) + "</span>" +
      '<span class="pill pill-pos">' + escapeHtml(pos.quota) + " Kontenjan</span>" +
      '<span class="pill pill-neutral">' + escapeHtml(pos.employment_type || "") + "</span>" +
      statusPill +
      "</div>" +
      '<h2 style="margin:0 0 4px;font-size:1.15rem;">' + escapeHtml(pos.title) + "</h2>" +
      '<p style="margin:0 0 12px;color:var(--text-secondary);font-weight:600;">' + escapeHtml(pos.institution) + "</p>" +
      '<div class="info-box" style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;margin-bottom:12px;">' +
      '<div><div style="font-size:0.78rem;color:var(--text-muted);">' + escapeHtml(codeLabel) + '</div><strong style="font-size:1.12rem;font-family:monospace;">' + escapeHtml(pos.osym_code) + "</strong></div>" +
      '<div class="cta-row">' +
      '<button type="button" class="btn btn-soft btn-sm" data-copy-code="' + escapeHtml(pos.osym_code) + '">Kodu Kopyala</button>' +
      '<button type="button" class="btn btn-outline btn-sm" data-fav-toggle data-fav-kind="central" data-fav-id="' + escapeHtml(pos.osym_code) + '" data-fav-inst="' + escapeHtml(pos.institution) + '" data-fav-title="' + escapeHtml(pos.title) + '" data-fav-prov="' + escapeHtml(pos.province) + '">' + (isSaved ? "★ Kayıtlı" : "☆ Kaydet") + "</button>" +
      "</div></div>" +
      '<table class="meta-table" style="margin-bottom:14px;">' +
      "<tr><th>İl / İlçe</th><td>" + escapeHtml(pos.province) + " / " + escapeHtml(pos.district || "Merkez") + "</td></tr>" +
      (pos.unit_name && pos.unit_name !== "-" ? "<tr><th>Birim</th><td>" + escapeHtml(pos.unit_name) + "</td></tr>" : "") +
      "<tr><th>Teşkilat / Sınıf</th><td>" + escapeHtml(pos.organization || "-") + (pos.service_class ? " · " + escapeHtml(pos.service_class) : "") + (pos.degree ? " · Derece " + escapeHtml(pos.degree) : "") + "</td></tr>" +
      "<tr><th>SBB Kayıt No</th><td>" + escapeHtml(pos.sbb_record_no || "-") + "</td></tr>" +
      "</table>" +
      '<h3 style="margin:12px 0 6px;font-size:1rem;">Gerekli Belgeler Kontrol Listesi</h3>' +
      '<div class="info-box" style="margin-bottom:14px;">' + docsHtml + "</div>" +
      '<h3 style="margin:12px 0 8px;font-size:1rem;">Nitelik Kodları ve Tam Anlamları (' + quals.length + ")</h3>" +
      qHtml +
      '<div class="cta-row" style="margin-top:16px;">' +
      footerCtas +
      "</div>";

    modal.hidden = false;
    refreshFavBadges();
  }

  function categoryLabel(cat) {
    var map = {
      education: "Eğitim",
      certificate: "Sertifika",
      driver_license: "Sürücü Belgesi",
      language: "Yabancı Dil",
      security: "Güvenlik",
      gender_age: "Cinsiyet / Yaş",
      special_condition: "Özel Şart"
    };
    return map[cat] || "Özel Şart";
  }

  function initCentralDetailTriggers() {
    document.addEventListener("click", function (ev) {
      var target = ev.target;
      if (!target) return;

      var copyBtn = target.closest("[data-copy-code]");
      if (copyBtn) {
        copyToClipboard(copyBtn.getAttribute("data-copy-code"), "ÖSYM kodu kopyalandı: " + copyBtn.getAttribute("data-copy-code"));
        return;
      }

      var openFavBtn = target.closest("[data-kf-open-favs]");
      if (openFavBtn) {
        ev.preventDefault();
        openFavDrawer();
        return;
      }

      var openAppearBtn = target.closest("[data-kf-open-appearance]");
      if (openAppearBtn) {
        ev.preventDefault();
        var appearModal = document.getElementById("kf-appearance-modal");
        if (appearModal) appearModal.hidden = false;
        return;
      }

      var setThemeBtn = target.closest("[data-set-theme]");
      if (setThemeBtn) {
        applyThemeAndPalette(
          setThemeBtn.getAttribute("data-set-theme"),
          document.documentElement.getAttribute("data-palette") || "crimson"
        );
        showToast("Tema güncellendi.");
        return;
      }

      var setPaletteBtn = target.closest("[data-set-palette]");
      if (setPaletteBtn) {
        applyThemeAndPalette(
          document.documentElement.getAttribute("data-theme") || "light",
          setPaletteBtn.getAttribute("data-set-palette")
        );
        showToast("Renk paleti güncellendi.");
        return;
      }

      var filterToggleBtn = target.closest("[data-mobile-filter-toggle]");
      if (filterToggleBtn) {
        var formEl = filterToggleBtn.closest("form");
        var bodyEl = formEl ? formEl.querySelector("[data-mobile-filter-body]") : null;
        if (bodyEl) {
          var collapsed = bodyEl.classList.toggle("is-collapsed");
          filterToggleBtn.setAttribute("aria-expanded", collapsed ? "false" : "true");
        }
        return;
      }

      var closeBtn = target.closest("[data-kf-close-modal]");
      if (closeBtn || target.classList.contains("backdrop")) {
        closeModals();
        return;
      }

      var favBtn = target.closest("[data-fav-toggle]");
      if (favBtn) {
        var kind = favBtn.getAttribute("data-fav-kind");
        var id = favBtn.getAttribute("data-fav-id");
        var key = kind === "central" ? FAV_CENTRAL_KEY : FAV_LISTINGS_KEY;
        var map = readFavMap(key);
        if (map[id]) {
          delete map[id];
          showToast("Kayıtlardan kaldırıldı.");
        } else {
          map[id] = kind === "central"
            ? {
                institution: favBtn.getAttribute("data-fav-inst") || "",
                title: favBtn.getAttribute("data-fav-title") || "",
                province: favBtn.getAttribute("data-fav-prov") || ""
              }
            : {
                institution: favBtn.getAttribute("data-fav-inst") || "",
                title: favBtn.getAttribute("data-fav-title") || "",
                locations: favBtn.getAttribute("data-fav-loc") || ""
              };
          showToast("Tarayıcınıza kaydedildi.");
        }
        writeFavMap(key, map);
        refreshFavBadges();
        return;
      }

      var remBtn = target.closest("[data-fav-remove-kind]");
      if (remBtn) {
        var rKind = remBtn.getAttribute("data-fav-remove-kind");
        var rId = remBtn.getAttribute("data-fav-remove-id");
        var rKey = rKind === "central" ? FAV_CENTRAL_KEY : FAV_LISTINGS_KEY;
        var rMap = readFavMap(rKey);
        delete rMap[rId];
        writeFavMap(rKey, rMap);
        refreshFavBadges();
        renderFavDrawer();
        return;
      }

      var posTrigger = target.closest("[data-central-pos-json]");
      if (posTrigger && !target.closest("a,button")) {
        var raw = posTrigger.getAttribute("data-central-pos-json");
        var posObj = safeJsonParse(raw, null);
        if (posObj) openCentralPositionModal(posObj, posTrigger);
        return;
      }

      var posBtn = target.closest("[data-central-open-btn]");
      if (posBtn) {
        var card = posBtn.closest("[data-central-pos-json]");
        if (card) {
          var obj = safeJsonParse(card.getAttribute("data-central-pos-json"), null);
          if (obj) openCentralPositionModal(obj, card);
        }
        return;
      }
    });

    document.addEventListener("input", function (ev) {
      var dup = ev.target && ev.target.closest ? ev.target.closest("[data-sync-search]") : null;
      if (!dup) return;
      var targetSel = dup.getAttribute("data-sync-search");
      var realInput = targetSel ? document.querySelector(targetSel) : null;
      if (realInput) realInput.value = dup.value;
    });

    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape") closeModals();
    });
  }

  function registerServiceWorker() {
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(function () {});
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    initThemeControls();
    initLogoErrorFallback();
    initFilterEnhancements();
    refreshFavBadges();
    initCentralDetailTriggers();
    initConsentAndAds();
    registerServiceWorker();
  });
})();
