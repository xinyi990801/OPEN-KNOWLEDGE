(function () {
  "use strict";
  var config = {};
  try { config = JSON.parse(document.getElementById("plan-data").textContent); } catch (e) { config = {}; }
  var cardsRoot = document.getElementById("plan-cards");
  var summaryRoot = document.getElementById("plan-summary");
  var result = document.getElementById("plan-result");
  if (!cardsRoot || !summaryRoot) return;

  var sourceMap = {
    window: { label: "阳台参考窗口：通用 9–10 月；浙江 9 月（大棚草莓生产技术规程）", href: config.cropUrl },
    protocol: { label: "科证法协议 v" + (config.protocolVersion || "2") + "（草莓）", href: config.protocolUrl },
    guide: { label: "我的用法｜测土、堆肥和种一茬", href: config.guideUrl }
  };

  var decisions = [
    {
      key: "facility", title: "放在哪里", question: "你打算把它放在哪种阳台？", source: "window",
      options: [
        { value: "indoor", label: "室内补光", recommended: true },
        { value: "closed", label: "封闭阳台" },
        { value: "open", label: "开放阳台" }
      ],
      why: "南京 11 月夜间温度低；草莓开花结果适温约 15–25℃，而你的阳台只有 2–5 小时直射光。室内或封闭阳台 + 补光，是把这个组合救回来的第一步。",
      fail: "开放阳台遇霜冻或持续低温，花芽、幼果会受害，甚至整株停止生长。"
    },
    {
      key: "seedling", title: "用什么苗", question: "苗从哪来？", source: "protocol",
      options: [
        { value: "virusfree", label: "脱毒商品苗", recommended: true },
        { value: "own", label: "自繁苗" }
      ],
      why: "脱毒苗病毒病少、缓苗快。自繁苗可能带病毒，弱苗在低温弱光下更难恢复。",
      fail: "自繁苗带病毒或根系差，定植后长时间不发新叶，最后变成僵苗。"
    },
    {
      key: "date", title: "什么时候种", question: "定植时间怎么定？", source: "window",
      options: [
        { value: "midnov", label: "11 月中旬，尽快定植", recommended: true },
        { value: "latenov", label: "11 月下旬" },
        { value: "spring", label: "等到明年 3 月" }
      ],
      why: "草莓的阳台参考窗口是 9–10 月，你已经错过。11 月中旬尽早定植，是给根系在越冬前留出恢复时间；越晚温度越低，根越不活动。",
      fail: "拖到 12 月以后，根系基本不生长，苗容易僵住，后面补光也难救。"
    },
    {
      key: "container", title: "选盆与密度", question: "用多大盆、种几株？", source: "protocol",
      options: [
        { value: "small", label: "15cm 小盆，1 株" },
        { value: "medium", label: "20–25cm 深盆，1–2 株", recommended: true },
        { value: "large", label: "30cm 大盆，4–5 株" }
      ],
      why: "草莓根浅但怕积水。20–25cm 深、每盆 1–2 株，排水和通风兼顾；盆太大、株太密，湿度和病害都难控。",
      fail: "小盆很快失水；大盆多株通风差，灰霉和红蜘蛛更容易爆发。"
    },
    {
      key: "soil", title: "土与底肥", question: "用什么土、怎么给肥？", source: "guide",
      options: [
        { value: "mix", label: "园土 + 成熟堆肥，少量", recommended: true },
        { value: "bag", label: "买草莓专用营养土" },
        { value: "chem", label: "普通营养土 + 化肥" }
      ],
      why: "草莓喜 pH 5.5–6.5、疏松排水；成熟堆肥少量作底肥即可。普通土偏碱会黄叶，未腐熟堆肥会烧根。",
      fail: "pH 不对或堆肥未腐熟，根系受损，补再多肥也吸收不了。"
    },
    {
      key: "planting", title: "怎么下种", question: "定植时最关键的动作？", source: "protocol",
      options: [
        { value: "right", label: "根颈与土面平，弓背朝外", recommended: true },
        { value: "deep", label: "把心叶也埋进土里" },
        { value: "shallow", label: "根露在土面上" }
      ],
      why: "草莓的根颈是生长点：埋住心叶会烂，露根会干。弓背朝外，让花序和果实垂到盆外，减少果实接触湿土。",
      fail: "埋心后缓苗期烂心；露根后植株失水，几天就萎蔫。"
    },
    {
      key: "climate", title: "温光水管理", question: "定植后怎么管？", source: "window",
      options: [
        { value: "full", label: "保温 5℃以上 + 补光 12–14h + 控水", recommended: true },
        { value: "warm", label: "只保温，不补光" },
        { value: "none", label: "不额外管理" }
      ],
      why: "低温弱光会让草莓休眠、徒长或花而不实；花期湿度过高又容易灰霉。保温、补光、控水要一起做。",
      fail: "只保温不补光，苗会又细又长；不控水，根和花器先烂。"
    },
    {
      key: "risk", title: "风险与观察", question: "多久检查一次？", source: "guide",
      options: [
        { value: "weekly", label: "每周检查 + 记录", recommended: true },
        { value: "water", label: "只浇水，不特意检查" },
        { value: "late", label: "出问题再处理" }
      ],
      why: "灰霉、红蜘蛛和冻害在低温高湿环境里发展很快。每周看叶背、花器和盆土，早发现才有处理空间。",
      fail: "等到果实发霉或叶片结网，往往已经蔓延，这一茬基本失去收获。"
    }
  ];

  var state = {};
  decisions.forEach(function (card) {
    var rec = card.options.filter(function (option) { return option.recommended; })[0];
    state[card.key] = rec ? rec.value : card.options[0].value;
  });

  var startInput = document.getElementById("plan-start");
  if (startInput && !startInput.value) startInput.value = "2026-11-15";

  function optionLabel(card) {
    var option = card.options.filter(function (item) { return item.value === state[card.key]; })[0];
    return option ? option.label : "";
  }
  function sourceLink(card) {
    var source = sourceMap[card.source] || sourceMap.guide;
    if (!source.href) return source.label;
    return '<a href="' + source.href + '" target="_blank" rel="noopener">' + source.label + "</a>";
  }

  function renderCards() {
    cardsRoot.innerHTML = decisions.map(function (card, index) {
      var options = card.options.map(function (option) {
        return '<button type="button" class="plan-option' + (state[card.key] === option.value ? " is-selected" : "") + '" data-card="' + card.key + '" data-value="' + option.value + '">' + option.label + (option.recommended ? '<span class="plan-rec">推荐</span>' : "") + "</button>";
      }).join("");
      return '<article class="plan-card"><div class="plan-card-head"><span class="plan-num">' + String(index + 1).padStart(2, "0") + '</span><h3>' + card.title + '</h3></div><p class="plan-question">' + card.question + '</p><div class="plan-options">' + options + '</div><div class="plan-notes"><div><strong>为什么</strong><p>' + card.why + '</p></div><div><strong>不这样做会怎样</strong><p class="plan-fail">' + card.fail + '</p></div></div><p class="plan-source">依据：' + sourceLink(card) + "</p></article>";
    }).join("");
  }

  function renderSummary() {
    summaryRoot.innerHTML = '<ul class="plan-sum-list">' + decisions.map(function (card) {
      return "<li><span>" + card.title + "</span><strong>" + optionLabel(card) + "</strong></li>";
    }).join("") + '</ul><div class="plan-risk-note"><strong>高风险组合</strong><p>11 月 + 2–5 小时光照 + 草莓：不在推荐窗口，也不满足 6 小时光照。方案按严格条件执行；不按方法，失败概率很高。</p></div>';
  }

  function renderAll() { renderCards(); renderSummary(); }

  cardsRoot.addEventListener("click", function (event) {
    var button = event.target.closest(".plan-option");
    if (!button) return;
    state[button.dataset.card] = button.dataset.value;
    if (button.dataset.card === "date" && startInput) {
      startInput.value = button.dataset.value === "latenov" ? "2026-11-25" : button.dataset.value === "spring" ? "2027-03-01" : "2026-11-15";
      calMonth = null;
    }
    renderAll();
    if (!result.hidden) renderCalendar();
  });

  function labelOf(key) {
    var card = decisions.filter(function (item) { return item.key === key; })[0];
    return card ? optionLabel(card) : "";
  }

  function dateFor(offset) {
    var base = startInput && startInput.value ? new Date(startInput.value + "T00:00:00") : new Date();
    var date = new Date(base.getFullYear(), base.getMonth(), base.getDate());
    date.setDate(date.getDate() + offset);
    return date;
  }

  function dateText(date) {
    return (date.getMonth() + 1) + " 月 " + date.getDate() + " 日";
  }

  function dateKey(date) {
    return date.getFullYear() + "-" + String(date.getMonth() + 1).padStart(2, "0") + "-" + String(date.getDate()).padStart(2, "0");
  }

  function buildSchedule() {
    var facility = labelOf("facility");
    var container = labelOf("container");
    var schedule = [
      { offset: 0, title: "定植", detail: "根颈与土面平、弓背朝外；用 " + container + "；浇透定根水；放在" + facility + "，补光 12–14 小时。" },
      { offset: 21, title: "薄肥一次", detail: "成熟堆肥浸出液或少量有机肥；摘掉老叶，保持通风。" },
      { offset: 42, title: "开花前检查", detail: "看花芽和叶背红蜘蛛；准备授粉工具，继续补光。" },
      { offset: 49, title: "开花期授粉", detail: "上午轻摇花序或用毛笔授粉；控水、通风，避免花器长期潮湿。" },
      { offset: 56, title: "果实期防霉", detail: "垫果、摘除病果、降低湿度；分批采收。" },
      { offset: 70, title: "本茬复盘", detail: "记录产量、糖度口感、病害和失败点，决定下一茬是否继续。" }
    ];
    for (var week = 1; week <= 9; week += 1) {
      schedule.push({ offset: week * 7, title: "每周检查", detail: "看叶背、花器、盆土和温度；发现灰霉/红蜘蛛/冻害及时处理并记录。" });
    }
    return schedule.sort(function (a, b) { return a.offset - b.offset; });
  }

  function planHtml() {
    var rows = decisions.map(function (card) {
      return "<tr><th>" + card.title + "</th><td>" + optionLabel(card) + "</td><td>" + sourceLink(card) + "</td></tr>";
    }).join("");
    return '<div class="plan-result-grid"><div><h3>执行方案</h3><div class="table-scroll"><table><thead><tr><th>环节</th><th>你的选择</th><th>依据</th></tr></thead><tbody>' + rows + '</tbody></table></div><h3>任务节奏</h3><p class="meta">日历会按你填的定植日期排好；上面是执行选择，具体日期见上方日历和下方「接下来」。 </p></div>' +
      '<aside><h3>失败信号</h3><ul class="plan-signals"><li>夜间低于 5℃：加保温，别放窗边冷风口。</li><li>叶背有细网/红点：红蜘蛛，隔离并处理。</li><li>果实长灰霉：立即摘除病果，降湿通风。</li><li>叶片发黄但盆土湿：根出了问题，先控水查排水。</li><li>苗又细又长：光不够，补光或换位置。</li></ul><h3>这套方案不保证成功</h3><p class="meta">它保证的是：每个选择都有依据，失败也有信号可查。正式版会把这份方案保存为地块的一茬，按周提醒记录，并把结果回流到知识库。</p></aside></div>';
  }

  var calMonth = null;
  var lastSchedule = [];

  function renderCalendar() {
    var calendar = document.getElementById("plan-calendar");
    if (!calendar) return;
    lastSchedule = buildSchedule();
    if (!calMonth) {
      var first = dateFor(0);
      calMonth = new Date(first.getFullYear(), first.getMonth(), 1);
    }
    var tasksByDay = {};
    lastSchedule.forEach(function (task) {
      var key = dateKey(dateFor(task.offset));
      (tasksByDay[key] = tasksByDay[key] || []).push(task);
    });
    var year = calMonth.getFullYear();
    var month = calMonth.getMonth();
    var daysInMonth = new Date(year, month + 1, 0).getDate();
    var offset = (new Date(year, month, 1).getDay() + 6) % 7;
    var cells = "";
    for (var blank = 0; blank < offset; blank += 1) cells += '<span class="cal-blank"></span>';
    for (var day = 1; day <= daysInMonth; day += 1) {
      var key = year + "-" + String(month + 1).padStart(2, "0") + "-" + String(day).padStart(2, "0");
      var tasks = tasksByDay[key] || [];
      cells += '<span class="cal-day' + (tasks.length ? " has-task" : "") + '" title="' + tasks.map(function (task) { return task.title; }).join("、") + '"><span>' + day + "</span>" + (tasks.length ? "<em></em>" : "") + "</span>";
    }
    var monthTasks = lastSchedule.filter(function (task) {
      var date = dateFor(task.offset);
      return date.getFullYear() === year && date.getMonth() === month;
    });
    var taskList = monthTasks.length ? monthTasks.map(function (task) {
      return "<li><strong>" + dateText(dateFor(task.offset)) + "</strong><span>" + task.title + "</span></li>";
    }).join("") : '<li class="cal-empty">这个月没有任务，用箭头看前后月份。</li>';
    calendar.innerHTML = '<div class="cal-head"><button type="button" class="outline" id="cal-prev">←</button><strong>' + year + " 年 " + (month + 1) + ' 月</strong><button type="button" class="outline" id="cal-next">→</button></div><div class="cal-week"><span>一</span><span>二</span><span>三</span><span>四</span><span>五</span><span>六</span><span>日</span></div><div class="cal-grid">' + cells + '</div><ul class="cal-month-list">' + taskList + "</ul>";
    document.getElementById("cal-prev").addEventListener("click", function () { calMonth = new Date(year, month - 1, 1); renderCalendar(); });
    document.getElementById("cal-next").addEventListener("click", function () { calMonth = new Date(year, month + 1, 1); renderCalendar(); });
    renderUpcoming();
  }

  function renderUpcoming() {
    var upcoming = document.getElementById("plan-upcoming");
    if (!upcoming) return;
    var next = lastSchedule.slice(0, 6).map(function (task, index) {
      return '<li><strong>' + dateText(dateFor(task.offset)) + '</strong><div><span>' + task.title + '</span><p>' + task.detail + '</p><div class="plan-task-actions"><button type="button" class="mini" data-record-index="' + index + '">记录</button><button type="button" class="mini" data-share-index="' + index + '">发到社区</button><button type="button" class="mini" data-help-index="' + index + '">病虫害求助</button></div></div></li>';
    }).join("");
    upcoming.innerHTML = '<h3>接下来</h3><ol class="plan-upcoming">' + next + "</ol>";
  }

  function icsEscape(text) {
    return String(text).replace(/\\/g, "\\\\").replace(/;/g, "\;").replace(/,/g, "\,").replace(/\n/g, "\\n");
  }

  function icsDate(date) {
    return date.getFullYear() + String(date.getMonth() + 1).padStart(2, "0") + String(date.getDate()).padStart(2, "0");
  }

  function downloadICS() {
    var schedule = lastSchedule.length ? lastSchedule : buildSchedule();
    var lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//OpenGrow//Plan Demo//CN", "CALSCALE:GREGORIAN"];
    schedule.forEach(function (task, index) {
      var date = dateFor(task.offset);
      var day = icsDate(date);
      lines.push("BEGIN:VEVENT", "UID:plan-demo-" + index + "@opengrow.local", "DTSTAMP:20261129T000000Z", "DTSTART:" + day + "T080000", "DTEND:" + day + "T090000", "SUMMARY:" + icsEscape("草莓：" + task.title), "DESCRIPTION:" + icsEscape(task.detail), "BEGIN:VALARM", "TRIGGER:-P1D", "ACTION:DISPLAY", "DESCRIPTION:" + icsEscape(task.title), "END:VALARM", "BEGIN:VALARM", "TRIGGER:-PT0M", "ACTION:DISPLAY", "DESCRIPTION:" + icsEscape(task.title), "END:VALARM", "END:VEVENT");
    });
    lines.push("END:VCALENDAR");
    var blob = new Blob([lines.join("\r\n")], { type: "text/calendar;charset=utf-8" });
    var link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = "南京草莓-本茬计划.ics";
    link.click();
    setTimeout(function () { URL.revokeObjectURL(link.href); }, 1000);
  }

  function generate() {
    document.getElementById("plan-result-body").innerHTML = planHtml();
    calMonth = null;
    result.hidden = false;
    renderCalendar();
    result.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  document.getElementById("plan-generate").addEventListener("click", generate);
  document.getElementById("plan-print").addEventListener("click", function () { window.print(); });
  document.getElementById("plan-download").addEventListener("click", downloadICS);
  document.getElementById("plan-download-2").addEventListener("click", downloadICS);
  if (startInput) startInput.addEventListener("change", function () { if (!result.hidden) { calMonth = null; renderCalendar(); } });
  document.getElementById("plan-reset").addEventListener("click", function () {
    result.hidden = true;
    decisions.forEach(function (card) {
      var rec = card.options.filter(function (option) { return option.recommended; })[0];
      state[card.key] = rec ? rec.value : card.options[0].value;
    });
    renderAll();
  });
  document.getElementById("plan-save").addEventListener("click", function () {
    try { localStorage.setItem("opengrow-plan-demo", JSON.stringify({ start: startInput.value, state: state })); } catch (error) {}
    window.alert("演示版：暂不写数据库，已保存到本机浏览器。正式版会把这份方案保存到「我的地块」中的这一茬，并生成按周任务与记录。");
  });


  // —— 定植画面演示 ——
  var sowingStage = document.getElementById("sowing-stage");
  var sowingStatus = document.getElementById("sowing-status");
  var sowingCaption = document.getElementById("sowing-caption");
  var sowingPlay = document.getElementById("sowing-play");
  var sowingCaptions = [
    "装土到七分满；盆底必须有排水孔，陶粒只能辅助，不能替代排水孔。",
    "在中间挖一个能放下根坨的穴，别太深。",
    "放苗，根颈与土面齐平，弓背朝外，轻压周围土。",
    "浇透定根水，直到盆底有水流出；之后见干见湿。"
  ];
  var sowingIndex = 1;
  var sowingTimer = null;
  function setSowingStep(step) {
    sowingIndex = Math.min(4, Math.max(1, step));
    if (sowingStage) sowingStage.dataset.step = String(sowingIndex);
    if (sowingStatus) sowingStatus.textContent = sowingIndex + " / 4";
    if (sowingCaption) sowingCaption.textContent = sowingCaptions[sowingIndex - 1];
    Array.prototype.forEach.call(document.querySelectorAll(".sowing-step"), function (button) {
      button.classList.toggle("is-active", Number(button.dataset.step) === sowingIndex);
    });
  }
  function stopSowing() {
    if (sowingTimer) { window.clearInterval(sowingTimer); sowingTimer = null; }
    if (sowingPlay) sowingPlay.textContent = "播放演示";
  }
  function playSowing() {
    stopSowing();
    setSowingStep(1);
    sowingPlay.textContent = "暂停";
    sowingTimer = window.setInterval(function () {
      if (sowingIndex >= 4) { stopSowing(); return; }
      setSowingStep(sowingIndex + 1);
    }, 1800);
  }
  if (sowingPlay) {
    sowingPlay.addEventListener("click", function () {
      if (sowingTimer) stopSowing(); else playSowing();
    });
    Array.prototype.forEach.call(document.querySelectorAll(".sowing-step"), function (button) {
      button.addEventListener("click", function () { stopSowing(); setSowingStep(Number(button.dataset.step)); });
    });
    setSowingStep(1);
  }

  // —— 社区互动演示（不写数据库） ——
  var communityState = { posts: [], helps: [] };
  try {
    var savedCommunity = JSON.parse(localStorage.getItem("opengrow-community-demo") || "null");
    if (savedCommunity && Array.isArray(savedCommunity.posts)) communityState = savedCommunity;
  } catch (error) { communityState = { posts: [], helps: [] }; }
  var communityTab = "feed";
  var communityList = document.getElementById("community-list");
  var communityModal = document.getElementById("community-modal");
  var upcomingRoot = document.getElementById("plan-upcoming");

  function saveCommunity() {
    try { localStorage.setItem("opengrow-community-demo", JSON.stringify(communityState)); } catch (error) {}
  }
  function nowText() {
    var date = new Date();
    return (date.getMonth() + 1) + " 月 " + date.getDate() + " 日 " + String(date.getHours()).padStart(2, "0") + ":" + String(date.getMinutes()).padStart(2, "0");
  }
  function switchCommunityTab(tab) {
    communityTab = tab;
    Array.prototype.forEach.call(document.querySelectorAll(".community-tabs button"), function (button) {
      button.classList.toggle("is-active", button.dataset.tab === tab);
    });
    renderCommunity();
  }
  function renderCommunity() {
    if (!communityList) return;
    document.getElementById("feed-count").textContent = communityState.posts.length;
    document.getElementById("help-count").textContent = communityState.helps.length;
    if (communityTab === "feed") {
      if (!communityState.posts.length) {
        communityList.innerHTML = '<div class="community-empty"><p>还没有动态。生成计划后，从「接下来」点「发到社区」，或点右下角按钮发一条。</p></div>';
        return;
      }
      communityList.innerHTML = communityState.posts.slice().reverse().map(function (post) {
        if (post.type === "收获炫耀") {
          return '<article class="community-card showoff"><div class="showoff-badge">收获炫耀</div><div class="community-meta"><span class="community-avatar">我</span><div><strong>我的本茬</strong><p>南京 · 草莓 · ' + post.created + '</p></div></div><h3>我种出了 ' + post.quantity + " " + post.unit + ' 草莓！</h3><p class="showoff-meta">' + (post.variety ? post.variety + " · " : "") + '定植约 ' + post.days + ' 天 · ' + (post.taste || "口感待记录") + '</p><p class="community-text">' + post.text + '</p>' + (post.photo ? '<p class="community-photo">附件：' + post.photo + '（演示，未上传）</p>' : "") + '<div class="community-actions"><button type="button" class="mini" data-like="' + post.id + '">有用 · ' + post.likes + '</button><span>收获炫耀 · 演示</span></div></article>';
        }
        return '<article class="community-card"><div class="community-meta"><span class="community-avatar">我</span><div><strong>我的本茬</strong><p>南京 · 草莓 · ' + post.created + '</p></div><span class="community-pill">' + post.type + '</span></div><p class="community-text">' + post.text + '</p>' + (post.photo ? '<p class="community-photo">附件：' + post.photo + '（演示，未上传）</p>' : "") + '<div class="community-actions"><button type="button" class="mini" data-like="' + post.id + '">有用 · ' + post.likes + '</button><span>演示动态</span></div></article>';
      }).join("");
    } else {
      if (!communityState.helps.length) {
        communityList.innerHTML = '<div class="community-empty"><p>还没有求助。点「发起病虫害求助」，选问题类型、写两句，社区里会有人回复。</p></div>';
        return;
      }
      communityList.innerHTML = communityState.helps.slice().reverse().map(function (help) {
        var replies = help.replies.map(function (reply) { return '<div class="community-reply"><strong>' + reply.author + '</strong><p>' + reply.text + '</p></div>'; }).join("");
        return '<article class="community-card"><div class="community-meta"><span class="community-avatar">我</span><div><strong>我的本茬</strong><p>南京 · 草莓 · ' + help.created + '</p></div><span class="community-pill ' + (help.status === "resolved" ? "ok" : "warn") + '">' + (help.status === "resolved" ? "已解决" : "求助中") + '</span></div><p class="community-text"><strong>' + help.problem + '</strong><br>' + help.text + '</p>' + (help.photo ? '<p class="community-photo">附件：' + help.photo + '（演示，未上传）</p>' : "") + '<div class="community-actions">' + (help.status === "resolved" ? "" : '<button type="button" class="mini" data-help-reply="' + help.id + '">模拟一条社区回复</button><button type="button" class="mini" data-help-resolve="' + help.id + '">标记已解决</button>') + '<span>' + help.replies.length + ' 条回复</span></div>' + (replies ? '<div class="community-replies">' + replies + '</div>' : "") + '</article>';
      }).join("");
    }
  }
  function closeCommunityModal() { if (communityModal) { communityModal.hidden = true; communityModal.innerHTML = ""; } }
  function openCommunityModal(mode, task) {
    if (!communityModal) return;
    var context = task ? "任务：" + task.title + "（" + dateText(dateFor(task.offset)) + "）" : "南京 · 草莓 · 11 月";
    if (mode === "share") {
      communityModal.innerHTML = '<div class="community-modal-card"><div class="community-modal-head"><h3>发到社区</h3><button type="button" class="mini" data-close-modal>关闭</button></div><p class="meta">' + context + ' · 演示，不写数据库</p><form id="community-form"><label>类型<select name="type"><option>定植</option><option>检查</option><option>其他</option></select></label><label>说点什么<textarea name="text" rows="4" required>' + (task ? "今天完成了「" + task.title + "」：" + task.detail : "") + '</textarea></label><label>照片（演示，不上传）<input type="file" name="photo" accept="image/*"></label><button class="button">发布到社区</button></form></div>';
    } else {
      communityModal.innerHTML = '<div class="community-modal-card"><div class="community-modal-head"><h3>发起病虫害求助</h3><button type="button" class="mini" data-close-modal>关闭</button></div><p class="meta">' + context + ' · 演示，不写数据库</p><form id="community-form"><label>问题类型<select name="problem"><option>叶片斑点/霉层</option><option>虫体/虫卵</option><option>叶片萎蔫</option><option>果实腐烂</option><option>环境/温度光照</option><option>其他</option></select></label><label>描述你看到的情况<textarea name="text" rows="4" required>' + (task ? "在「" + task.title + "」时发现的：" : "我观察到：") + '</textarea></label><label>照片（演示，不上传）<input type="file" name="photo" accept="image/*"></label><button class="button">发布求助</button></form></div>';
    }
    communityModal.hidden = false;
    communityModal.querySelector("[data-close-modal]").addEventListener("click", closeCommunityModal);
    communityModal.querySelector("#community-form").addEventListener("submit", function (event) {
      event.preventDefault();
      var form = event.target;
      var text = form.elements.text.value.trim();
      var photoInput = form.elements.photo;
      var photo = photoInput && photoInput.files.length ? photoInput.files[0].name : "";
      if (!text) return;
      if (mode === "share") {
        communityState.posts.push({ id: "post-" + Date.now(), type: form.elements.type.value, text: text, photo: photo, created: nowText(), likes: 0 });
        switchCommunityTab("feed");
      } else {
        communityState.helps.push({ id: "help-" + Date.now(), problem: form.elements.problem.value, text: text, photo: photo, created: nowText(), status: "open", replies: [] });
        switchCommunityTab("help");
      }
      saveCommunity();
      closeCommunityModal();
    });
  }
  if (communityList) {
    Array.prototype.forEach.call(document.querySelectorAll(".community-tabs button"), function (button) {
      button.addEventListener("click", function () { switchCommunityTab(button.dataset.tab); });
    });
    document.getElementById("community-share").addEventListener("click", function () { openCommunityModal("share", null); });
    document.getElementById("community-help").addEventListener("click", function () { openCommunityModal("help", null); });
    communityList.addEventListener("click", function (event) {
      var like = event.target.closest("[data-like]");
      if (like) {
        var post = communityState.posts.filter(function (item) { return item.id === like.dataset.like; })[0];
        if (post) { post.likes += 1; saveCommunity(); renderCommunity(); }
      }
      var reply = event.target.closest("[data-help-reply]");
      if (reply) {
        var help = communityState.helps.filter(function (item) { return item.id === reply.dataset.helpReply; })[0];
        if (help) {
          help.replies.push({ author: "社区志愿者", text: "先拍清楚叶背和病斑边缘；如果是虫，先用湿布擦掉并隔离这盆。注意通风，别急着施肥。" });
          help.status = "open";
          saveCommunity(); renderCommunity();
        }
      }
      var resolve = event.target.closest("[data-help-resolve]");
      if (resolve) {
        var item = communityState.helps.filter(function (entry) { return entry.id === resolve.dataset.helpResolve; })[0];
        if (item) { item.status = "resolved"; saveCommunity(); renderCommunity(); }
      }
    });
    if (upcomingRoot) {
      upcomingRoot.addEventListener("click", function (event) {
        var record = event.target.closest("[data-record-index]");
        if (record) { openRecordModal(lastSchedule[Number(record.dataset.recordIndex)]); return; }
        var share = event.target.closest("[data-share-index]");
        if (share) { openCommunityModal("share", lastSchedule[Number(share.dataset.shareIndex)]); return; }
        var help = event.target.closest("[data-help-index]");
        if (help) { openCommunityModal("help", lastSchedule[Number(help.dataset.helpIndex)]); }
      });
    }
    renderCommunity();
  }


  // —— 全过程记录与收获炫耀（演示，不写数据库） ——
  var growthState = [];
  try {
    var savedGrowth = JSON.parse(localStorage.getItem("opengrow-growth-demo") || "null");
    if (Array.isArray(savedGrowth)) growthState = savedGrowth;
  } catch (error) { growthState = []; }
  var growthTimeline = document.getElementById("growth-timeline");

  function saveGrowth() {
    try { localStorage.setItem("opengrow-growth-demo", JSON.stringify(growthState)); } catch (error) {}
  }
  function growthDate(task) {
    if (task) { var date = dateFor(task.offset); return date.getFullYear() + "-" + String(date.getMonth() + 1).padStart(2, "0") + "-" + String(date.getDate()).padStart(2, "0"); }
    var today = new Date();
    return today.getFullYear() + "-" + String(today.getMonth() + 1).padStart(2, "0") + "-" + String(today.getDate()).padStart(2, "0");
  }
  function growthTypeFor(task) {
    if (!task) return "检查";
    if (task.title.indexOf("定植") >= 0) return "定植";
    if (task.title.indexOf("肥") >= 0) return "施肥";
    if (task.title.indexOf("授粉") >= 0) return "授粉";
    if (task.title.indexOf("采收") >= 0 || task.title.indexOf("果实") >= 0) return "收获";
    return "检查";
  }
  function renderGrowth() {
    if (!growthTimeline) return;
    if (!growthState.length) {
      growthTimeline.innerHTML = '<div class="growth-empty"><p>还没有记录。从「接下来」的任务点「记录」，或点右上角「记录此刻」，把定植、检查、浇水、施肥、病虫、收获都留下来。</p></div>';
      return;
    }
    growthTimeline.innerHTML = growthState.slice().reverse().map(function (record) {
      return '<article class="growth-item"><div class="growth-date">' + record.date + '</div><div class="growth-body"><div class="growth-meta"><span class="growth-type">' + record.type + '</span><strong>' + (record.task || "本茬记录") + '</strong></div><p>' + record.text + '</p>' + (record.photo ? '<p class="community-photo">附件：' + record.photo + '（演示，未上传）</p>' : "") + '<div class="community-actions"><button type="button" class="mini" data-growth-share="' + record.id + '">发到社区</button>' + (record.type === "收获" || record.type === "收获炫耀" ? '<button type="button" class="mini" data-growth-showoff="' + record.id + '">炫耀收获</button>' : "") + '</div></div></article>';
    }).join("");
  }
  function openRecordModal(task) {
    if (!communityModal) return;
    var context = task ? "任务：" + task.title + "（" + dateText(dateFor(task.offset)) + "）" : "本茬记录";
    communityModal.innerHTML = '<div class="community-modal-card"><div class="community-modal-head"><h3>记录这一刻</h3><button type="button" class="mini" data-close-modal>关闭</button></div><p class="meta">' + context + ' · 演示，不写数据库</p><form id="growth-form"><label>类型<select name="type"><option ' + (growthTypeFor(task) === "定植" ? "selected" : "") + '>定植</option><option ' + (growthTypeFor(task) === "检查" ? "selected" : "") + '>检查</option><option>浇水</option><option ' + (growthTypeFor(task) === "施肥" ? "selected" : "") + '>施肥</option><option>病虫</option><option>授粉</option><option ' + (growthTypeFor(task) === "收获" ? "selected" : "") + '>收获</option><option>其他</option></select></label><label>日期<input type="date" name="date" value="' + growthDate(task) + '"></label><label>记录<textarea name="text" rows="4" required>' + (task ? "完成「" + task.title + "」：" + task.detail : "我观察到：") + '</textarea></label><label>照片（演示，不上传）<input type="file" name="photo" accept="image/*"></label><button class="button">保存记录</button></form></div>';
    communityModal.hidden = false;
    communityModal.querySelector("[data-close-modal]").addEventListener("click", closeCommunityModal);
    communityModal.querySelector("#growth-form").addEventListener("submit", function (event) {
      event.preventDefault();
      var form = event.target;
      var text = form.elements.text.value.trim();
      if (!text) return;
      var photo = form.elements.photo.files.length ? form.elements.photo.files[0].name : "";
      var record = { id: "growth-" + Date.now(), date: form.elements.date.value, type: form.elements.type.value, task: task ? task.title : "本茬记录", text: text, photo: photo };
      growthState.push(record);
      saveGrowth();
      renderGrowth();
      closeCommunityModal();
      if (record.type === "收获" && window.confirm("记下了收获。要不要去社区炫耀一下？")) openShowoffModal(record);
    });
  }
  function openShowoffModal(record) {
    if (!communityModal) return;
    communityModal.innerHTML = '<div class="community-modal-card"><div class="community-modal-head"><h3>炫耀我的收获</h3><button type="button" class="mini" data-close-modal>关闭</button></div><p class="meta">演示，不写数据库 · 填多少都行，重点是你种出来了</p><form id="showoff-form"><label>种出了什么<input name="crop" value="草莓" required></label><label>品种（可不填）<input name="variety" value="红颜"></label><div class="showoff-row"><label>数量<input name="quantity" type="number" min="0" step="0.1" value="1" required></label><label>单位<select name="unit"><option>斤</option><option>克</option><option>颗</option><option>盒</option></select></label><label>种了多少天<input name="days" type="number" min="1" value="70"></label></div><label>口感 / 亮点<input name="taste" placeholder="例如：比买的甜，第一批 6 颗"></label><label>想说的话<textarea name="text" rows="3" required>' + (record ? "这一茬从 " + record.date + " 开始记录，终于收成了。" : "第一次在阳台种出来，留个纪念。") + '</textarea></label><label>照片（演示，不上传）<input type="file" name="photo" accept="image/*"></label><button class="button">发布炫耀</button></form></div>';
    communityModal.hidden = false;
    communityModal.querySelector("[data-close-modal]").addEventListener("click", closeCommunityModal);
    communityModal.querySelector("#showoff-form").addEventListener("submit", function (event) {
      event.preventDefault();
      var form = event.target;
      var post = { id: "showoff-" + Date.now(), type: "收获炫耀", crop: form.elements.crop.value, variety: form.elements.variety.value, quantity: form.elements.quantity.value, unit: form.elements.unit.value, days: form.elements.days.value, taste: form.elements.taste.value, text: form.elements.text.value, photo: form.elements.photo.files.length ? form.elements.photo.files[0].name : "", created: nowText(), likes: 0 };
      communityState.posts.push(post);
      saveCommunity();
      closeCommunityModal();
      switchCommunityTab("feed");
      document.getElementById("community-demo").scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }
  if (growthTimeline) {
    document.getElementById("growth-add").addEventListener("click", function () { openRecordModal(null); });
    growthTimeline.addEventListener("click", function (event) {
      var share = event.target.closest("[data-growth-share]");
      if (share) {
        var record = growthState.filter(function (item) { return item.id === share.dataset.growthShare; })[0];
        if (record) {
          communityState.posts.push({ id: "post-" + Date.now(), type: record.type, text: record.date + " · " + record.text, photo: record.photo, created: nowText(), likes: 0 });
          saveCommunity(); switchCommunityTab("feed"); document.getElementById("community-demo").scrollIntoView({ behavior: "smooth", block: "start" });
        }
        return;
      }
      var showoff = event.target.closest("[data-growth-showoff]");
      if (showoff) {
        var item = growthState.filter(function (entry) { return entry.id === showoff.dataset.growthShowoff; })[0];
        if (item) openShowoffModal(item);
      }
    });
    document.getElementById("community-showoff").addEventListener("click", function () { openShowoffModal(growthState[growthState.length - 1] || null); });
    renderGrowth();
  }


  // —— 元素需求与堆肥加料（演示，不写数据库） ——
  var nutrientProfile = [
    { key: "n", sym: "N", name: "氮", role: "叶片与长势", symptom: "老叶发黄、植株矮小", sources: "豆粕、成熟粪肥、堆肥" },
    { key: "p", sym: "P", name: "磷", role: "根系、花芽、能量", symptom: "叶背发紫、根弱、开花少", sources: "鸟粪、骨粉、过磷酸钙" },
    { key: "k", sym: "K", name: "钾", role: "果实糖度、抗逆", symptom: "老叶边缘黄褐、果小", sources: "草木灰、硫酸钾、香蕉皮堆肥" },
    { key: "ca", sym: "Ca", name: "钙", role: "新叶、果皮、细胞壁", symptom: "新叶焦边、果软/脐腐", sources: "蛋壳粉、石灰石粉、石膏" },
    { key: "mg", sym: "Mg", name: "镁", role: "叶绿素、光合作用", symptom: "老叶脉间黄、叶脉仍绿", sources: "白云石粉、泻盐" },
    { key: "b", sym: "B", name: "硼", role: "花器、授粉、细胞分裂", symptom: "生长点畸形、花而不实", sources: "硼砂（极少量）" }
  ];
  var deficiencyAdvice = {
    ca: { title: "新叶焦边 / 果软：更像缺钙", body: "不用等测土：先看新叶边缘是否焦枯、果实是否发软。蛋壳主要成分是碳酸钙，洗净 → 晒干或烤脆 → 磨粉，拌进堆肥或定植土；它起效慢，适合做基肥，不能救急。如果最近刚大量用过石灰/草木灰，先别再补钙。参考量：每 100L 堆肥加 0.5–1kg 蛋壳粉；20–25cm 盆定植土拌 5–10g。一次只加一种，观察 7–10 天。", note: "果实期缺钙常和水分忽干忽湿、钾过多有关，不是只补钙就能解决。", record: "堆肥加蛋壳粉 0.5–1kg / 100L；盆土 5–10g" },
    p: { title: "叶背发紫 / 根弱：更像缺磷", body: "不用先测土：看老叶背面是否发紫、根系是否弱。鸟粪磷高但氮也高，未腐熟容易烧根；骨粉释放更慢。两者都少量拌入堆肥或与土混匀，不要直接接触根系。参考量：每 100L 堆肥 0.2–0.5kg；盆土 3–5g。来源要合规，一次只加一种。", note: "磷在低温下吸收慢，南京 11 月根系弱时，先保温再谈补磷。", record: "堆肥加鸟粪/骨粉 0.2–0.5kg / 100L；盆土 3–5g" },
    k: { title: "老叶边缘黄褐：更像缺钾", body: "不用先测土：看老叶边缘是否先黄后褐。草木灰含钾和钙，碱性明显；如果最近刚加过石灰/草木灰，先停，不要重复补。参考量：每 100L 堆肥 0.2–0.5kg；盆土少量。更稳的是硫酸钾，但按标签，不凭感觉加。", note: "草莓果实期需钾上升，但钾过多会拮抗钙镁，别只追钾。", record: "堆肥加草木灰 0.2–0.5kg / 100L（近期加过石灰则停）" },
    mg: { title: "老叶脉间黄、叶脉仍绿：更像缺镁", body: "不用先测土：看老叶是否“叶脉绿、脉间黄”。白云石粉含钙镁，会抬高 pH；如果土已经偏碱或刚加过石灰，不要用。参考量：每 100L 堆肥 0.2–0.5kg。紧急可低浓度泻盐叶面喷，按标签。", note: "草莓 pH 5.5–6.5，别把调酸和补镁混为一谈；一次只改一个变量。", record: "堆肥加白云石粉 0.2–0.5kg / 100L" },
    b: { title: "生长点畸形：先别自己加硼", body: "家庭观察很难确认缺硼。硼的需求量极小，过量毒害比缺硼更常见。不要凭感觉加硼砂；先排查低温、弱光、授粉不良和水分问题，再考虑合规微量元素叶面肥，按标签浓度。", note: "花而不实也可能由低温、弱光、授粉不良造成，不一定是缺硼。", record: "不自行加硼砂；先排查环境，按标签用微量元素肥" },
    unknown: { title: "看不出来：先观察，不要急着加料", body: "不用先测土。按顺序看：老叶还是新叶、叶脉是否还绿、盆土干湿、最近有没有低温/换盆/施肥。先只改一个变量（比如控水或通风），拍照记录 7–10 天；症状继续扩展，再考虑少量加一种材料。", note: "叶子发黄可能是缺氮、缺镁、积水、根腐或低温，单看叶子容易误判。", record: "观察记录：拍照+日期，先不改肥" }
  };
  var nutrientRows = document.getElementById("nutrient-rows");
  if (nutrientRows) {
    nutrientRows.innerHTML = nutrientProfile.map(function (item) {
      return "<tr><td><strong>" + item.name + "（" + item.sym + "）</strong></td><td>" + item.role + "</td><td>" + item.symptom + "</td><td>" + item.sources + "</td></tr>";
    }).join("");
    var adviceBox = document.getElementById("nutrient-advice");
    function renderNutrientAdvice(key) {
      var advice = deficiencyAdvice[key] || deficiencyAdvice.unknown;
      adviceBox.innerHTML = '<h3>' + advice.title + '</h3><p>' + advice.body + '</p><p class="nutrient-note">' + advice.note + '</p><div class="nutrient-actions"><button type="button" class="mini" id="nutrient-record">记进本茬</button><span>不用检测；一次只加一种，观察 7–10 天。</span></div>';
      document.getElementById("nutrient-record").addEventListener("click", function () {
        openRecordModal({ title: "土肥加料", detail: advice.record, offset: 0 });
      });
    }
    Array.prototype.forEach.call(document.querySelectorAll(".nutrient-choices button"), function (button) {
      button.addEventListener("click", function () {
        Array.prototype.forEach.call(document.querySelectorAll(".nutrient-choices button"), function (item) { item.classList.remove("is-active"); });
        button.classList.add("is-active");
        renderNutrientAdvice(button.dataset.def);
      });
    });
    renderNutrientAdvice("unknown");
  }


  // —— 目标处方：更甜 / 黄叶（演示） ——
  var goalBox = document.getElementById("nutrient-goal-advice");
  if (goalBox) {
    var yellowDetails = {
      n: { label: "老叶整体黄、植株矮", text: "更像缺氮。堆体里加豆粕、绿料或成熟粪肥；后续追肥用成熟堆肥覆盖盆面 1–2cm，或堆肥浸出液 1:10 稀释，少量多次。不要一次猛加。" },
      mg: { label: "老叶脉间黄、叶脉仍绿", text: "更像缺镁。堆体里加白云石粉 0.2–0.5kg/100L；如果土已经偏碱或刚加过石灰，不要用。紧急可低浓度泻盐叶面喷，按标签。不要和大量钾同时加。" },
      k: { label: "老叶边缘黄褐", text: "更像缺钾。堆体里加草木灰 0.2–0.5kg/100L，但最近刚加过石灰/草木灰就先停；喜酸作物不要用。也可按标签用硫酸钾。果实期别只追钾，注意钙镁平衡。" },
      ca: { label: "新叶焦边", text: "更像缺钙。蛋壳粉很慢，先查水分是否忽干忽湿、钾是否过量；堆体加蛋壳粉 0.5–1kg/100L，盆土 5–10g。最近刚加过石灰/草木灰就先别再补。" },
      wet: { label: "盆土长期湿、根发黑", text: "这不是缺肥，先别加料：停水、查排水、看根。根腐时施肥会加重；处理完再谈补肥。" }
    };
    function renderGoalAdvice(goal) {
      if (goal === "sweet") {
        goalBox.innerHTML = '<h3>想更甜：先控水增光，钾只是助攻</h3><p>甜度主要由品种、光照、昼夜温差、成熟度和水分决定。堆肥本身很难直接“增甜”；只有在缺钾时补钾才有意义。堆体里可少量加草木灰 0.2–0.5kg/100L，或香蕉皮/海藻类高钾材料；如果最近刚加过石灰/草木灰就先停。不要加糖、糖蜜，招虫且易发酵。</p><p>后续追肥：成熟堆肥在盆面覆盖 1–2cm，避开根颈；果实转色期适当控水，完熟再采。氮过多会徒长、果实水分多、甜度下降。</p><div class="nutrient-actions"><button type="button" class="mini" id="goal-record">记进本茬</button><span>先看品种和光照，别只靠加料。</span></div>';
        document.getElementById("goal-record").addEventListener("click", function () { openRecordModal({ title: "土肥目标：更甜", detail: "控水增光；堆体少量草木灰 0.2–0.5kg/100L（近期加过石灰则停），不用糖蜜", offset: 0 }); });
      } else {
        var buttons = Object.keys(yellowDetails).map(function (key) { return '<button type="button" class="mini" data-yellow="' + key + '">' + yellowDetails[key].label + '</button>'; }).join("");
        goalBox.innerHTML = '<h3>黄叶先分位置，不要直接往堆体加肥</h3><p>老叶、新叶、盆土湿不湿，对应完全不同的处理。先选最像的一种：</p><div class="nutrient-actions">' + buttons + '</div><div id="yellow-detail" class="nutrient-note">选一个症状，再给堆肥加料建议。</div>';
        Array.prototype.forEach.call(goalBox.querySelectorAll("[data-yellow]"), function (button) {
          button.addEventListener("click", function () {
            var item = yellowDetails[button.dataset.yellow];
            document.getElementById("yellow-detail").innerHTML = '<strong>' + item.label + '</strong><br>' + item.text;
            var old = document.getElementById("goal-record"); if (old) old.remove();
            var recordButton = document.createElement("button");
            recordButton.type = "button"; recordButton.className = "mini"; recordButton.id = "goal-record"; recordButton.textContent = "记进本茬";
            recordButton.addEventListener("click", function () { openRecordModal({ title: "黄叶诊断：" + item.label, detail: item.text, offset: 0 }); });
            document.getElementById("yellow-detail").appendChild(document.createElement("br"));
            document.getElementById("yellow-detail").appendChild(recordButton);
          });
        });
      }
    }
    Array.prototype.forEach.call(document.querySelectorAll(".nutrient-goals button"), function (button) {
      button.addEventListener("click", function () {
        Array.prototype.forEach.call(document.querySelectorAll(".nutrient-goals button"), function (item) { item.classList.remove("is-active"); });
        button.classList.add("is-active");
        renderGoalAdvice(button.dataset.goal);
      });
    });
    document.querySelector(".nutrient-goals button[data-goal='sweet']").click();
  }

  renderAll();
})();
