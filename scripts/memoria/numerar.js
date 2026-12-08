// Numera figuras y tablas por capítulo, dibuja los diagramas Mermaid y avisa de que la página está lista.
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
      try {
        var r = await mermaid.render('vertical' + (i++), src.replace('flowchart LR', 'flowchart TB'));
        d.innerHTML = r.svg;
      } catch (e) { console.error(e); }
    }
  }

  document.querySelectorAll('section.capitulo').forEach(function (sec) {
    var n = sec.dataset.num, f = 0, t = 0, titulo = '';
    if (sec.dataset.marca) {
      var m = document.createElement('span');
      m.className = 'marca';
      m.textContent = '[[' + sec.id + ']]';
      sec.insertBefore(m, sec.firstChild);
    }
    sec.querySelectorAll('h2, h3, h4, table, p > em:only-child, div.mermaid').forEach(function (el) {
      if (/^H[234]$/.test(el.tagName)) { titulo = el.textContent.replace(/^[\dA-Z.]+\s+/, ''); return; }
      if (el.tagName === 'EM') {
        var txt = el.textContent;
        if (/^Figura\s+\d+\./.test(txt)) {
          f += 1;
          el.textContent = txt.replace(/^Figura\s+\d+\./, 'Figura ' + n + '.' + f + '.');
          el.parentElement.classList.add('pie');
          var prev = el.parentElement.previousElementSibling;
          if (prev && prev.classList.contains('mermaid')) {
            var fig = document.createElement('figure');
            prev.before(fig); fig.appendChild(prev); fig.appendChild(el.parentElement);
          }
        }
        return;
      }
      if (el.tagName === 'TABLE' && !el.classList.contains('glosario') && !el.querySelector('caption')) {
        t += 1;
        var c = document.createElement('caption');
        c.textContent = 'Tabla ' + n + '.' + t + '. ' + (titulo || 'Datos') + '. Fuente: elaboración propia.';
        el.insertBefore(c, el.firstChild);
      }
    });
  });
  window.__listo = true;
})();
