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
  var endpoint = script.getAttribute('data-endpoint') || base + 'api/lead';

  var CSS = [
    ':host { all: initial; display: block; }',
    '.sc { --accent: #e4572e; display: grid; gap: 12px; max-width: 420px; padding: 20px;',
    '  font: 15px/1.4 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: #222;',
    '  background: #fff; border: 1px solid #ddd; border-radius: 12px; box-sizing: border-box; }',
    '.sc *, .sc *::before, .sc *::after { box-sizing: border-box; }',
    '.sc-title { font-size: 18px; font-weight: 600; }',
    '.sc-size { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }',
    '.sc-field { display: grid; gap: 4px; font-size: 13px; color: #555; }',
    // 16px, иначе safari на айфоне зумит страницу при тапе в поле
    '.sc input, .sc select, .sc textarea { font: inherit; font-size: 16px; color: #222; width: 100%; padding: 8px 10px;',
    '  border: 1px solid #ccc; border-radius: 8px; background: #fff; }',
    '.sc input:focus, .sc select:focus, .sc textarea:focus { outline: 2px solid var(--accent); outline-offset: -1px; }',
    '.sc-extras { display: grid; gap: 6px; }',
    '.sc-check { display: flex; gap: 8px; align-items: center; font-size: 14px; cursor: pointer; }',
    '.sc-check input { width: auto; margin: 0; accent-color: var(--accent); }',
    '.sc-price { padding: 12px; border-radius: 8px; background: #f6f6f6; }',
    '.sc-price b { display: block; font-size: 22px; }',
    '.sc-price small { color: #777; }',
    '.sc-price.sc-bad b { font-size: 15px; color: #b00020; }',
    '.sc button { font: inherit; font-weight: 600; padding: 10px 14px; border: 0; border-radius: 8px;',
    '  background: var(--accent); color: #fff; cursor: pointer; }',
    '.sc button:disabled { opacity: .6; cursor: default; }',
    '.sc [hidden] { display: none !important; }',
    '.sc-lead { display: grid; gap: 10px; padding-top: 4px; border-top: 1px solid #eee; }',
    '.sc-lead textarea { min-height: 64px; resize: vertical; }',
    '.sc-check a { color: var(--accent); }',
    '.sc-status { font-size: 14px; }',
    '.sc-status.sc-bad { color: #b00020; }',
    '.sc-trap { position: absolute; left: -9999px; width: 1px; height: 1px; opacity: 0; }'
  ].join('\n');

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

  function area(m2) {
    return String(Math.round(m2 * 100) / 100).replace('.', ',');
  }

  function field(label, input) {
    return el('label', { 'class': 'sc-field' }, [el('span', { text: label }), input]);
  }

  function select(name, items) {
    return el('select', { name: name }, items.map(function (it) {
      return el('option', { value: it.id, text: it.name });
    }));
  }

  function build(root, prices) {
    var lim = prices.size_cm;
    var width = el('input', { type: 'number', name: 'width', min: lim.min, max: lim.max, step: 1, value: 120 });
    var height = el('input', { type: 'number', name: 'height', min: lim.min, max: lim.max, step: 1, value: 60 });
    var material = select('material', prices.materials);
    var lighting = select('lighting', prices.lighting);
    var price = el('div', { 'class': 'sc-price' });
    var extras = (prices.extras || []).map(function (x) {
      return el('input', { type: 'checkbox', name: 'extras', value: x.id });
    });

    var name = el('input', { type: 'text', name: 'name', maxlength: 80, autocomplete: 'name' });
    var contact = el('input', {
      type: 'text', name: 'contact', maxlength: 100, required: '', autocomplete: 'tel',
      placeholder: '+7 ... или @username'
    });
    var comment = el('textarea', { name: 'comment', maxlength: 1000, placeholder: 'Текст на вывеске, адрес, сроки' });
    var consent = el('input', { type: 'checkbox', name: 'consent', required: '' });
    // поле-ловушка: человек его не видит, а бот заполнит
    var trap = el('input', {
      type: 'text', name: 'website', tabindex: '-1', autocomplete: 'off', 'aria-hidden': 'true', 'class': 'sc-trap'
    });
    var policy = script.getAttribute('data-policy');
    var consentText = el('span', { text: 'Согласен на обработку персональных данных' });
    if (policy) {
      consentText.textContent = 'Согласен на обработку ';
      consentText.appendChild(el('a', { href: policy, target: '_blank', rel: 'noopener', text: 'персональных данных' }));
    }

    var send = el('button', { type: 'submit', text: 'Отправить заявку' });
    var status = el('div', { 'class': 'sc-status', role: 'status' });
    var lastOrder = null;

    var lead = el('div', { 'class': 'sc-lead', hidden: '' }, [
      field('Как к вам обращаться', name),
      field('Телефон или Telegram', contact),
      field('Комментарий', comment),
      el('label', { 'class': 'sc-check' }, [consent, consentText]),
      trap,
      send
    ]);
    var openLead = el('button', { type: 'button', text: 'Оставить заявку' });
    openLead.addEventListener('click', function () {
      lead.hidden = false;
      openLead.hidden = true;
      name.focus();
    });

    var form = el('form', { 'class': 'sc' }, [
      el('div', { 'class': 'sc-title', text: 'Сколько будет стоить вывеска' }),
      el('div', { 'class': 'sc-size' }, [field('Ширина, см', width), field('Высота, см', height)]),
      field('Материал', material),
      field('Подсветка', lighting),
      extras.length ? el('div', { 'class': 'sc-extras' }, extras.map(function (box, i) {
        return el('label', { 'class': 'sc-check' }, [box, el('span', { text: prices.extras[i].name })]);
      })) : null,
      price,
      openLead,
      lead,
      status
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
      price.textContent = '';
      lastOrder = null;
      try {
        var r = calcRange(prices, order);
        lastOrder = order;
        var note = 'площадь ' + area(r.area) + ' м²';
        if (r.billed_area > r.area) note += ', считаем как ' + area(r.billed_area) + ' м² (минимальный заказ)';
        price.className = 'sc-price';
        price.appendChild(el('span', { text: 'Примерно' }));
        price.appendChild(el('b', { text: 'от ' + money(r.min) + ' до ' + money(r.max) + ' ' + prices.currency }));
        price.appendChild(el('small', { text: note }));
      } catch (e) {
        price.className = 'sc-price sc-bad';
        price.appendChild(el('b', { text: e.message }));
      }
    }

    var color = script.getAttribute('data-color');
    if (color) form.style.setProperty('--accent', color);

    form.addEventListener('input', update);
    function say(text, bad) {
      status.textContent = text;
      status.className = bad ? 'sc-status sc-bad' : 'sc-status';
    }

    form.addEventListener('submit', function (e) {
      e.preventDefault();
      if (!lastOrder) {
        say('Сначала поправьте размеры или материал', true);
        return;
      }
      send.disabled = true;
      say('Отправляю...');
      fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          order: lastOrder,
          name: name.value.trim(),
          contact: contact.value.trim(),
          comment: comment.value.trim(),
          consent: consent.checked,
          website: trap.value,
          page: location.href
        })
      })
        .then(function (r) {
          // если сервер лёг, nginx отдаст html-страницу ошибки, а не json
          return r.json().catch(function () { return {}; }).then(function (data) {
            if (!r.ok) throw new Error(data.error || 'Сервер не принял заявку (' + r.status + '), попробуйте позже или позвоните нам');
            return data;
          });
        })
        .then(function (data) {
          lead.hidden = true;
          say((data.id ? 'Заявка №' + data.id : 'Заявка') + ' отправлена, менеджер скоро свяжется');
        })
        .catch(function (err) {
          send.disabled = false;
          // fetch падает с TypeError, когда нет сети или сервер недоступен
          say(err instanceof TypeError ? 'Не получилось отправить, проверьте интернет и попробуйте ещё раз' : err.message, true);
        });
    });
    root.appendChild(form);
    update();
  }

  // Shadow DOM: стили сайта не ломают виджет, а наши не лезут на сайт
  var host = el('div', { 'class': 'sign-calc' });
  script.parentNode.insertBefore(host, script.nextSibling);
  var shadow = host.attachShadow({ mode: 'open' });
  shadow.appendChild(el('style', { text: CSS }));

  fetch(script.getAttribute('data-prices') || base + 'prices.json')
    .then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    })
    .then(function (prices) { build(shadow, prices); })
    .catch(function () {
      shadow.appendChild(el('div', { 'class': 'sc', text: 'Не получилось загрузить прайс, попробуйте обновить страницу' }));
    });
})(typeof window !== 'undefined' ? window : globalThis);
