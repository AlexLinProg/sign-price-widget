(function (root) {
  'use strict';

  function findById(list, id) {
    for (var i = 0; i < list.length; i++) {
      if (list[i].id === id) return list[i];
    }
    return null;
  }

  // У подсветки может быть список материалов, с которыми она вообще делается.
  // Нет списка - подходит ко всем.
  function lightFits(light, materialId) {
    return !light.materials || light.materials.indexOf(materialId) !== -1;
  }

  // Считаем в целых числах: площадь в см², ставки в рублях за м².
  // Так JS и сервер на питоне получают одну и ту же цену до рубля.
  function calcRange(prices, order) {
    var w = Number(order.width);
    var h = Number(order.height);
    var lim = prices.size_cm;
    if (!Number.isInteger(w) || !Number.isInteger(h)) {
      throw new Error('Размеры нужны в целых сантиметрах');
    }
    if (w < lim.min || w > lim.max || h < lim.min || h > lim.max) {
      throw new Error('Ширина и высота от ' + lim.min + ' до ' + lim.max + ' см');
    }
    var material = findById(prices.materials, order.material);
    if (!material) throw new Error('Не выбран материал');
    var light = findById(prices.lighting, order.lighting || 'none');
    if (!light) throw new Error('Не выбрана подсветка');
    if (!lightFits(light, material.id)) {
      throw new Error('«' + light.name + '» не делаем для материала «' + material.name + '»');
    }

    var parts = [material, light];
    (order.extras || []).forEach(function (id) {
      var extra = findById(prices.extras || [], id);
      if (!extra) throw new Error('Нет такой услуги: ' + id);
      if (parts.indexOf(extra) === -1) parts.push(extra);
    });

    var area = w * h;
    var billed = Math.max(area, Math.round(prices.min_area * 10000));
    var lo = 0;
    var hi = 0;
    parts.forEach(function (p) {
      var m2 = p.per_m2 || [0, 0];
      var fx = p.fixed || [0, 0];
      lo += m2[0] * billed + fx[0] * 10000;
      hi += m2[1] * billed + fx[1] * 10000;
    });

    var step = (prices.round_to || 1) * 10000;
    return {
      area: area / 10000,
      billed_area: billed / 10000,
      min: Math.floor(lo / step) * (step / 10000),
      max: Math.ceil(hi / step) * (step / 10000)
    };
  }

  root.SignCalc = { calcRange: calcRange, lightFits: lightFits };

  // Дальше только интерфейс. В тестах документа нет, там нужен один расчёт.
  if (typeof document === 'undefined') return;

  var script = document.currentScript;
  var base = script && script.src ? script.src.replace(/[^/]*$/, '') : '';

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === 'text') node.textContent = attrs[k];
      else node.setAttribute(k, attrs[k]);
    });
    (children || []).forEach(function (c) { if (c) node.appendChild(c); });
    return node;
  }

  function money(n) {
    return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, '\u00a0');
  }

  function field(label, input) {
    return el('label', { 'class': 'sc-field' }, [el('span', { text: label }), input]);
  }

  function select(name, items) {
    return el('select', { name: name }, items.map(function (it) {
      return el('option', { value: it.id, text: it.name });
    }));
  }

  function build(host, prices) {
    var lim = prices.size_cm;
    var width = el('input', { type: 'number', name: 'width', min: lim.min, max: lim.max, step: 1, value: 120 });
    var height = el('input', { type: 'number', name: 'height', min: lim.min, max: lim.max, step: 1, value: 60 });
    var material = select('material', prices.materials);
    var lighting = select('lighting', prices.lighting);
    var price = el('div', { 'class': 'sc-price' });
    var extras = (prices.extras || []).map(function (x) {
      return el('input', { type: 'checkbox', name: 'extras', value: x.id });
    });

    var form = el('form', { 'class': 'sc' }, [
      el('div', { 'class': 'sc-title', text: 'Сколько будет стоить вывеска' }),
      field('Ширина, см', width),
      field('Высота, см', height),
      field('Материал', material),
      field('Подсветка', lighting),
      extras.length ? el('div', { 'class': 'sc-extras' }, extras.map(function (box, i) {
        return el('label', { 'class': 'sc-check' }, [box, el('span', { text: prices.extras[i].name })]);
      })) : null,
      price
    ]);

    // Подсветку, которую для материала не делают, не прячем, а гасим:
    // так видно, что она вообще есть.
    function syncLighting() {
      var currentOk = false;
      var firstOk = null;
      prices.lighting.forEach(function (light, i) {
        var ok = lightFits(light, material.value);
        lighting.options[i].disabled = !ok;
        if (ok && firstOk === null) firstOk = light.id;
        if (light.id === lighting.value) currentOk = ok;
      });
      if (!currentOk && firstOk !== null) lighting.value = firstOk;
    }

    function update() {
      syncLighting();
      var order = {
        width: Number(width.value),
        height: Number(height.value),
        material: material.value,
        lighting: lighting.value,
        extras: extras.filter(function (b) { return b.checked; }).map(function (b) { return b.value; })
      };
      try {
        var r = calcRange(prices, order);
        price.textContent = 'от ' + money(r.min) + ' до ' + money(r.max) + ' ' + prices.currency;
      } catch (e) {
        price.textContent = e.message;
      }
    }

    form.addEventListener('input', update);
    form.addEventListener('submit', function (e) { e.preventDefault(); });
    host.appendChild(form);
    update();
  }

  var host = el('div');
  script.parentNode.insertBefore(host, script.nextSibling);

  fetch(script.getAttribute('data-prices') || base + 'prices.json')
    .then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    })
    .then(function (prices) { build(host, prices); })
    .catch(function () {
      host.textContent = 'Не получилось загрузить прайс, попробуйте обновить страницу';
    });
})(typeof window !== 'undefined' ? window : globalThis);
