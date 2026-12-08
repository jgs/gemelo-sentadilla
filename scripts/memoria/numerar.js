// Dibuja los diagramas Mermaid, numera figuras y tablas, marca los apartados para el índice y lo rellena.
(async function () {
  document.querySelectorAll('pre.mermaid').forEach(function (pre) {
    var d = document.createElement('div');
    d.className = 'mermaid';
    d.textContent = pre.textContent;
    d.dataset.src = pre.textContent;
    pre.replaceWith(d);
  });
  mermaid.initialize({ startOnLoad: false, theme: 'neutral', fontFamily: 'Helvetica, Arial, sans-serif',
                       flowchart: { useMaxWidth: true, htmlLabels: true }, sequence: { useMaxWidth: true } });
  try { await mermaid.run({ querySelector: '.mermaid' }); } catch (e) { console.error(e); }
  // Un diagrama de izquierda a derecha muy apaisado queda ilegible en A4: se vuelve a dibujar de arriba abajo.
  var i = 0;
  for (const d of Array.from(document.querySelectorAll('div.mermaid'))) {
    var svg = d.querySelector('svg'); if (!svg || !svg.viewBox || !svg.viewBox.baseVal) continue;
    var vb = svg.viewBox.baseVal, src = d.dataset.src || '';
    if (vb.width / vb.height > 2.2 && /flowchart LR/.test(src)) {
      try { var r = await mermaid.render('vertical' + (i++), src.replace('flowchart LR', 'flowchart TB')); d.innerHTML = r.svg; }
      catch (e) { console.error(e); }
    }
  }

  var main = document.querySelector('main.doc');
  var f = 0, t = 0, titulo = '', s = 0;
  var toc = document.getElementById('toc');
  main.querySelectorAll('h2, h3, h4, table, p > em:only-child').forEach(function (el) {
    if (el.tagName === 'H2') {
      s += 1;
      // Una ficha de modelo por página (guía, tabla 7.1: 1-2 páginas por modelo).
      if (s > 1 && /^(MOD-\d+|Recomendador)/.test(el.textContent)) el.style.breakBefore = 'page';
      el.id = 's' + s;
      var m = document.createElement('span'); m.className = 'marca'; m.textContent = '[[s' + s + ']]';
      el.prepend(m);
      var li = document.createElement('li');
      var p = window.__paginas && window.__paginas['s' + s] ? window.__paginas['s' + s] : '';
      li.innerHTML = '<a href="#s' + s + '"></a><span class="p">' + p + '</span>';
      li.firstChild.textContent = el.textContent.replace(/\[\[s\d+\]\]/, '');
      toc.appendChild(li);
    }
    if (/^H[234]$/.test(el.tagName)) { titulo = el.textContent.replace(/\[\[s\d+\]\]/, '').replace(/^(Anexo [A-Z]\.|[\dA-Z.]+)\s+/, ''); return; }
    if (el.tagName === 'EM') {
      var txt = el.textContent;
      if (/^Figura\s+\d+\./.test(txt)) {
        f += 1;
        el.textContent = txt.replace(/^Figura\s+\d+\./, 'Figura ' + f + '.');
        el.parentElement.classList.add('pie');
        var prev = el.parentElement.previousElementSibling;
        if (prev && prev.classList.contains('mermaid')) {
          var fig = document.createElement('figure');
          prev.before(fig); fig.appendChild(prev); fig.appendChild(el.parentElement);
        }
      }
      return;
    }
    if (el.tagName === 'TABLE' && el.rows.length && el.rows[0].cells.length >= 8) el.classList.add('ancha');
    if (el.tagName === 'TABLE' && !el.querySelector('caption')) {
      t += 1;
      var c = document.createElement('caption');
      // Un párrafo «Tabla: título. Fuente: …» justo antes de la tabla fija su pie; si no, se usa el apartado.
      var antes = el.previousElementSibling, propio = null;
      if (antes && antes.tagName === 'P' && /^Tabla:\s*/.test(antes.textContent)) {
        propio = antes.textContent.replace(/^Tabla:\s*/, '').trim(); antes.remove();
      }
      c.textContent = 'Tabla ' + t + '. ' + (propio || ((titulo || 'Historial de versiones del documento') + '. Fuente: elaboración propia.'));
      el.insertBefore(c, el.firstChild);
    }
  });
  window.__listo = true;
})();
