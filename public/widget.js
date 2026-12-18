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
})(typeof window !== 'undefined' ? window : globalThis);
