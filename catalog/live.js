(function () {
  "use strict";
  var ENDPOINT = "https://paclucymaqgellnlctbv.supabase.co/rest/v1/rpc/mh_catget";
  var KEY = "sb_publishable_5tvhIf4YfYyzz498pwvnDA_qLXUK_hG";
  var LS = "cat.live", FLAG = "cat.rl", t0 = Date.now();
  var FA = "۰۱۲۳۴۵۶۷۸۹", AR = "٠١٢٣٤٥٦٧٨٩";
  function toNum(s) {
    if (s === undefined || s === null) return 0;
    var t = String(s).replace(/[۰-۹]/g, function (c) { return FA.indexOf(c); })
                     .replace(/[٠-٩]/g, function (c) { return AR.indexOf(c); })
                     .replace(/[^\d.]/g, "");
    var n = parseFloat(t);
    return n > 0 ? n : 0;
  }
  function apply(w) {
    try {
      var d = w && w.data;
      if (!d || !d.it || typeof PRODUCTS === "undefined" || typeof CONFIG === "undefined") return false;
      var pub = new Date(d.pubAt || w.at);
      if (isNaN(pub.getTime())) return false;
      PRODUCTS.forEach(function (p) {
        var x = d.it[p.id];
        if (!x) return;
        p.variants.forEach(function (v) {
          var n = x.v ? toNum(x.v[v.label]) : 0;
          v.price = n || null;
        });
        if (x.st) p.status = x.st;
        if (x.eta) p.eta = x.eta;
        if (toNum(x.moq)) p.moqKg = toNum(x.moq);
        if (toNum(x.pack)) p.packKg = toNum(x.pack);
      });
      CONFIG.updatedAt = pub.toISOString();
      CONFIG.validUntil = new Date(pub.getTime() + (toNum(d.days) || 7) * 864e5).toISOString();
      return true;
    } catch (e) { return false; }
  }
  function store() { try { localStorage.setItem("_t", "1"); localStorage.removeItem("_t"); return localStorage; } catch (e) { return sessionStorage; } }
  var S; try { S = store(); } catch (e) { S = null; }
  try { var c = S && S.getItem(LS); if (c) apply(JSON.parse(c)); } catch (e) {}
  try {
    fetch(ENDPOINT, {
      method: "POST",
      headers: { "apikey": KEY, "Content-Type": "application/json" },
      body: "{}"
    }).then(function (r) { return r.ok ? r.json() : null; }).then(function (w) {
      if (!w || !w.data || !S) return;
      var s = JSON.stringify(w), old = null;
      try { old = S.getItem(LS); } catch (e) {}
      if (s === old) return;
      try { S.setItem(LS, s); } catch (e) { return; }
      var seen = null; try { seen = sessionStorage.getItem(FLAG); } catch (e) {}
      if (Date.now() - t0 < 8000 && !seen) {
        try { sessionStorage.setItem(FLAG, "1"); } catch (e) {}
        location.reload();
      }
    }).catch(function () {});
  } catch (e) {}
})();
