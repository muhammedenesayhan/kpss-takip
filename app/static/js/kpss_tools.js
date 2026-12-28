/* Kamu Fırsat KPSS Tools (Score Calculator + Curriculum Progress Tracker)
 * Strict CSP-compatible (zero inline handlers), XSS-safe (escapeHtml everywhere).
 */
(function () {
  "use strict";

  var CALC_STORAGE_KEY = "kf_kpss_calc_v1";
  var PROGRESS_STORAGE_KEY = "kf_kpss_progress_v1";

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

  function readSavedState(key) {
    try {
      return safeJsonParse(localStorage.getItem(key) || "{}", {});
    } catch (_e) {
      // Depolama engelliyse araçlar bu sekmede çalışmaya devam eder.
      return {};
    }
  }

  function clampNum(val, min, max) {
    var n = Number(val);
    if (!Number.isFinite(n) || n < min) return min;
    if (n > max) return max;
    return n;
  }

  function fmtScore(val) {
    return Number(val || 0).toFixed(3);
  }

  function fmtNet(val) {
    return Number(val || 0).toFixed(2);
  }

  function fmtInt(val) {
    try {
      return new Intl.NumberFormat("tr-TR").format(Math.round(Number(val || 0)));
    } catch (_e) {
      return String(Math.round(Number(val || 0)));
    }
  }

  function fmtPct(val) {
    return Number(val || 0).toFixed(2).replace(".", ",");
  }

  function mapExamToCentralLevel(examId) {
    if (examId === "ortaogretim") return "ortaogretim";
    if (examId === "onlisans") return "onlisans";
    if (examId === "ekpss") return "all";
    return "lisans";
  }

  /* =====================================================================
   * 1. KPSS Score Calculator (Multi-Year, All Score Types P94/P93/P1-P48/P10/P121/EKPSS)
   * ===================================================================== */
  function initCalculator() {
    var root = document.getElementById("kf-calc-root");
    var cfgEl = document.getElementById("kf-calc-config");
    if (!root || !cfgEl) return;

    var cfg = safeJsonParse(cfgEl.textContent || "{}", null);
    if (!cfg || !cfg.exam_groups || !cfg.score_types) return;

    var examMap = {};
    cfg.exam_groups.forEach(function (g) { examMap[g.id] = g; });
    var branchMap = {};
    (cfg.oabt_branches || []).forEach(function (b) { branchMap[b.code] = b; });

    var saved = readSavedState(CALC_STORAGE_KEY);
    if (!saved || typeof saved !== "object") saved = {};

    var initialExam = examMap[root.getAttribute("data-initial-exam")] ? root.getAttribute("data-initial-exam") : "ortaogretim";
    var state = {
      exam: initialExam,
      oabtBranch: branchMap[saved.oabtBranch] ? saved.oabtBranch : "sinif",
      inputs: saved.inputs && typeof saved.inputs === "object" ? saved.inputs : {},
      scoreFilter: "",
      isSample: typeof saved.isSample === "boolean" ? saved.isSample : false
    };

    var tabsWrap = document.getElementById("kf-calc-tabs");
    var titleEl = document.getElementById("kf-calc-exam-title");
    var descEl = document.getElementById("kf-calc-exam-desc");
    var sampleBadgeEl = document.getElementById("kf-calc-sample-badge");
    var sampleBannerEl = document.getElementById("kf-calc-sample-banner");
    var sampleClearBtn = document.getElementById("kf-calc-sample-clear-btn");
    var branchWrap = document.getElementById("kf-oabt-branch-wrap");
    var branchSel = document.getElementById("kf-oabt-branch");
    var inputsWrap = document.getElementById("kf-calc-inputs");
    var warningEl = document.getElementById("kf-calc-warning");
    var resultsWrap = document.getElementById("kf-calc-results");
    var summaryCards = document.getElementById("kf-calc-summary-cards");
    var tableSub = document.getElementById("kf-calc-table-sub");
    var thead = document.getElementById("kf-calc-thead");
    var tbody = document.getElementById("kf-calc-tbody");
    var scoreFilterWrap = document.getElementById("kf-calc-score-filter-wrap");
    var scoreFilterInput = document.getElementById("kf-calc-score-filter");
    var sampleBtn = document.getElementById("kf-calc-sample-btn");
    var clearBtn = document.getElementById("kf-calc-clear-btn");
    var submitBtn = document.getElementById("kf-calc-submit-btn");

    function persist() {
      try {
        localStorage.setItem(CALC_STORAGE_KEY, JSON.stringify({
          exam: state.exam,
          oabtBranch: state.oabtBranch,
          inputs: state.inputs,
          isSample: Boolean(state.isSample)
        }));
      } catch (_e) {}
    }

    function matchesSample(examId) {
      var exam = examMap[examId];
      if (!exam || !exam.sample) return false;
      var hasNonZero = false;
      for (var i = 0; i < exam.tests.length; i++) {
        var tk = exam.tests[i];
        var sPair = exam.sample[tk];
        if (!sPair) return false;
        var entry = state.inputs[tk] || {};
        var cRaw = entry.correct == null ? "" : String(entry.correct).trim();
        var wRaw = entry.wrong == null ? "" : String(entry.wrong).trim();
        var cVal = cRaw === "" ? 0 : Number(cRaw.replace(",", "."));
        var wVal = wRaw === "" ? 0 : Number(wRaw.replace(",", "."));
        if (cVal !== Number(sPair[0]) || wVal !== Number(sPair[1])) return false;
        if (cVal > 0 || wVal > 0) hasNonZero = true;
      }
      return hasNonZero;
    }

    if (typeof saved.isSample !== "boolean" || saved.exam !== state.exam) {
      state.isSample = matchesSample(state.exam);
    }

    function updateSampleUI() {
      var show = Boolean(state.isSample);
      if (sampleBadgeEl) sampleBadgeEl.hidden = !show;
      if (sampleBannerEl) sampleBannerEl.hidden = !show;
    }

    function parseRawNumber(raw) {
      var s = raw == null ? "" : String(raw).trim();
      if (s === "") return { empty: true, ok: true, value: 0 };
      var n = Number(s.replace(",", "."));
      if (!Number.isFinite(n)) return { empty: false, ok: false, value: NaN };
      return { empty: false, ok: true, value: n };
    }

    function getRawPair(testKey) {
      var entry = state.inputs[testKey] || {};
      return {
        correct: entry.correct == null ? "0" : String(entry.correct),
        wrong: entry.wrong == null ? "0" : String(entry.wrong)
      };
    }

    function setRawPair(testKey, correct, wrong) {
      state.inputs[testKey] = {
        correct: correct == null ? "" : String(correct),
        wrong: wrong == null ? "" : String(wrong)
      };
    }

    function validateTest(testKey) {
      var spec = cfg.tests[testKey];
      var pair = getRawPair(testKey);
      var cParsed = parseRawNumber(pair.correct);
      var wParsed = parseRawNumber(pair.wrong);
      if (!cParsed.ok || !wParsed.ok) {
        return {
          valid: false,
          correct: cParsed.value,
          wrong: wParsed.value,
          error: spec.label + " testinde lütfen geçerli sayısal değerler girin."
        };
      }
      var c = cParsed.value;
      var w = wParsed.value;
      if (!Number.isInteger(c) || !Number.isInteger(w)) {
        return { valid: false, correct: c, wrong: w, error: spec.label + " için tam sayı girin." };
      }
      if (c < 0 || w < 0) {
        return {
          valid: false,
          correct: c,
          wrong: w,
          error: spec.label + " testinde negatif değer girilemez."
        };
      }
      if (c > spec.max) {
        return {
          valid: false,
          correct: c,
          wrong: w,
          error: spec.label + " testinde doğru sayısı en fazla " + spec.max + " olabilir (girilen: " + c + ")."
        };
      }
      if (w > spec.max) {
        return {
          valid: false,
          correct: c,
          wrong: w,
          error: spec.label + " testinde yanlış sayısı en fazla " + spec.max + " olabilir (girilen: " + w + ")."
        };
      }
      if (c + w > spec.max) {
        var total = Math.round((c + w) * 100) / 100;
        return {
          valid: false,
          correct: c,
          wrong: w,
          error: spec.label + " testinde doğru (" + c + ") + yanlış (" + w + ") toplamı " + total + " oldu. En fazla " + spec.max + " soru girebilirsiniz."
        };
      }
      return {
        valid: true,
        correct: c,
        wrong: w,
        error: ""
      };
    }

    function syncTestCardValidation(testKey) {
      var card = inputsWrap.querySelector('[data-test-key="' + testKey + '"]');
      if (!card) return;
      var res = validateTest(testKey);
      var netEl = card.querySelector("[data-calc-net]");
      var errEl = card.querySelector("[data-calc-error]");
      var cInput = card.querySelector('[data-calc-field="correct"]');
      var wInput = card.querySelector('[data-calc-field="wrong"]');
      card.classList.toggle("is-invalid", !res.valid);
      if (cInput) cInput.setAttribute("aria-invalid", res.valid ? "false" : "true");
      if (wInput) wInput.setAttribute("aria-invalid", res.valid ? "false" : "true");
      if (res.valid) {
        if (netEl) netEl.textContent = fmtNet(res.correct - res.wrong / 4.0);
        if (errEl) {
          errEl.textContent = "";
          errEl.hidden = true;
        }
      } else {
        if (netEl) netEl.textContent = "—";
        if (errEl) {
          errEl.textContent = res.error;
          errEl.hidden = false;
        }
      }
    }

    function renderInputs() {
      var exam = examMap[state.exam];
      if (!exam) return;

      titleEl.textContent = exam.label;
      descEl.textContent = exam.description;
      branchWrap.hidden = state.exam !== "oabt";
      if (branchSel) branchSel.value = state.oabtBranch;

      var tabs = tabsWrap.querySelectorAll("[data-calc-exam]");
      for (var i = 0; i < tabs.length; i++) {
        var active = tabs[i].getAttribute("data-calc-exam") === state.exam;
        tabs[i].classList.toggle("active", active);
        tabs[i].setAttribute("aria-selected", active ? "true" : "false");
      }

      var html = "";
      exam.tests.forEach(function (testKey) {
        var spec = cfg.tests[testKey];
        var rawPair = getRawPair(testKey);
        var check = validateTest(testKey);
        var netText = check.valid ? fmtNet(check.correct - check.wrong / 4.0) : "—";
        html +=
          '<div class="calc-test-card' + (check.valid ? "" : " is-invalid") + '" data-test-key="' + escapeHtml(testKey) + '">' +
            '<div class="calc-test-head">' +
              '<strong>' + escapeHtml(spec.label) + '</strong>' +
              '<span class="pill pill-neutral">' + escapeHtml(spec.max) + ' soru</span>' +
            '</div>' +
            '<div class="calc-test-fields">' +
              '<label class="calc-field">' +
                '<span>Doğru</span>' +
                '<input type="number" inputmode="decimal" min="0" max="' + escapeHtml(spec.max) + '" step="1" class="input" aria-invalid="' + (check.valid ? "false" : "true") + '" data-calc-field="correct" data-calc-test="' + escapeHtml(testKey) + '" value="' + escapeHtml(rawPair.correct) + '" />' +
              '</label>' +
              '<label class="calc-field">' +
                '<span>Yanlış</span>' +
                '<input type="number" inputmode="decimal" min="0" max="' + escapeHtml(spec.max) + '" step="1" class="input" aria-invalid="' + (check.valid ? "false" : "true") + '" data-calc-field="wrong" data-calc-test="' + escapeHtml(testKey) + '" value="' + escapeHtml(rawPair.wrong) + '" />' +
              '</label>' +
              '<div class="calc-net-box">' +
                '<span>Net</span>' +
                '<strong data-calc-net="' + escapeHtml(testKey) + '">' + escapeHtml(netText) + '</strong>' +
              '</div>' +
            '</div>' +
            '<div class="calc-field-error" data-calc-error="' + escapeHtml(testKey) + '" role="alert"' + (check.valid ? " hidden" : "") + '>' + escapeHtml(check.error) + '</div>' +
          '</div>';
      });
      inputsWrap.innerHTML = html;
      scoreFilterWrap.hidden = state.exam !== "lisans_a";
      updateSampleUI();
    }

    function resolveRankDistKey(group, scoreCode) {
      var dists = cfg.rank_distributions || {};
      if (group === "ekpss") {
        var upper = String(scoreCode || "").toUpperCase();
        if (upper === "EKPSSP1") return "ekpss_p1";
        if (upper === "EKPSSP2") return "ekpss_p2";
        return "ekpss_p3";
      }
      if (dists[group]) return group;
      return "lisans_b";
    }

    function estimateRank(score, scoreDef, branchObj) {
      var s = Number(score || 0);
      if (!Number.isFinite(s) || s <= 0) return null;
      var dists = cfg.rank_distributions || {};
      var distKey = resolveRankDistKey(scoreDef.group, scoreDef.code);
      var dist = dists[distKey];
      if (!dist || !Array.isArray(dist.anchors) || dist.anchors.length < 2) return null;

      var total = Number(dist.total_candidates || 100000);
      if (distKey === "oabt" && branchObj && Number(branchObj.candidates) > 0) {
        total = Number(branchObj.candidates);
      }

      if (s >= 99.999) {
        return {
          estimatedRank: 1,
          rankMin: 1,
          rankMax: 1,
          percentile: 0.01,
          totalCandidates: total
        };
      }

      var anchors = dist.anchors;
      var frac = 1.0;
      for (var idx = 0; idx < anchors.length - 1; idx++) {
        var sHi = Number(anchors[idx][0]);
        var fHi = Number(anchors[idx][1]);
        var sLo = Number(anchors[idx + 1][0]);
        var fLo = Number(anchors[idx + 1][1]);
        if (s >= sLo) {
          var span = sHi - sLo;
          var t = span > 0 ? Math.max(0, Math.min(1, (s - sLo) / span)) : 1;
          var logF = Math.log10(fLo) + t * (Math.log10(fHi) - Math.log10(fLo));
          frac = Math.max(0, Math.min(1, Math.pow(10, logF)));
          break;
        }
      }

      var estRank = Math.max(1, Math.min(total, Math.round(frac * total)));
      var rMin = Math.max(1, Math.round(estRank * 0.85));
      var rMax = Math.min(total, Math.max(estRank, Math.round(estRank * 1.15)));
      var pct = Math.round(Math.max(0.01, Math.min(100, (estRank / total) * 100)) * 100) / 100;

      return {
        estimatedRank: estRank,
        rankMin: rMin,
        rankMax: rMax,
        percentile: pct,
        totalCandidates: total
      };
    }

    function calculate() {
      var exam = examMap[state.exam];
      if (!exam) return;

      var calYearsObj = cfg.year_calibration[exam.cal_key] || {};
      var yearKeys = Object.keys(calYearsObj);
      var nets = {};
      var errors = [];
      exam.tests.forEach(function (testKey) {
        var check = validateTest(testKey);
        if (!check.valid) {
          errors.push(check.error);
          return;
        }
        nets[testKey] = Math.round((check.correct - check.wrong / 4.0) * 100) / 100;
      });

      if (errors.length > 0) {
        warningEl.hidden = false;
        warningEl.classList.add("calc-warning-error");
        warningEl.textContent = "Hesaplamak için işaretli alanları düzeltin.";
        resultsWrap.hidden = true;
        return;
      }
      warningEl.classList.remove("calc-warning-error");

      var gyKey = state.exam === "ekpss" ? "ekpss_gy" : "gy";
      var gkKey = state.exam === "ekpss" ? "ekpss_gk" : "gk";
      var validMin = (nets[gyKey] || 0) >= 0.5 && (nets[gkKey] || 0) >= 0.5;
      var branch = branchMap[state.oabtBranch] || { adj: 0 };

      if (!validMin) {
        warningEl.hidden = false;
        warningEl.textContent = "ÖSYM kuralı gereği puan hesaplanabilmesi için Genel Yetenek ve Genel Kültür testlerinin her birinden en az 0,5 ham net yapılması gerekir. Örnek net doldurabilir veya kendi netlerinizi girebilirsiniz.";
      } else {
        warningEl.hidden = true;
      }

      var targetGroups = {};
      exam.score_groups.forEach(function (g) { targetGroups[g] = true; });
      var rows = cfg.score_types.filter(function (s) { return Boolean(targetGroups[s.group]); });

      var computed = rows.map(function (scoreDef) {
        var weights = scoreDef.weights || {};
        var byYear = {};
        var vals = [];

        yearKeys.forEach(function (yk) {
          if (!validMin) {
            byYear[yk] = 0;
            vals.push(0);
            return;
          }
          var yCfg = calYearsObj[yk];
          var mults = yCfg.test_mult || {};
          var wSum = 0;
          var maxWSum = 0;
          Object.keys(weights).forEach(function (tk) {
            var w = Number(weights[tk] || 0);
            var maxQ = Number(cfg.tests[tk].max);
            var netVal = Math.max(0, Number(nets[tk] || 0));
            var mult = Number(mults[tk] == null ? 1.0 : mults[tk]);
            wSum += w * mult * (netVal / maxQ);
            maxWSum += w * mult;
          });
          var ratio = maxWSum > 0 ? Math.max(0, Math.min(1, wSum / maxWSum)) : 0;
          var score = Number(yCfg.base) + (100 - Number(yCfg.base)) * Math.pow(ratio, Number(yCfg.curve));

          if (scoreDef.code === "P121" && ratio > 0 && ratio < 1) {
            score += Number(branch.adj || 0) * (1 - Math.abs(ratio - 0.6));
          }
          var lvlAdj = Number(scoreDef.level_adj || 0);
          if (lvlAdj && ratio > 0 && ratio < 1) {
            score += lvlAdj * (1 - ratio);
          }

          var clamped = Math.max(0, Math.min(100, Math.round(score * 1000) / 1000));
          byYear[yk] = clamped;
          vals.push(clamped);
        });

        var minVal = vals.length ? Math.min.apply(null, vals) : 0;
        var maxVal = vals.length ? Math.max.apply(null, vals) : 0;
        var avgVal = vals.length ? vals.reduce(function (a, b) { return a + b; }, 0) / vals.length : 0;
        var latestKey = yearKeys[yearKeys.length - 1];
        var rankByYear = {};
        yearKeys.forEach(function (yk) {
          rankByYear[yk] = validMin ? estimateRank(byYear[yk], scoreDef, branch) : null;
        });

        return {
          code: scoreDef.code,
          group: scoreDef.group,
          usage: scoreDef.usage,
          listingsUrl: scoreDef.listings_url || "/ilanlar?kpss_type=P3",
          byYear: byYear,
          rankByYear: rankByYear,
          latestRank: rankByYear[latestKey] || null,
          min: minVal,
          avg: avgVal,
          max: maxVal,
          latest: byYear[latestKey] || 0
        };
      });

      resultsWrap.hidden = false;
      var primary = computed.find(function (r) {
        return r.code === "P94" || r.code === "P93" || r.code === "P121" || r.code === "P10" || r.code === "P48" || r.code === "P3" || r.code === "EKPSSP1";
      }) || computed[0];

      if (primary) {
        var pRank = primary.latestRank;
        var centralLevel = mapExamToCentralLevel(state.exam);
        var compareHref = "/merkezi-atama?view=min_scores&level=" + encodeURIComponent(centralLevel) +
          (validMin && primary.latest > 0 ? "&my_score=" + encodeURIComponent(primary.latest.toFixed(2)) : "");
        var rankMainText = pRank ? ("~" + fmtInt(pRank.estimatedRank) + ".") : "—";
        var rankSubText = pRank
          ? ("Aralık: " + fmtInt(pRank.rankMin) + " – " + fmtInt(pRank.rankMax))
          : "En az 0,5 GY ve GK neti gerekir";
        var pctMainText = pRank ? ("İlk %" + fmtPct(pRank.percentile)) : "—";
        var pctSubText = pRank ? ("~" + fmtInt(pRank.totalCandidates) + " aday içinden") : "Sıralama hesaplanamadı";

        var samplePillHtml = state.isSample ? ' <span class="pill pill-warn calc-sample-pill">Örnek Net</span>' : "";
        summaryCards.innerHTML =
          '<div class="card calc-stat-card">' +
            '<div class="inst-meta">2026 Tahmini (' + escapeHtml(primary.code) + ')' + samplePillHtml + '</div>' +
            '<div class="calc-stat-val" style="color:var(--accent);">' + escapeHtml(fmtScore(primary.latest)) + '</div>' +
            '<div class="inst-meta">Ort: ' + escapeHtml(fmtScore(primary.avg)) + ' · Aralık: ' + escapeHtml(fmtScore(primary.min)) + ' – ' + escapeHtml(fmtScore(primary.max)) + '</div>' +
          '</div>' +
          '<div class="card calc-stat-card">' +
            '<div class="inst-meta">Tahminî Sıralama (2026)</div>' +
            '<div class="calc-stat-val">' + escapeHtml(rankMainText) + '</div>' +
            '<div class="inst-meta">' + escapeHtml(rankSubText) + '</div>' +
          '</div>' +
          '<div class="card calc-stat-card">' +
            '<div class="inst-meta">Yüzdelik Dilim</div>' +
            '<div class="calc-stat-val">' + escapeHtml(pctMainText) + '</div>' +
            '<div class="inst-meta">' + escapeHtml(pctSubText) + '</div>' +
          '</div>' +
          '<div class="card calc-stat-card">' +
            '<div class="inst-meta">GY / GK Netleriniz</div>' +
            '<div class="calc-stat-val">' + escapeHtml(fmtNet(nets[gyKey] || 0)) + ' / ' + escapeHtml(fmtNet(nets[gkKey] || 0)) + '</div>' +
            '<div style="margin-top:6px;"><a class="inst-meta" style="color:var(--accent);font-weight:700;" href="' + escapeHtml(compareHref) + '">Geçmiş Taban Puanlarıyla Karşılaştır →</a></div>' +
          '</div>';
      }

      var headerHtml = "<tr><th>Puan Türü</th>";
      yearKeys.forEach(function (yk) {
        headerHtml += "<th>" + escapeHtml(calYearsObj[yk].label) + "</th>";
      });
      headerHtml += "<th>Ortalama</th><th>Tahminî Sıralama</th><th>Yüzdelik</th><th>Kullanım Alanı</th><th>İlanlar</th></tr>";
      thead.innerHTML = headerHtml;

      var qLow = trLower((state.scoreFilter || "").trim());
      var filtered = computed.filter(function (row) {
        if (!qLow) return true;
        return trLower(row.code + " " + row.usage).indexOf(qLow) >= 0;
      });

      var bodyHtml = "";
      filtered.forEach(function (row) {
        bodyHtml += "<tr>";
        bodyHtml += '<td><span class="pill pill-accent">' + escapeHtml(row.code) + "</span></td>";
        yearKeys.forEach(function (yk) {
          var rk = row.rankByYear[yk];
          var rkSub = rk ? ('<div class="calc-rank-sub">~' + escapeHtml(fmtInt(rk.estimatedRank)) + ".</div>") : "";
          bodyHtml += '<td class="calc-num"><div>' + escapeHtml(fmtScore(row.byYear[yk])) + "</div>" + rkSub + "</td>";
        });
        var lr = row.latestRank;
        var rankRangeText = lr ? (fmtInt(lr.rankMin) + " – " + fmtInt(lr.rankMax)) : "—";
        var pctCellText = lr ? ("İlk %" + fmtPct(lr.percentile)) : "—";
        bodyHtml += '<td class="calc-num"><strong>' + escapeHtml(fmtScore(row.avg)) + "</strong></td>";
        bodyHtml += '<td class="calc-num">' + escapeHtml(rankRangeText) + "</td>";
        bodyHtml += '<td class="calc-num">' + escapeHtml(pctCellText) + "</td>";
        bodyHtml += '<td class="calc-usage">' + escapeHtml(row.usage) + "</td>";
        bodyHtml += '<td><a class="btn btn-outline btn-sm" href="' + escapeHtml(row.listingsUrl) + '">İlanlar</a></td>';
        bodyHtml += "</tr>";
      });
      if (!filtered.length) {
        bodyHtml = '<tr><td colspan="' + (yearKeys.length + 6) + '" style="text-align:center;">Aramanıza uygun puan türü bulunamadı.</td></tr>';
      }
      tbody.innerHTML = bodyHtml;
      tableSub.textContent = (state.isSample ? "[Örnek Netler] " : "") + exam.label + " — " + yearKeys.length + " sınav yılına göre puan, sıralama aralığı ve yüzdelik dilim karşılaştırması.";
    }

    function applySample() {
      var exam = examMap[state.exam];
      if (!exam || !exam.sample) return;
      Object.keys(exam.sample).forEach(function (tk) {
        var pair = exam.sample[tk];
        var spec = cfg.tests[tk];
        if (!spec) return;
        var c = clampNum(pair[0], 0, spec.max);
        var w = clampNum(pair[1], 0, spec.max - c);
        setRawPair(tk, c, w);
      });
      state.isSample = true;
      persist();
      renderInputs();
      calculate();
    }

    function clearCurrentExam(focusFirst) {
      var exam = examMap[state.exam];
      if (!exam) return;
      exam.tests.forEach(function (tk) { setRawPair(tk, 0, 0); });
      state.isSample = false;
      persist();
      renderInputs();
      calculate();
      if (focusFirst) {
        var firstInput = inputsWrap.querySelector('input[data-calc-field="correct"]');
        if (firstInput) firstInput.focus();
      }
    }

    tabsWrap.addEventListener("click", function (ev) {
      var btn = ev.target.closest("[data-calc-exam]");
      if (!btn) return;
      var nextExam = btn.getAttribute("data-calc-exam");
      if (!examMap[nextExam]) return;
      state.exam = nextExam;
      state.scoreFilter = "";
      if (scoreFilterInput) scoreFilterInput.value = "";
      state.isSample = matchesSample(nextExam);
      persist();
      renderInputs();
      calculate();
    });

    if (branchSel) {
      branchSel.addEventListener("change", function () {
        state.oabtBranch = branchSel.value;
        persist();
        calculate();
      });
    }

    inputsWrap.addEventListener("input", function (ev) {
      var input = ev.target.closest("[data-calc-test]");
      if (!input) return;
      var testKey = input.getAttribute("data-calc-test");
      var spec = cfg.tests[testKey];
      var card = input.closest("[data-test-key]");
      if (!spec || !card) return;

      var cInput = card.querySelector('[data-calc-field="correct"]');
      var wInput = card.querySelector('[data-calc-field="wrong"]');
      setRawPair(testKey, cInput.value, wInput.value);
      state.isSample = false;
      updateSampleUI();
      syncTestCardValidation(testKey);
      persist();
      calculate();
    });

    if (scoreFilterInput) {
      scoreFilterInput.addEventListener("input", function () {
        state.scoreFilter = scoreFilterInput.value;
        calculate();
      });
    }

    if (sampleBtn) sampleBtn.addEventListener("click", applySample);
    if (clearBtn) {
      clearBtn.addEventListener("click", function () {
        clearCurrentExam(false);
      });
    }
    if (sampleClearBtn) {
      sampleClearBtn.addEventListener("click", function () {
        clearCurrentExam(true);
      });
    }
    if (submitBtn) submitBtn.addEventListener("click", calculate);

    // İlk açılışta kayıtlı net yoksa kullanıcıya açıkça işaretli örnek netle önizleme sun
    var hasAnySaved = examMap[state.exam].tests.some(function (tk) {
      var entry = state.inputs[tk] || {};
      var cP = parseRawNumber(entry.correct);
      var wP = parseRawNumber(entry.wrong);
      return (!cP.empty && cP.value !== 0) || (!wP.empty && wP.value !== 0);
    });
    if (!hasAnySaved && !saved.inputs) {
      applySample();
    } else {
      renderInputs();
      calculate();
    }
  }

  /* =====================================================================
   * 2. KPSS Curriculum Progress Tracker (localStorage, Zero Login)
   * ===================================================================== */
  function initCurriculumTracker() {
    var root = document.getElementById("kf-curr-root");
    if (!root) return;

    var progress = readSavedState(PROGRESS_STORAGE_KEY);
    if (!progress || typeof progress !== "object" || Array.isArray(progress)) progress = {};

    var checkboxes = document.querySelectorAll(".topic-checkbox[data-topic-id]");
    var totalTopics = checkboxes.length;
    var progressText = document.getElementById("kf-curr-progress-text");
    var progressFill = document.getElementById("kf-curr-progress-fill");
    var progressTrack = document.getElementById("kf-curr-progress-track");
    var resetBtn = document.getElementById("kf-curr-reset-btn");
    var tabsWrap = document.getElementById("kf-curr-tabs");
    var searchInput = document.getElementById("kf-curr-search");

    function saveProgress() {
      try {
        localStorage.setItem(PROGRESS_STORAGE_KEY, JSON.stringify(progress));
      } catch (_e) {}
    }

    function updateProgressUI() {
      var activeSecIds = null;
      if (activeGroup === "b_grubu") {
        activeSecIds = { gy: true, gk: true };
      } else if (activeGroup !== "all" && activeGroup !== "overview") {
        activeSecIds = {};
        activeSecIds[activeGroup] = true;
      }

      var scopedTotal = 0;
      var scopedDone = 0;
      var subjTotals = {};
      var subjDone = {};

      for (var i = 0; i < checkboxes.length; i++) {
        var cb = checkboxes[i];
        var tid = cb.getAttribute("data-topic-id");
        var sid = cb.getAttribute("data-subj-id");
        var secEl = cb.closest(".curr-group-section[data-curr-section]");
        var secId = secEl ? secEl.getAttribute("data-curr-section") : "";
        var inScope = !activeSecIds || Boolean(activeSecIds[secId]);
        var checked = Boolean(progress[tid]);
        cb.checked = checked;
        subjTotals[sid] = (subjTotals[sid] || 0) + 1;
        if (inScope) scopedTotal += 1;
        if (checked) {
          if (inScope) scopedDone += 1;
          subjDone[sid] = (subjDone[sid] || 0) + 1;
        }
        var row = cb.closest(".topic-item");
        if (row) row.classList.toggle("done", checked);
      }

      var pct = scopedTotal > 0 ? Math.round((scopedDone / scopedTotal) * 100) : 0;
      if (progressText) {
        var scopeLbl = activeGroup === "b_grubu" ? "GY + GK İlerlemesi" : "Genel İlerleme";
        progressText.textContent = scopeLbl + ": " + scopedDone + " / " + scopedTotal + " konu (%" + pct + ")";
      }
      if (progressFill) progressFill.style.width = pct + "%";
      if (progressTrack) progressTrack.setAttribute("aria-valuenow", String(pct));

      Object.keys(subjTotals).forEach(function (sid) {
        var d = subjDone[sid] || 0;
        var t = subjTotals[sid];
        var sp = t > 0 ? Math.round((d / t) * 100) : 0;
        var fill = document.querySelector('[data-subj-fill="' + sid + '"]');
        var lbl = document.querySelector('[data-subj-count="' + sid + '"]');
        if (fill) fill.style.width = sp + "%";
        if (lbl) lbl.textContent = d + " / " + t + " tamamlandı (%" + sp + ")";
      });
    }

    function applyFilters(groupId, queryText) {
      var qLow = trLower((queryText || "").trim());
      var sections = document.querySelectorAll(".curr-group-section[data-curr-section]");
      for (var i = 0; i < sections.length; i++) {
        var sec = sections[i];
        var secId = sec.getAttribute("data-curr-section");
        var showSec = false;
        if (groupId === "all") {
          showSec = secId !== "overview";
        } else if (groupId === "b_grubu") {
          showSec = secId === "gy" || secId === "gk";
        } else {
          showSec = secId === groupId;
        }
        if (qLow && secId === "overview") showSec = false;

        if (!showSec) {
          sec.hidden = true;
          continue;
        }

        if (secId === "overview" || !qLow) {
          sec.hidden = false;
          var allCards = sec.querySelectorAll(".curr-subject-card");
          for (var c = 0; c < allCards.length; c++) allCards[c].hidden = false;
          var allItems = sec.querySelectorAll(".topic-item");
          for (var it = 0; it < allItems.length; it++) allItems[it].hidden = false;
          continue;
        }

        var cards = sec.querySelectorAll(".curr-subject-card");
        var secMatches = 0;
        for (var j = 0; j < cards.length; j++) {
          var card = cards[j];
          var items = card.querySelectorAll(".topic-item");
          var cardMatches = 0;
          for (var k = 0; k < items.length; k++) {
            var item = items[k];
            var txt = item.getAttribute("data-topic-text") || "";
            var matched = trLower(txt).indexOf(qLow) >= 0;
            item.hidden = !matched;
            if (matched) cardMatches += 1;
          }
          card.hidden = cardMatches === 0;
          secMatches += cardMatches;
        }
        sec.hidden = secMatches === 0;
      }
    }

    var activeGroup = "all";
    document.addEventListener("change", function (ev) {
      var cb = ev.target.closest(".topic-checkbox[data-topic-id]");
      if (!cb) return;
      var tid = cb.getAttribute("data-topic-id");
      if (cb.checked) {
        progress[tid] = 1;
      } else {
        delete progress[tid];
      }
      saveProgress();
      updateProgressUI();
    });

    if (tabsWrap) {
      tabsWrap.addEventListener("click", function (ev) {
        var btn = ev.target.closest("[data-curr-group]");
        if (!btn) return;
        activeGroup = btn.getAttribute("data-curr-group") || "all";
        var btns = tabsWrap.querySelectorAll("[data-curr-group]");
        for (var i = 0; i < btns.length; i++) {
          btns[i].classList.toggle("active", btns[i] === btn);
        }
        applyFilters(activeGroup, searchInput ? searchInput.value : "");
        updateProgressUI();
      });
    }

    if (searchInput) {
      searchInput.addEventListener("input", function () {
        applyFilters(activeGroup, searchInput.value);
      });
    }

    if (resetBtn) {
      resetBtn.addEventListener("click", function () {
        progress = {};
        saveProgress();
        updateProgressUI();
      });
    }

    updateProgressUI();
    // Varsayılan "Tümü" görünümünde Sınav Yapısı tablosu da en altta görünür kalsın
    var overviewSec = document.querySelector('.curr-group-section[data-curr-section="overview"]');
    if (overviewSec) overviewSec.hidden = false;
  }

  document.addEventListener("DOMContentLoaded", function () {
    initCalculator();
    initCurriculumTracker();
  });
})();
