(function () {
  "use strict";

  var stage = document.getElementById("soil-game-stage");
  var progress = document.getElementById("game-progress");
  var nav = document.getElementById("game-nav");
  var back = document.getElementById("game-back");
  var restart = document.getElementById("game-restart");
  if (!stage) return;

  var cropChoices = [];
  var cropScript = document.getElementById("crop-choices");
  try { cropChoices = JSON.parse(cropScript.textContent || "[]"); } catch (error) { cropChoices = []; }
  var recommendationList = [];
  var recScript = document.getElementById("game-recommendations");
  try { recommendationList = JSON.parse(recScript.textContent || "[]"); } catch (error) { recommendationList = []; }

  var potOptions = [
    { value: "small", label: "小盆 12–15cm", note: "窗台、香草、少量叶菜", rank: 1 },
    { value: "standard", label: "标准盆 18–22cm", note: "叶菜、草莓、多数草花", rank: 2 },
    { value: "deep", label: "深盆 25cm 以上", note: "番茄、瓜类、球根、果树", rank: 3 }
  ];
  var soilOptions = [
    { value: "bag", label: "买通用营养土", note: "省事，选疏松透气、带排水孔的配方" },
    { value: "mix", label: "园土 + 珍珠岩", note: "成本低；有成熟堆肥时再拌入" },
    { value: "custom", label: "椰糠/泥炭 + 珍珠岩", note: "更轻、更适合阳台盆栽" }
  ];

  var guides = {
    tomato: {
      potRec: "deep",
      potText: "番茄根系深、植株高，建议 25–30cm 深、15–20L 的盆，底部必须有排水孔。",
      soilText: "疏松、排水好、pH 6～6.8 最合适；可以用园土 + 成熟堆肥 + 珍珠岩。",
      compost: { "with": "缓苗更稳，坐果期更有后劲；别过量，避免烧根或徒长。", "without": "底肥不足时苗期偏弱、后期要更勤追肥；基质肥沃时差别会小一些。" },
      methods: {
        transplant: { label: "先育苗再移栽", steps: ["装土至七分满；盆底必须有排水孔，陶粒只能辅助，不能替代排水孔。", "带土坨定植，把茎埋到子叶下方，轻压。", "浇透定根水，缓苗 3–5 天放散射光处。", "缓苗后给足光照，插支架，见干见湿。"] },
        seedling: { label: "买苗定植", steps: ["买回来的苗先浇透水，当天定植。", "保护根坨，栽到子叶下方，轻压。", "浇透定根水，缓苗几天后正常见光。"] }
      },
      recommend: "transplant"
    },
    tulip: {
      potRec: "deep",
      potText: "球根需要深度：盆深 20cm 以上，20cm 左右的盆可种 5–8 球，底部要排水好。",
      soilText: "疏松排水的沙质土，pH 6～7；宁可稍干，不要积水。",
      compost: { "with": "土壤更疏松排水，球根更舒服；未腐熟或过量容易烂球，少量用。", "without": "球根自身有养分，不施也能开；重点仍是排水和花后养球。" },
      methods: { bulb: { label: "种球", steps: ["球尖朝上，覆土距球顶 5–10cm。", "浇透定根水，放冷凉处发根。", "出芽后移到光照充足处，花期保持土壤微润。"] } },
      recommend: "bulb"
    },
    lettuce: {
      potRec: "standard",
      potText: "叶菜根浅，15–20cm 深的盆就够；每株留 15–20cm 间距，别太密。",
      soilText: "疏松、保水、排水兼顾，pH 6～6.8；底肥用成熟堆肥，追肥少量多次。",
      compost: { "with": "叶菜喜氮，成熟堆肥作基肥叶片更厚实；配合追肥和水分管理。", "without": "底肥不足时叶片偏小、长势慢，需要更早追肥。" },
      methods: {
        direct: { label: "直接播种", steps: ["装土至八分满，浇透底水。", "按标签播深撒播或点播，覆薄土，保持湿润。", "出苗后间苗，每株留 15–20cm。"] },
        transplant: { label: "育苗移栽", steps: ["先在育苗盘播种，长出 2–3 片真叶。", "带土移栽，别埋住心叶。", "浇透定根水，缓苗后正常见光。"] }
      },
      recommend: "direct"
    },
    blueberry: {
      potRec: "deep",
      potText: "蓝莓根系浅但需要大空间，建议 25–30L 的盆，底部排水一定要好。",
      soilText: "关键是酸性土：pH 4.5～5.5，用泥炭/松针土；普通堆肥可能抬高 pH，要少量用或先调酸。",
      compost: { "with": "蓝莓喜酸性：普通堆肥可能抬高 pH，建议用酸性基质、堆肥只少量。", "without": "不施堆肥不一定是坏事，关键是保持酸性和排水好；pH 不对时施再多肥也难长好。" },
      methods: { seedling: { label: "买苗定植", steps: ["盆底必须有排水孔；陶粒只能辅助，不能替代排水孔。", "浅栽，根颈与土面齐平，别埋太深。", "浇透水，放光照充足处，保持基质湿润但不积水。"] } },
      recommend: "seedling"
    },
    strawberry: {
      potRec: "standard",
      potText: "草莓根系浅，18–22cm 深的盆即可；每盆 1–2 株，留出通风空间。",
      soilText: "疏松、排水好、富含有机质，pH 5.5～6.5；成熟堆肥做底肥，别过量。",
      compost: { "with": "有机质利于根系和果实，但氮过多容易徒长、病害多，要控量。", "without": "底肥不足时果实偏小、后劲不足，需要少量多次追肥。" },
      methods: {
        seedling: { label: "买苗定植", steps: ["装土至盆口下 2–3cm。", "根颈（弓背方向朝外）与土面齐平，不埋心、不露根。", "浇透定根水，缓苗后给足光照。"] },
        transplant: { label: "育苗移栽", steps: ["先在小盆育苗，长出 3–4 片真叶。", "带土移栽，根颈与土面齐平。", "浇透定根水，缓苗期遮阴。"] }
      },
      recommend: "seedling"
    }
  };

  function genericGuide(category) {
    var deep = ["球根花卉", "茄果类", "瓜类", "豆类", "水果类", "木本花卉", "藤本花卉"].indexOf(category) >= 0;
    return {
      potRec: deep ? "deep" : "standard",
      potText: deep ? "这一类比一般叶菜需要更深的盆，建议 20–25cm 以上，底部排水要好。" : "这一类根系不深，15–20cm 的盆通常够用，注意排水孔。",
      soilText: "疏松、排水好、富含有机质的土最稳；成熟堆肥做底肥，追肥少量多次。",
      compost: { "with": "成熟堆肥能改善保水和缓苗，苗期通常更稳；未腐熟或过量会伤根。", "without": "不施堆肥时，长势更多取决于底土肥力和后续追肥；底肥不足时苗期偏弱。" },
      methods: {
        direct: { label: "直接播种", steps: ["装土至八分满，浇透底水。", "按种子标签播深，覆土，保持湿润。", "出苗后间苗，留出通风空间。"] },
        transplant: { label: "育苗移栽", steps: ["先在育苗盘播种，长出真叶。", "带土移栽，别埋住心叶。", "浇透定根水，缓苗后正常见光。"] },
        seedling: { label: "买苗定植", steps: ["保护根坨，尽快定植。", "栽到原土痕位置，轻压。", "浇透定根水。"] }
      },
      recommend: "transplant"
    };
  }

  var state = {
    phase: "pot", crop: stage.dataset.crop || "", cropName: stage.dataset.cropName || "",
    cropCategory: stage.dataset.cropCategory || "", city: stage.dataset.city || "",
    province: stage.dataset.province || "", month: stage.dataset.month || "",
    sun: stage.dataset.sun || "", fromCropParam: Boolean(stage.dataset.crop),
    pot: null, soil: null, compost: null, compostMethod: null, method: null,
    risk: false, riskMonths: []
  };

  function guide() { return guides[state.crop] || genericGuide(state.cropCategory); }
  function cropLabel() {
    if (!state.crop) return "";
    return '<p class="game-crop-chip">这一茬：<strong>' + state.cropName + "</strong>" + (state.cropCategory ? " · " + state.cropCategory : "") + "</p>";
  }
  function renderProgress(active) {
    Array.prototype.forEach.call(progress.children, function (item) {
      item.classList.toggle("is-active", item.dataset.dot === active);
      item.classList.toggle("is-done", item.dataset.dot === "planting" && active === "planting");
    });
  }
  function optionButton(value, label, note, extra) {
    return '<button type="button" class="game-option' + (extra || "") + '" data-value="' + value + '"><span class="game-option-label">' + label + '</span><span class="game-option-note">' + note + '</span></button>';
  }
  function bind(selector, handler) {
    Array.prototype.forEach.call(stage.querySelectorAll(selector), function (button) {
      button.addEventListener("click", function () { handler(button.dataset.value); });
    });
  }
  function nextRow(label) { return '<div class="game-next-row"><button type="button" class="button" id="game-next">' + label + "</button></div>"; }
  function bindNext(handler) { var next = document.getElementById("game-next"); if (next) next.addEventListener("click", handler); }

  function renderCropPicker() {
    progress.hidden = true;
    stage.innerHTML = '<div class="game-question"><p class="game-step">先确定这一茬种什么</p><h2>你准备种什么？</h2><p class="game-hint">选好后，跟着做选盆、选土、下种三步。</p><div class="game-options game-crop-options">' +
      cropChoices.map(function (crop) {
        return '<button type="button" class="game-option game-crop-option" data-key="' + crop.key + '" data-name="' + crop.name + '" data-category="' + crop.category + '"><span class="game-option-label">' + crop.name + '</span><span class="game-option-note">' + crop.category + '</span></button>';
      }).join("") + "</div></div>";
    nav.hidden = true;
    Array.prototype.forEach.call(stage.querySelectorAll(".game-crop-option"), function (button) {
      button.addEventListener("click", function () {
        state.crop = button.dataset.key; state.cropName = button.dataset.name; state.cropCategory = button.dataset.category;
        state.phase = "pot"; progress.hidden = false; render();
      });
    });
  }

  function updateCropHeader() {
    var line = document.getElementById("game-crop-line");
    if (!line) return;
    line.innerHTML = state.crop ? '这一茬：<strong>' + state.cropName + "</strong><span>" + (state.cropCategory || "") + "</span>" : "";
  }

  function selectCrop(key, name, category, inSeason, months) {
    state.crop = key;
    state.cropName = name;
    state.cropCategory = category;
    state.riskMonths = months || [];
    updateCropHeader();
    if (inSeason) state.phase = "pot";
    else state.phase = "risk";
    render();
  }

  function cropSelectCard(item) {
    var status = item.in_season ? "参考月份内" : "参考月份：" + item.months.join("、") + " 月";
    return '<button type="button" class="game-rec-card" data-key="' + item.key + '" data-name="' + item.name + '" data-category="' + item.category + '" data-inseason="' + (item.in_season ? "1" : "0") + '" data-months="' + item.months.join(",") + '"><span class="game-rec-head"><strong>' + item.name + '</strong><span>' + item.category + '</span></span><span class="game-rec-status">' + status + '</span><span class="game-rec-reason">' + (item.reason || "") + '</span></button>';
  }

  function renderCropSelect() {
    progress.hidden = true;
    nav.hidden = true;
    var recs = recommendationList;
    var recHtml = recs.length
      ? recs.map(cropSelectCard).join("")
      : '<p class="game-small">这个地方暂时没有整理好的推荐作物，你可以直接从下面自己选。</p>';
    var allHtml = cropChoices.map(function (crop) {
      return '<button type="button" class="game-crop-item" data-key="' + crop.key + '" data-name="' + crop.name + '" data-category="' + crop.category + '">' + crop.name + '<span>' + crop.category + '</span></button>';
    }).join("");
    stage.innerHTML = '<div class="game-question"><p class="game-step">这一步 · 选作物</p><h2>你在' + state.city + '，' + state.month + ' 月能种这些</h2><p class="game-hint">推荐基于你的城市、月份和日照。不想种推荐的也可以自己挑，但会先告诉你风险。</p><div class="game-rec-list">' + recHtml + '</div><details class="game-all-crops"><summary>都不合适？自己选作物</summary><input type="search" id="game-crop-search" placeholder="搜作物名，如草莓、月季"><div class="game-all-crop-list">' + allHtml + '</div></details></div>';
    updateCropHeader();
    Array.prototype.forEach.call(stage.querySelectorAll(".game-rec-card"), function (button) {
      button.addEventListener("click", function () {
        selectCrop(button.dataset.key, button.dataset.name, button.dataset.category, button.dataset.inseason === "1", button.dataset.months.split(",").filter(Boolean));
      });
    });
    Array.prototype.forEach.call(stage.querySelectorAll(".game-crop-item"), function (button) {
      button.addEventListener("click", function () {
        var rec = recommendationList.filter(function (item) { return item.key === button.dataset.key; })[0];
        selectCrop(button.dataset.key, button.dataset.name, button.dataset.category, Boolean(rec && rec.in_season), rec ? rec.months : []);
      });
    });
    var search = document.getElementById("game-crop-search");
    if (search) {
      search.addEventListener("input", function () {
        var query = search.value.trim();
        Array.prototype.forEach.call(stage.querySelectorAll(".game-crop-item"), function (button) {
          button.hidden = Boolean(query) && button.textContent.indexOf(query) === -1;
        });
      });
    }
  }

  function riskAdvice(key) {
    var advice = {
      strawberry: ["放室内或小拱棚保温，避免冷风直吹。", "盆土见干见湿，别积水烂根。", "光照不足时补光；不按这个做，苗容易死。"],
      tulip: ["必须冷凉春化，别放暖气房。", "盆土排水好，宁干勿湿。", "花后养球；不按这个做容易消苞或烂球。"],
      tomato: ["温度低时先放室内或保温，别露在冷风里。", "光照不足会徒长，尽量给足直射光。", "控水，见干见湿。"],
      blueberry: ["必须用酸性土，普通土会黄叶。", "冬季防冻，别让盆土长期积水。", "光照要足。"],
      lettuce: ["低温生长慢，注意保温和光照。", "别浇太多水，防烂根。", "可以种，但周期会变长。"]
    };
    return advice[key] || ["必须严格按温度、光照、水肥和盆土条件执行。", "先小规模试，不要一次种满。", "出现异常及时记录；不按方法容易死。"];
  }

  function renderRisk() {
    progress.hidden = true;
    nav.hidden = true;
    var windowText = state.riskMonths.length ? "它的参考窗口是 " + state.riskMonths.join("、") + " 月" : "它不在这个地方的推荐名单里";
    var advice = riskAdvice(state.crop).map(function (item) { return "<li>" + item + "</li>"; }).join("");
    stage.innerHTML = '<div class="game-question"><p class="game-step">风险确认</p><h2>可以种，但必须按方法</h2><p class="game-hint">你在' + state.city + '，' + state.month + ' 月想种' + state.cropName + '；它的' + windowText + '。不按下面的条件做，很可能直接死。</p><div class="game-risk-box"><h3>必须做到</h3><ul>' + advice + '</ul></div><label class="game-risk-check"><input type="checkbox" id="risk-ack"> 我了解风险，愿意按严格方法种</label><div class="actions"><button type="button" class="button" id="risk-continue" disabled>继续：选盆</button><button type="button" class="outline" id="risk-back">换一个作物</button></div></div>';
    updateCropHeader();
    var ack = document.getElementById("risk-ack");
    var next = document.getElementById("risk-continue");
    ack.addEventListener("change", function () { next.disabled = !ack.checked; });
    next.addEventListener("click", function () { state.risk = true; state.phase = "pot"; render(); });
    document.getElementById("risk-back").addEventListener("click", function () { state.phase = "cropselect"; render(); });
  }

  function renderPot() {
    var data = guide();
    var feedback = "";
    if (state.pot) {
      var chosen = potOptions.filter(function (option) { return option.value === state.pot; })[0];
      var rec = potOptions.filter(function (option) { return option.value === data.potRec; })[0];
      if (chosen.rank < rec.rank) feedback = '<div class="game-feedback is-warn">这个盆偏小或偏浅：' + (state.cropName || "这一茬") + "需要更大的根系空间，容易长不大或很快缺水。</div>";
      else if (chosen.rank > rec.rank) feedback = '<div class="game-feedback">盆够大，但注意别浇太多水：盆大土多、干得慢。</div>';
      else feedback = '<div class="game-feedback is-good">尺寸合适：' + data.potText + "</div>";
    }
    stage.innerHTML = '<div class="game-question"><p class="game-step">第 1 步 · 选盆</p><h2>给' + (state.cropName || "这一茬") + '选个多大的盆？</h2><p class="game-hint">' + data.potText + '</p><div class="game-options">' +
      potOptions.map(function (option) {
        var badge = option.value === data.potRec ? ' <em class="game-recommend">推荐</em>' : "";
        return optionButton(option.value, option.label + badge, option.note, state.pot === option.value ? " is-selected" : "");
      }).join("") + "</div>" + feedback + (state.pot ? nextRow("下一步：选土") : "") + "</div>";
    nav.hidden = false; back.hidden = Boolean(stage.dataset.crop);
    bind(".game-option", function (value) { state.pot = value; renderPot(); });
    bindNext(function () { state.phase = "soil"; render(); });
    renderProgress("pot");
  }

  var methodIcons = {
    box: '<svg viewBox="0 0 60 60" aria-hidden="true"><rect x="8" y="20" width="44" height="28" rx="3" fill="#DDE7D0" stroke="#6C7F5B" stroke-width="2"/><path d="M6 15h48v8H6Z" fill="#B7CBA3" stroke="#6C7F5B" stroke-width="2"/><path d="M8 32h44M8 40h44" stroke="#8FA27C" stroke-width="5" opacity=".6"/></svg>',
    berkeley: '<svg viewBox="0 0 60 60" aria-hidden="true"><path d="M10 48c2-20 12-32 20-32s18 12 20 32Z" fill="#C6D8B2" stroke="#6C7F5B" stroke-width="2"/><path d="M30 16V8" stroke="#6C7F5B" stroke-width="2"/><circle cx="30" cy="6" r="4" fill="#F1E4BE" stroke="#BF9B61" stroke-width="1.5"/><path d="M20 30c-3-4-3-7 0-10M30 28c-3-4-3-7 0-10M40 30c3-4 3-7 0-10" fill="none" stroke="#A9BBA0" stroke-width="2" stroke-linecap="round"/></svg>',
    worm: '<svg viewBox="0 0 60 60" aria-hidden="true"><rect x="13" y="16" width="34" height="34" rx="3" fill="#DDE7D0" stroke="#6C7F5B" stroke-width="2"/><path d="M11 11h38v7H11Z" fill="#B7CBA3" stroke="#6C7F5B" stroke-width="2"/><path d="M17 40c6-4 10 4 16-2s8 3 12-1" fill="none" stroke="#7C5540" stroke-width="3" stroke-linecap="round"/></svg>',
    bokashi: '<svg viewBox="0 0 60 60" aria-hidden="true"><rect x="16" y="18" width="28" height="30" rx="3" fill="#DDE7D0" stroke="#6C7F5B" stroke-width="2"/><path d="M14 11h32v8H14Z" fill="#B7CBA3" stroke="#6C7F5B" stroke-width="2"/><path d="M16 30h28M16 37h28" stroke="#A9BBA0" stroke-width="4" opacity=".75"/><path d="M39 43h7v5h-7Z" fill="#BF9B61" stroke="#8A7248" stroke-width="1.5"/></svg>'
  };
  var compostMethods = [
    { value: "box", label: "家庭通气堆肥箱", space: "0.5–1㎡", smell: "低", cost: "约 130–480 元", pros: "原料好找、成本低", cons: "要管湿度/翻堆，冬天慢" },
    { value: "berkeley", label: "伯克利 18 日热堆肥", space: "约 1m³ + 翻堆空间", smell: "管理好时低", cost: "约 220–880 元", pros: "分解快、成品量大", cons: "要批量原料和体力翻堆" },
    { value: "worm", label: "蚯蚓箱", space: "0.2–0.5㎡", smell: "低（土味）", cost: "约 120–490 元", pros: "占地小、适合阳台", cons: "处理量小、怕热怕冷" },
    { value: "bokashi", label: "波卡西密封发酵", space: "0.2㎡（一个桶）", smell: "密封几乎无味", cost: "约 130–480 元/起步", pros: "小空间、可处理厨余", cons: "只是预处理，还要二次分解" }
  ];

  function renderSoil() {
    var data = guide();
    stage.innerHTML = '<div class="game-question"><p class="game-step">第 2 步 · 选土</p><h2>用什么土？</h2><p class="game-hint">' + data.soilText + '</p><div class="game-options">' +
      soilOptions.map(function (option) {
        return optionButton(option.value, option.label, option.note, state.soil === option.value ? " is-selected" : "");
      }).join("") + "</div>" + (state.soil ? nextRow("下一步：怎么堆肥") : "") + "</div>";
    nav.hidden = false; back.hidden = false;
    bind(".game-option", function (value) { state.soil = value; renderSoil(); });
    bindNext(function () { state.phase = "compost"; render(); });
    renderProgress("soil");
  }

  function renderCompost() {
    var data = guide();
    var method = compostMethods.filter(function (item) { return item.value === state.compostMethod; })[0];
    var effect = "";
    if (state.compost === "use") effect = '<div class="game-feedback is-good">有成熟堆肥：' + data.compost.with + "</div>";
    if (state.compost === "make") effect = '<div class="game-feedback is-warn">这一茬没有现成堆肥，不能直接用。先选一种做法：做好后需要数周到数月熟化；急着用可以买充分腐熟的成品。别把未腐熟的自制堆肥直接用在食用作物上。</div>';
    if (state.compost === "none") effect = '<div class="game-feedback">不用堆肥：' + data.compost.without + "</div>";
    var methods = "";
    if (state.compost === "make") {
      methods = '<h3 class="game-subtitle">你打算怎么堆？（先看面积、气味和利弊）</h3><div class="game-options game-method-options">' +
        compostMethods.map(function (item) {
          return '<button type="button" class="game-method-card' + (state.compostMethod === item.value ? " is-selected" : "") + '" data-value="' + item.value + '"><span class="game-method-art">' + (methodIcons[item.value] || "") + '</span><span class="name">' + item.label + '</span><span class="meta">面积：' + item.space + ' · 气味：' + item.smell + ' · 成本：' + item.cost + '</span><span class="pros">利：' + item.pros + '</span><span class="cons">弊：' + item.cons + '</span></button>';
        }).join("") + "</div>" +
        '<p class="game-small">不确定选哪个？家庭通气箱最稳妥；空间小选蚯蚓箱或波卡西；有地有料再考虑伯克利热堆肥。</p>' +
        (state.compostMethod ? '<a class="game-method-more" href="/growing/compost/' + state.compostMethod + '/" target="_blank" rel="noopener">看具体怎么堆：面积、气味、利弊和步骤 →</a>' : "");
    }
    var ready = state.compost === "use" || state.compost === "none" || (state.compost === "make" && state.compostMethod);
    stage.innerHTML = '<div class="game-question"><p class="game-step">第 3 步 · 堆肥</p><h2>这茬的堆肥怎么安排？</h2><div class="game-options">' +
      optionButton("use", "有成熟堆肥", "直接用，作基肥", state.compost === "use" ? " is-selected" : "") +
      optionButton("make", "没有现成的，但愿意自制/外购", "先做起来，留给下一茬或以后", state.compost === "make" ? " is-selected" : "") +
      optionButton("none", "不用堆肥", "靠底土和追肥", state.compost === "none" ? " is-selected" : "") +
      "</div>" + methods + effect + (ready ? nextRow("下一步：怎么种") : "") + "</div>";
    nav.hidden = false; back.hidden = false;
    var groups = stage.querySelectorAll(".game-options");
    Array.prototype.forEach.call(groups[0].querySelectorAll(".game-option"), function (button) {
      button.addEventListener("click", function () {
        state.compost = button.dataset.value;
        if (state.compost !== "make") state.compostMethod = null;
        renderCompost();
      });
    });
    if (groups[1]) {
      Array.prototype.forEach.call(groups[1].querySelectorAll(".game-method-card"), function (button) {
        button.addEventListener("click", function () { state.compostMethod = button.dataset.value; renderCompost(); });
      });
    }
    bindNext(function () { state.phase = "plant"; render(); });
    renderProgress("compost");
  }

  function renderPlant() {
    var data = guide();
    var keys = Object.keys(data.methods);
    var selected = state.method && data.methods[state.method] ? data.methods[state.method] : null;
    var steps = selected ? '<div class="game-steps"><h3 class="game-subtitle">' + selected.label + "怎么做</h3><ol>" + selected.steps.map(function (step) { return "<li>" + step + "</li>"; }).join("") + "</ol></div>" : "";
    stage.innerHTML = '<div class="game-question"><p class="game-step">第 3 步 · 怎么种</p><h2>' + (state.cropName || "这一茬") + '怎么下种？</h2><div class="game-options">' +
      keys.map(function (key) {
        var method = data.methods[key];
        var badge = key === data.recommend ? ' <em class="game-recommend">推荐</em>' : "";
        return optionButton(key, method.label + badge, "看具体步骤", state.method === key ? " is-selected" : "");
      }).join("") + "</div>" + steps + (selected ? nextRow("完成准备，看看总结") : "") + "</div>";
    nav.hidden = false; back.hidden = false;
    bind(".game-option", function (value) { state.method = value; renderPlant(); });
    bindNext(function () { state.phase = "done"; render(); });
    renderProgress("planting");
  }

  function renderDone() {
    var data = guide();
    var pot = potOptions.filter(function (option) { return option.value === state.pot; })[0] || {};
    var soil = soilOptions.filter(function (option) { return option.value === state.soil; })[0] || {};
    var method = state.method && data.methods[state.method] ? data.methods[state.method].label : "";
    var action = state.crop ? '<a class="button" href="/crops/' + state.crop + '/">打开' + state.cropName + '的作物档案</a>' : '<a class="button" href="/growing/">去种一茬</a>';
    stage.innerHTML = '<div class="game-result"><p class="game-step">准备完成</p><h2>可以开始种了</h2>' +
      '<div class="game-done-grid">' +
      '<div class="game-done-item"><span class="game-done-num">1</span><div><strong>盆：' + (pot.label || "") + '</strong><p>' + data.potText + "</p></div></div>" +
      '<div class="game-done-item"><span class="game-done-num">2</span><div><strong>土：' + (soil.label || "") + '</strong><p>' + data.soilText + "</p></div></div>" +
      '<div class="game-done-item"><span class="game-done-num">3</span><div><strong>堆肥：' + (state.compost === "use" ? "有成熟堆肥，作基肥" : state.compost === "make" ? "准备做" + (compostMethods.filter(function (item) { return item.value === state.compostMethod; })[0] || {}).label + "，熟化后再用；这茬先不用" : "这茬不用堆肥") + '</strong><p>' + (state.compost === "use" ? data.compost.with : state.compost === "make" ? "堆肥需要数周到数月熟化，先开一批或外购成品；这一次先按不施堆肥种。" : data.compost.without) + "</p></div></div>" +
      '<div class="game-done-item"><span class="game-done-num">4</span><div><strong>' + method + '</strong><p>按上面的步骤下种；第一次浇透定根水，之后见干见湿。</p></div></div>' +
      '</div><h3 class="game-compare-title">对 ' + (state.cropName || "这一茬") + ' 的影响（示意）</h3><div class="game-compare">' +
      '<div class="game-compare-card ' + (state.compost === "use" ? "is-chosen" : "") + '"><div class="game-compare-art"></div><div class="game-compare-body"><span class="game-compare-kicker">用成熟堆肥</span><p>' + data.compost.with + "</p></div></div>" +
      '<div class="game-compare-card ' + (state.compost !== "use" ? "is-chosen" : "") + '"><div class="game-compare-art"></div><div class="game-compare-body"><span class="game-compare-kicker">不施堆肥</span><p>' + data.compost.without + "</p></div></div>" +
      '</div><p class="game-compare-note">示意，不是产量预测；实际长势受品种、光照、水分和用量影响。' + (state.compost === "make" ? " 这一茬先按不施堆肥种，堆肥做好后留给下一茬。" : "") + '</p>' +
      '<div class="game-result-actions">' + action + '<button type="button" class="outline" id="game-restart-inline">重新开始</button></div>' +
      '<p class="meta">这是种植建议，不是检测报告或专业审核；有污染疑虑、用药和食品安全问题请按当地专业意见处理。</p></div>';
    renderProgress("planting");
    nav.hidden = true;
    document.getElementById("game-restart-inline").addEventListener("click", reset);
  }

  function render() {
    if (state.phase === "cropselect") renderCropSelect();
    else if (state.phase === "risk") renderRisk();
    else if (state.phase === "pot") renderPot();
    else if (state.phase === "soil") renderSoil();
    else if (state.phase === "compost") renderCompost();
    else if (state.phase === "plant") renderPlant();
    else renderDone();
  }
  function reset() {
    state = { phase: stage.dataset.crop ? "pot" : "cropselect", crop: stage.dataset.crop || "", cropName: stage.dataset.cropName || "", cropCategory: stage.dataset.cropCategory || "", city: stage.dataset.city || "", province: stage.dataset.province || "", month: stage.dataset.month || "", sun: stage.dataset.sun || "", fromCropParam: Boolean(stage.dataset.crop), pot: null, soil: null, compost: null, compostMethod: null, method: null, risk: false, riskMonths: [] };
    progress.hidden = !state.crop; render();
  }
  restart.addEventListener("click", reset);
  back.addEventListener("click", function () {
    if (state.phase === "plant") state.phase = "compost";
    else if (state.phase === "compost") state.phase = "soil";
    else if (state.phase === "soil") state.phase = "pot";
    else if (state.phase === "pot" && !state.fromCropParam) state.phase = "cropselect";
    else if (state.phase === "pot" && state.pot) state.pot = null;
    render();
  });
  if (!state.crop) state.phase = state.city ? "cropselect" : "crop";
  progress.hidden = state.phase !== "pot";
  render();
})();
