(function (global) {
  'use strict';

  /* ═══════════════════════════════════════════════════════════
     RECENSIONI PUBBLICATE — mostrate in home, nelle pagine look
     e nella pagina recensioni.

     Le recensioni arrivano dal modulo (recensioni.html) nel foglio
     "Recensioni". Sul sito compaiono SOLO quelle approvate a mano:
       1. Nel foglio "Recensioni" aggiungi la colonna H "Pubblica"
          e scrivi SI sulle recensioni da mostrare.
       2. Crea un secondo foglio "Recensioni pubbliche" e in A1 metti:
          =QUERY(Recensioni!A:H; "select A, B, C, D, E, G where H = 'SI' label A 'data', B 'nome', C 'prodotto', D 'voto', E 'testo', G 'look'"; 1)
          (così l'email NON finisce mai nel file pubblico)
       3. File → Condividi → Pubblica sul web → solo il foglio
          "Recensioni pubbliche" → CSV → Pubblica → incolla il link qui.
     Finché il link resta vuoto, le sezioni recensioni restano
     nascoste (nessuna recensione di esempio viene mostrata).
     ═══════════════════════════════════════════════════════════ */
  var REVIEWS_CSV_URL = '';

  function isConfigured() {
    return /^https?:\/\//.test(REVIEWS_CSV_URL);
  }

  function escapeHtml(str) {
    var div = document.createElement('div');
    div.textContent = str == null ? '' : String(str);
    return div.innerHTML;
  }

  function normalizeRow(row) {
    var out = {};
    Object.keys(row).forEach(function (k) {
      out[k.trim().toLowerCase()] = (row[k] == null ? '' : String(row[k])).trim();
    });
    var voto = Math.round(parseFloat((out.voto || '').replace(',', '.')));
    return {
      data: (out.data || '').split(' ')[0],
      nome: out.nome || '',
      prodotto: out.prodotto || '',
      voto: voto >= 1 && voto <= 5 ? voto : 0,
      testo: out.testo || out.recensione || '',
      look: out.look || '',
    };
  }

  var cache = null;

  function load() {
    if (cache) return cache;
    if (!isConfigured() || typeof Papa === 'undefined') {
      cache = Promise.resolve([]);
      return cache;
    }
    cache = new Promise(function (resolve) {
      Papa.parse(REVIEWS_CSV_URL, {
        download: true,
        header: true,
        skipEmptyLines: true,
        complete: function (res) {
          var list = res.data.map(normalizeRow).filter(function (r) {
            return r.nome && r.testo;
          });
          resolve(list.reverse()); // le più recenti per prime
        },
        error: function (err) {
          console.error('Sere&You: recensioni non caricate.', err);
          resolve([]);
        },
      });
    });
    return cache;
  }

  function starsHtml(voto) {
    if (!voto) return '';
    var full = '★★★★★'.slice(0, voto);
    var empty = '★★★★★'.slice(0, 5 - voto);
    return '<div class="review-card__stars" aria-label="' + voto + ' stelle su 5">' +
      full + '<span class="review-card__stars-empty">' + empty + '</span></div>';
  }

  function cardHtml(r) {
    return '<article class="review-card">' +
      starsHtml(r.voto) +
      '<p class="review-card__text">“' + escapeHtml(r.testo) + '”</p>' +
      '<div class="review-card__meta">' +
        '<span class="review-card__name">' + escapeHtml(r.nome) + '</span>' +
        (r.prodotto ? '<span class="review-card__product">' + escapeHtml(r.prodotto) + '</span>' : '') +
        (r.data ? '<span class="review-card__date">' + escapeHtml(r.data) + '</span>' : '') +
      '</div>' +
    '</article>';
  }

  function renderInto(listEl, reviews) {
    listEl.innerHTML = reviews.map(cardHtml).join('');
  }

  /* Home: ultime recensioni, sezione nascosta se non ce ne sono. */
  function mountHome(sectionId, max) {
    var section = document.getElementById(sectionId);
    if (!section) return;
    load().then(function (reviews) {
      if (!reviews.length) return;
      renderInto(section.querySelector('.review-list'), reviews.slice(0, max || 6));
      section.hidden = false;
    });
  }

  /* Pagina look: recensioni collegate a quel look + invito a lasciarne una. */
  function mountLook(sectionId, lookId, lookName) {
    var section = document.getElementById(sectionId);
    if (!section) return;
    var cta = section.querySelector('[data-review-cta]');
    if (cta) {
      cta.href = 'recensioni.html?look=' + encodeURIComponent(lookId) +
        '&prodotto=' + encodeURIComponent(lookName || '');
    }
    section.hidden = false;
    load().then(function (reviews) {
      var mine = reviews.filter(function (r) { return r.look === lookId; });
      var listEl = section.querySelector('.review-list');
      var emptyEl = section.querySelector('[data-review-empty]');
      if (mine.length) {
        renderInto(listEl, mine);
        if (emptyEl) emptyEl.hidden = true;
      } else if (emptyEl) {
        emptyEl.hidden = false;
      }
    });
  }

  /* Pagina recensioni: tutte le recensioni pubblicate. */
  function mountAll(sectionId) {
    var section = document.getElementById(sectionId);
    if (!section) return;
    load().then(function (reviews) {
      if (!reviews.length) return;
      renderInto(section.querySelector('.review-list'), reviews);
      var count = section.querySelector('[data-review-count]');
      if (count) count.textContent = reviews.length === 1 ? '1 recensione' : reviews.length + ' recensioni';
      section.hidden = false;
    });
  }

  global.SereYouReviews = { load: load, mountHome: mountHome, mountLook: mountLook, mountAll: mountAll };
})(window);
