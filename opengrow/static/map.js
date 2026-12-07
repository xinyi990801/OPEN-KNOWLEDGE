(() => {
  const el = document.getElementById('atlas-map');
  const searchUrl = el ? el.dataset.searchUrl : '';
  const fallbackSearch = () => {
    const input = document.getElementById('atlas-search');
    const suggest = document.getElementById('atlas-suggest');
    if (!input || !suggest || !searchUrl) return;
    let timer = null;
    input.addEventListener('input', () => {
      const q = input.value.trim();
      clearTimeout(timer);
      if (!q) { suggest.hidden = true; return; }
      timer = setTimeout(async () => {
        try {
          const response = await fetch(`${searchUrl}?q=${encodeURIComponent(q)}`);
          const data = await response.json();
          if (!data.results?.length) { suggest.hidden = true; return; }
          suggest.innerHTML = data.results.map((item) =>
            `<button type="button" data-fallback-code="${String(item.code).replace(/"/g, '')}"><span>${String(item.display).replace(/[<>&]/g, '')}</span><small>${String(item.level_label).replace(/[<>&]/g, '')}</small></button>`).join('');
          suggest.hidden = false;
          suggest.querySelectorAll('button').forEach((button) => {
            button.addEventListener('click', () => {
              location.href = `/map/region/${encodeURIComponent(button.dataset.fallbackCode)}/crops/`;
            });
          });
        } catch (error) { suggest.hidden = true; }
      }, 220);
    });
  };
  if (!el || !window.maplibregl) {
    if (el) el.innerHTML = '<div style="padding:30px;color:#284D39">地图组件加载失败；仍可用上方搜索查找地区并进入作物列表。</div>';
    fallbackSearch();
    return;
  }
  const childrenUrl = el.dataset.childrenUrl;
  const regionUrl = el.dataset.regionUrl;
  const weatherUrl = el.dataset.weatherUrl;
  const reverseUrl = el.dataset.reverseUrl;
  const cropSearchUrl = el.dataset.cropSearchUrl;
  const urlFor = (base, code) => base.replace('000000', code);
  const colors = {paper:'#E9EEE7', ink:'#284D39', leaf:'#c8d8bc', line:'#9eb292', gold:'#BF9B61'};
  let map;
  try {
    map = new maplibregl.Map({
      container: el,
      style: {
        version: 8,
        sources: {},
        layers: [{id: 'background', type: 'background', paint: {'background-color': colors.paper}}]
      },
      center: [104.2, 35.4], zoom: 3.1, minZoom: 2.2, maxZoom: 11,
      attributionControl: false, dragRotate: false, pitchWithRotate: false,
      renderWorldCopies: false
    });
  } catch (error) {
    el.innerHTML = '<div style="padding:30px;color:#284D39">地图在当前浏览器无法初始化；仍可用上方搜索查找地区并进入作物列表。</div>';
    fallbackSearch();
    return;
  }
  map.addControl(new maplibregl.AttributionControl({compact: true, customAttribution: '行政边界：DataV GeoAtlas（示意，非测绘成果）'}));
  map.getCanvas().setAttribute('aria-label', '中国种植地图，可拖动和缩放');

  const state = {level: 'country', code: '100000', name: '全国', markers: [], selected: null, mode: 'region', busy: false};
  const $ = (id) => document.getElementById(id);
  const escape = (value) => String(value ?? '').replace(/[&<>"']/g, (ch) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
  const levelLabel = (level) => ({country:'全国', province:'省级', city:'市级', county:'县级', district:'县级'}[level] || '地区');

  function boundsOf(collection) {
    let b = [Infinity, Infinity, -Infinity, -Infinity];
    const walk = (coords) => {
      if (!Array.isArray(coords)) return;
      if (typeof coords[0] === 'number') {
        b[0] = Math.min(b[0], coords[0]); b[1] = Math.min(b[1], coords[1]);
        b[2] = Math.max(b[2], coords[0]); b[3] = Math.max(b[3], coords[1]);
        return;
      }
      coords.forEach(walk);
    };
    (collection.features || []).forEach((f) => walk((f.geometry || {}).coordinates));
    return b[0] === Infinity ? null : b;
  }

  function fitCollection(collection, padding = 42) {
    const b = boundsOf(collection);
    if (!b) return;
    if (b[2] - b[0] < 0.06 || b[3] - b[1] < 0.06) {
      map.easeTo({center: [(b[0]+b[2])/2, (b[1]+b[3])/2], zoom: Math.max(map.getZoom(), 7), duration: 520});
    } else {
      map.fitBounds([[b[0], b[1]], [b[2], b[3]]], {padding, duration: 620, maxZoom: 9});
    }
  }

  function clearMarkers() {
    state.markers.forEach((m) => m.remove()); state.markers = [];
  }

  function addMarkers(features) {
    clearMarkers();
    const seen = new Set();
    features.forEach((feature) => {
      const p = feature.properties || {};
      const c = p.center || p.centroid;
      if (!p.name || !c || !c.length) return;
      const key = String(p.adcode || p.name);
      if (seen.has(key)) return; seen.add(key);
      const node = document.createElement('button');
      node.type = 'button';
      node.className = 'atlas-node';
      node.dataset.code = p.adcode || '';
      node.title = `${p.name || ''} · ${levelLabel(p.level)}`;
      node.innerHTML = `<span class="atlas-node-dot"></span><span class="atlas-node-label">${escape(p.name || '')}</span>`;
      node.addEventListener('click', (event) => {
        event.stopPropagation();
        if (state.mode === 'free') return;
        openRegion(String(p.adcode), {name: p.name, level: p.level, center: c}, p);
      });
      const marker = new maplibregl.Marker({element: node, anchor: 'center'})
        .setLngLat([Number(c[0]), Number(c[1])]).addTo(map);
      state.markers.push(marker);
    });
    requestAnimationFrame(layoutLabels);
  }

  function layoutLabels() {
    const labels = Array.from(document.querySelectorAll('.atlas-node-label'));
    labels.forEach((label) => { label.style.visibility = 'visible'; });
    const boxes = [];
    labels.forEach((label) => {
      const box = label.getBoundingClientRect();
      if (!box.width || !box.height) return;
      const overlaps = boxes.some((other) => !(box.right < other.left || box.left > other.right ||
        box.bottom < other.top || box.top > other.bottom));
      if (overlaps) label.style.visibility = 'hidden';
      else boxes.push(box);
    });
  }

  function setRegions(collection) {
    if (!collection) return;
    const source = map.getSource('regions');
    if (source) source.setData(collection);
  }

  map.on('load', () => {
    map.addSource('regions', {type: 'geojson', data: {type: 'FeatureCollection', features: []}});
    map.addLayer({id: 'regions-fill', type: 'fill', source: 'regions',
      paint: {'fill-color': ['case', ['boolean', ['feature-state', 'selected'], false], '#d9c7a4', '#dce8d4'],
              'fill-opacity': ['case', ['boolean', ['feature-state', 'hover'], false], .93, .76]}});
    map.addLayer({id: 'regions-line', type: 'line', source: 'regions',
      paint: {'line-color': ['case', ['boolean', ['feature-state', 'selected'], false], colors.gold, colors.line],
              'line-width': ['case', ['boolean', ['feature-state', 'selected'], false], 2.2, .7],
              'line-opacity': .9}});
    map.addSource('focus', {type: 'geojson', data: {type: 'FeatureCollection', features: []}});
    map.addLayer({id: 'focus-fill', type: 'fill', source: 'focus', paint: {'fill-color': '#e4d4ad', 'fill-opacity': .28}});
    map.addLayer({id: 'focus-line', type: 'line', source: 'focus', paint: {'line-color': colors.gold, 'line-width': 2.4}});
    map.on('mousemove', 'regions-fill', (e) => {
      map.getCanvas().style.cursor = state.mode === 'free' ? 'crosshair' : 'pointer';
    });
    map.on('mouseleave', 'regions-fill', () => { if (state.mode === 'region') map.getCanvas().style.cursor = ''; });
    map.on('click', 'regions-fill', (event) => {
      if (state.mode === 'free') return;
      const feature = event.features && event.features[0];
      if (!feature) return;
      const p = feature.properties || {};
      openRegion(String(p.adcode), {name: p.name, level: p.level, center: p.center || p.centroid}, p);
    });
    map.on('click', (event) => {
      if (state.mode !== 'free') return;
      freeLocate(event.lngLat.lat, event.lngLat.lng);
    });
    map.on('moveend', layoutLabels);
    map.on('zoomend', layoutLabels);
    loadLevel('100000', {fit: true, crumb: '全国 · 点击节点探索'});
  });

  async function loadLevel(code, options = {}) {
    if (state.busy) return;
    state.busy = true;
    try {
      const response = await fetch(urlFor(childrenUrl, code));
      if (!response.ok) throw new Error('children');
      const collection = await response.json();
      (collection.features || []).forEach((feature) => {
        if (!feature.id && feature.properties?.adcode) feature.id = Number(feature.properties.adcode);
      });
      setRegions(collection);
      addMarkers(collection.features || []);
      state.level = code === '100000' ? 'country' : ((collection.features || [])[0]?.properties?.level || state.level);
      state.code = code;
      if (options.fit) {
        if (code === '100000') {
          map.fitBounds([[73, 18], [135, 54]], {padding: 24, duration: 500, maxZoom: 4.2});
        } else {
          fitCollection(collection);
        }
      }
      if (options.crumb) $('atlas-crumb').textContent = options.crumb;
      requestAnimationFrame(layoutLabels);
    } catch (error) {
      $('atlas-crumb').textContent = '地图数据暂不可用，请用搜索查找地区';
    } finally {
      state.busy = false;
    }
  }

  function setSelectedFeature(feature, code) {
    map.removeFeatureState({source: 'regions'});
    if (!feature) return;
    if (!feature.id && feature.properties?.adcode) feature.id = Number(feature.properties.adcode);
    map.setFeatureState({source: 'regions', id: feature.id}, {selected: true});
    if (map.getSource('focus')) map.getSource('focus').setData({type: 'FeatureCollection', features: [feature]});
  }

  async function openRegion(code, summary = {}, feature = null) {
    if (!code) return;
    setDetailLoading(summary.name || '地区');
    try {
      const response = await fetch(urlFor(regionUrl, code));
      if (!response.ok) throw new Error('region');
      const payload = await response.json();
      renderDetail(payload);
      if (payload.feature) {
        setSelectedFeature(payload.feature, code);
        if (state.mode === 'region') {
          const level = payload.region.level;
          if (level === 'province' || level === 'city') {
            const path = [payload.province?.name, payload.city?.name, payload.region?.name]
              .filter((value, index, all) => value && all.indexOf(value) === index).join(' → ');
            const suffix = level === 'province' ? '点击城市/区县' : '点击区县';
            loadLevel(code, {fit: true, crumb: path + ' · ' + suffix});
          } else {
            fitCollection({features: [payload.feature]});
          }
        }
      }
    } catch (error) {
      $('atlas-detail').hidden = true; $('atlas-empty').hidden = false;
      $('atlas-empty').innerHTML = '<div class="atlas-empty-note">这个地区的详情暂时读不到，可以在搜索框重新选择省/市/区县。</div>';
    }
  }

  function setDetailLoading(name) {
    $('atlas-empty').hidden = true; $('atlas-detail').hidden = false;
    $('detail-name').textContent = name || '读取中…';
    $('detail-kicker').textContent = 'SELECTED REGION';
    $('detail-coords').textContent = ''; $('detail-crumb').textContent = '';
    $('detail-facts').innerHTML = '<dt>状态</dt><dd>正在读取地区信息…</dd>';
    $('detail-weather').innerHTML = '<p class="meta">正在读取天气…</p>';
    $('detail-knowledge').innerHTML = '';
    $('detail-actions').innerHTML = '';
    $('detail-crops').innerHTML = '';
    $('detail-want').hidden = true;
    $('atlas-want-results').innerHTML = '';
  }

  function renderDetail(payload) {
    const row = payload.region || {};
    const center = row.center || (payload.feature?.properties?.center) || [];
    const province = payload.province?.name || '';
    const city = payload.city?.name || '';
    const county = payload.county?.name || (row.level === 'county' ? row.name : '');
    $('atlas-empty').hidden = true; $('atlas-detail').hidden = false;
    $('detail-kicker').textContent = `SELECTED ${levelLabel(row.level).toUpperCase()}`;
    $('detail-name').textContent = row.name || '未命名地区';
    $('detail-coords').textContent = center.length ? `中心点 ${Number(center[0]).toFixed(4)}°E · ${Number(center[1]).toFixed(4)}°N` : '暂无中心坐标';
    $('detail-crumb').textContent = [province, city, county].filter(Boolean).join(' → ') || row.name || '';
    const facts = [
      ['行政区代码', row.code || '—'],
      ['层级', levelLabel(row.level)],
      ['上一级', row.parent_name || province || '—'],
      ['下级节点', `${row.children_num || payload.children_count || 0} 个`],
      ['知识覆盖', payload.knowledge?.protocol_count ? `${payload.knowledge.protocol_count} 份相关协议` : '暂无本地协议']
    ];
    $('detail-facts').innerHTML = facts.map(([k,v]) => `<dt>${escape(k)}</dt><dd>${escape(v)}</dd>`).join('');
    state.payload = payload;
    renderActions(payload);
    renderKnowledge(payload);
    renderCropRecommendations(payload);
    $('detail-want').hidden = false;
    $('atlas-want-input').value = '';
    $('atlas-want-results').innerHTML = '';
    loadWeather(row.code, payload);
  }

  function renderKnowledge(payload) {
    const k = payload.knowledge || {};
    let html = '<h3>当地种植知识</h3>';
    if (k.protocol_count) {
      html += `<p>有 ${k.protocol_count} 份与该地区相关的协议。地图只负责定位，具体种法以作物页和协议证据为准。</p>`;
    } else {
      html += '<p class="atlas-empty-note">这里暂时没有本地专属协议或农时数据。你仍然可以选择此地、保存地块并记录自己的种植经验；我们不会把通用窗口冒充成当地数据。</p>';
    }
    if (k.has_climate) {
      html += `<p><span class="pill">气候参考</span> 最近的常年气候城市：${escape(k.climate_city || '')}</p>`;
      if (k.normals && k.normals.length) {
        const months = k.normals.slice(0, 4).map((n) => `${n.month}月 ${n.temp_mean ?? '—'}℃`).join(' · ');
        html += `<p class="meta">2020–2024 年月平均摘录（5 年参考）：${escape(months)}</p>`;
      }
    } else {
      html += '<p class="meta">气候：暂未匹配到内置气候参考城市，可先保存地点，后续补充。</p>';
    }
    $('detail-knowledge').innerHTML = html;
  }

  function renderActions(payload) {
    const row = payload.region || {};
    const province = payload.province?.name || row.parent_name || '';
    const city = payload.city?.name || (row.level === 'city' ? row.name : '');
    const county = payload.county?.name || (row.level === 'county' ? row.name : '');
    const climateCity = payload.knowledge?.climate_city || '';
    const q = new URLSearchParams();
    if (province) q.set('province', province); if (city) q.set('city', city);
    if (county) q.set('county', county); if (row.code) q.set('region_code', row.code);
    const siteUrl = '/mine/sites/new/?kind=balcony&' + q.toString();
    const found = [];
    const start = new URLSearchParams();
    if (climateCity) start.set('city', climateCity);
    if (province) start.set('province', province);
    if (county) start.set('county', county);
    if (row.code) start.set('region_code', row.code);
    found.push(`<a class="button" href="/growing/quick/?${start.toString()}">就在这里种</a>`);
    found.push(`<a class="button" href="/map/region/${encodeURIComponent(row.code || '')}/crops/">探索适合作物</a>`);
    found.push(`<a class="button" href="${siteUrl}">保存为我的地</a>`);
    $('detail-actions').innerHTML = found.join('');
  }

  function recCard(item) {
    const art = item.art ? `/static/${item.art}` : '';
    const artHtml = art
      ? `<span class="atlas-rec-art"><img src="${art}" alt="${escape(item.name)}插图" loading="lazy"></span>`
      : `<span class="atlas-rec-art is-pending">${escape(item.art_label || "插画待补")}</span>`;
    return `
      <a class="atlas-rec-card" href="/crops/${encodeURIComponent(item.key)}/">
        ${artHtml}
        <span class="atlas-rec-body"><span class="atlas-rec-cat">${escape(item.category)}${item.season_label ? ' · ' + escape(item.season_label) : ''}</span>
        <strong>${escape(item.name)}</strong>
        <span>容器：${escape(item.pot)}</span>
        <span>方法：${escape(item.method)}</span>
        <small>${escape(item.how)}</small></span>
      </a>`;
  }

  function renderCropRecommendations(payload) {
    const rec = payload.crop_recommendations || {};
    const yard = payload.yard_crop_recommendations || {};
    const box = $('detail-crops');
    if (!rec.items || !rec.items.length) {
      box.innerHTML = `<div class="atlas-recs-empty"><p class="atlas-kicker">LOCAL CROPS</p><h3>这里暂时没有可用的本地作物推荐</h3><p>没有匹配到内置气候城市；你仍然可以选择此地、保存地块，并到作物库按作物查资料。</p><a class="outline" href="/crops/">打开作物知识库</a></div>`;
      return;
    }
    const balconyGrid = rec.items.map(recCard).join('');
    const yardGrid = (yard.items || []).length
      ? yard.items.map(recCard).join('')
      : '<div class="atlas-recs-empty"><p>这一地区的小院推荐还在整理；可以先看阳台推荐或作物图鉴。</p></div>';
    box.innerHTML = `<div class="atlas-recs-head"><div><p class="atlas-kicker">WHAT TO GROW NOW</p><h3>这里现在适合种什么</h3><p>按最近气候城市 <strong>${escape(rec.city)}</strong> · ${escape(rec.month)} 月。先选场景：阳台按 2–5 小时盆栽光照；小院/社区按室外光照、霜冻、排水和菜床/地栽判断。</p></div></div>` +
      `<div class="atlas-scene-switch" role="group" aria-label="推荐场景"><button type="button" class="is-active" data-scene="balcony">阳台</button><button type="button" data-scene="yard">小院/社区</button></div>` +
      `<div class="atlas-scene-panel" data-panel="balcony"><div class="atlas-recs-grid">${balconyGrid}</div></div>` +
      `<div class="atlas-scene-panel" data-panel="yard" hidden>${yard.note ? `<p class="atlas-yard-note">${escape(yard.note)}</p>` : ''}<div class="atlas-recs-grid">${yardGrid}</div></div>`;
    box.querySelectorAll('.atlas-scene-switch button').forEach((button) => {
      button.addEventListener('click', () => {
        box.querySelectorAll('.atlas-scene-switch button').forEach((b) => b.classList.toggle('is-active', b === button));
        box.querySelectorAll('.atlas-scene-panel').forEach((panel) => {
          panel.hidden = panel.dataset.panel !== button.dataset.scene;
        });
      });
    });
  }

  let wantTimer = null;
  $('atlas-want-input').addEventListener('input', (event) => {
    const q = event.target.value.trim();
    clearTimeout(wantTimer);
    if (!q) { $('atlas-want-results').innerHTML = ''; return; }
    wantTimer = setTimeout(async () => {
      try {
        const response = await fetch(`${cropSearchUrl}?q=${encodeURIComponent(q)}`);
        const data = await response.json();
        const payload = state.payload || {};
        const province = payload.province?.name || '';
        const city = payload.city?.name || '';
        const county = payload.county?.name || (payload.region?.level === 'county' ? payload.region.name : '');
        const region = payload.region?.code || '';
        $('atlas-want-results').innerHTML = (data.results || []).map((item) =>
          `<a href="/growing/crop/${encodeURIComponent(item.key)}/?province=${encodeURIComponent(province)}&city=${encodeURIComponent(city)}&county=${encodeURIComponent(county)}&region_code=${encodeURIComponent(region)}"><span>${escape(item.name)}</span><small>${escape(item.category)} · 教我怎么种</small></a>`
        ).join('') || '<p class="meta">没有找到这个作物，试试标准名。</p>';
      } catch (error) {
        $('atlas-want-results').innerHTML = '<p class="meta">作物搜索暂不可用。</p>';
      }
    }, 220);
  });

  async function loadWeather(code, payload) {
    try {
      const response = await fetch(urlFor(weatherUrl, code));
      const data = await response.json();
      renderWeather(data.weather, data.city || payload.city?.name || payload.region?.name);
    } catch (error) {
      $('detail-weather').innerHTML = '<h3>当地天气</h3><p>天气暂不可用，可稍后刷新；不影响地区选择与知识浏览。</p>';
    }
  }

  function renderWeather(weather, place) {
    const box = $('detail-weather');
    if (!weather) { box.innerHTML = '<h3>当地天气</h3><p class="meta">暂时没有天气数据。</p>'; return; }
    if (weather.error) {
      box.innerHTML = `<h3>当地天气</h3><p>${escape(weather.error)}</p><p class="meta">地区选择不受影响。</p>`; return;
    }
    const first = (weather.days || [])[0] || {};
    let html = `<h3>当地天气 · ${escape(place || weather.city || '')}</h3>`;
    html += `<div class="atlas-temp"><strong>${first.tmax ?? '—'}°</strong><span>最高 / 最低 ${first.tmin ?? '—'}° · ${escape(first.date || '')}</span></div>`;
    html += '<table><thead><tr><th>日期</th><th>高温</th><th>低温</th><th>降水</th></tr></thead><tbody>';
    (weather.days || []).slice(0, 5).forEach((day) => {
      html += `<tr><td>${escape(day.date || '')}</td><td>${day.tmax ?? '—'}°</td><td>${day.tmin ?? '—'}°</td><td>${day.precip ?? '0'}mm</td></tr>`;
    });
    html += '</tbody></table><p class="meta">Open-Meteo 模型预报，不是官方预警。</p>';
    box.innerHTML = html;
  }

  let reverseMarker = null;
  async function freeLocate(lat, lng) {
    state.mode = 'free';
    $('atlas-mode-hint').textContent = '自由落点';
    if (reverseMarker) reverseMarker.remove();
    const node = document.createElement('div'); node.className = 'atlas-reverse-marker'; node.title = '自由落点';
    reverseMarker = new maplibregl.Marker({element: node, anchor: 'center'}).setLngLat([lng, lat]).addTo(map);
    $('atlas-crumb').textContent = `自由落点 · ${lat.toFixed(4)}N ${lng.toFixed(4)}E · 正在匹配行政区`;
    try {
      const response = await fetch(`${reverseUrl}?lat=${encodeURIComponent(lat)}&lng=${encodeURIComponent(lng)}`);
      const data = await response.json();
      if (data.detail) {
        renderDetail(data.detail);
        $('detail-crumb').textContent = data.matched ? '逆地理匹配：本地行政区边界' : '边界外/边缘，显示最近地区';
        $('atlas-crumb').textContent = `自由落点 · ${data.detail.region?.name || '未匹配'} · ${data.matched ? '已匹配' : '最近地区'}`;
      } else {
        $('atlas-crumb').textContent = '自由落点：附近没有可匹配的行政区';
        $('atlas-empty').hidden = false; $('atlas-detail').hidden = true;
        $('atlas-empty').innerHTML = '<div class="atlas-empty-note">这个位置没有匹配到本地行政区数据，可以拖动到陆地区域再点一次，或用搜索选择省/市/区县。</div>';
      }
    } catch (error) {
      $('atlas-crumb').textContent = '自由落点匹配失败，请用搜索选择地区';
    }
  }

  function setMode(mode) {
    state.mode = mode;
    const regionBtn = $('mode-region'), freeBtn = $('mode-free');
    regionBtn.classList.toggle('is-on', mode === 'region'); freeBtn.classList.toggle('is-on', mode === 'free');
    $('atlas-mode-hint').textContent = mode === 'free' ? '自由落点' : '地区探索';
    map.getCanvas().style.cursor = mode === 'free' ? 'crosshair' : '';
    if (mode === 'free') $('atlas-crumb').textContent = '自由落点 · 在地图任意位置点击';
  }
  $('mode-region').addEventListener('click', () => setMode('region'));
  $('mode-free').addEventListener('click', () => setMode('free'));

  let searchTimer = null;
  $('atlas-search').addEventListener('input', (event) => {
    const q = event.target.value.trim();
    clearTimeout(searchTimer);
    if (!q) { $('atlas-suggest').hidden = true; return; }
    searchTimer = setTimeout(async () => {
      try {
        const response = await fetch(`${searchUrl}?q=${encodeURIComponent(q)}`);
        const data = await response.json();
        if (!data.results?.length) { $('atlas-suggest').hidden = true; return; }
        $('atlas-suggest').innerHTML = data.results.map((item) =>
          `<button type="button" data-code="${escape(item.code)}"><span>${escape(item.display)}</span><small>${escape(item.level_label)}</small></button>`).join('');
        $('atlas-suggest').hidden = false;
        $('atlas-suggest').querySelectorAll('button').forEach((button) => {
          button.addEventListener('click', () => selectSearchResult(button.dataset.code));
        });
      } catch (error) { $('atlas-suggest').hidden = true; }
    }, 220);
  });
  document.addEventListener('click', (event) => {
    if (!event.target.closest('.atlas-search')) $('atlas-suggest').hidden = true;
  });

  async function selectSearchResult(code) {
    $('atlas-suggest').hidden = true;
    $('atlas-search').blur();
    setDetailLoading('读取中…');
    try {
      const response = await fetch(urlFor(regionUrl, code));
      if (!response.ok) throw new Error('region');
      const payload = await response.json();
      renderDetail(payload);
      if (payload.feature) {
        setSelectedFeature(payload.feature);
        fitCollection({features: [payload.feature]});
        $('atlas-crumb').textContent = [payload.province?.name, payload.city?.name, payload.region?.name].filter(Boolean).join(' → ');
      }
    } catch (error) {
      $('atlas-crumb').textContent = '没有找到这个地区';
    }
  }

  document.querySelectorAll('[data-map-action]').forEach((button) => {
    button.addEventListener('click', () => {
      const action = button.dataset.mapAction;
      if (action === 'in') map.zoomIn();
      else if (action === 'out') map.zoomOut();
      else if (action === 'home') {
        setMode('region'); map.easeTo({center: [104.2, 35.4], zoom: 3.1, duration: 450});
        loadLevel('100000', {fit: true, crumb: '全国 · 点击节点探索'});
        $('atlas-empty').hidden = false; $('atlas-detail').hidden = true;
        if (reverseMarker) { reverseMarker.remove(); reverseMarker = null; }
      }
    });
  });
})();
