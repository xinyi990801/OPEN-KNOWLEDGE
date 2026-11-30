(function () {
  "use strict";
  var tasks = [];
  try { tasks = JSON.parse(document.getElementById("plan-all-tasks").textContent); } catch (e) { tasks = []; }
  var startInput = document.getElementById("plan-all-start");
  var generate = document.getElementById("plan-all-generate");
  var generate2 = document.getElementById("plan-all-generate-2");
  var result = document.getElementById("plan-all-result");
  var choiceList = document.getElementById("plan-choice-list");
  if (!startInput || !generate || !result) return;

  function choice(name) {
    var input = document.querySelector('input[name="' + name + '"]:checked');
    if (!input) return null;
    var label = input.closest("label");
    var strong = label.querySelector("strong");
    var small = label.querySelector("small");
    return { value: input.value, label: strong ? strong.innerText : input.value, detail: small ? small.innerText.replace(" · 推荐", "") : "" };
  }
  function summary() {
    var pot = choice("pot"), soil = choice("soil"), compost = choice("compost"), method = choice("method");
    if (choiceList) {
      choiceList.innerHTML = [["容器", pot], ["土", soil], ["堆肥", compost], ["怎么种", method]]
        .map(function (pair) { return '<p><span>' + pair[0] + '</span><strong>' + (pair[1] ? pair[1].label : "未选") + "</strong></p>"; }).join("");
    }
    return { pot: pot, soil: soil, compost: compost, method: method };
  }
  Array.prototype.forEach.call(document.querySelectorAll('.plan-choice input[type="radio"]'), function (input) {
    input.addEventListener("change", summary);
  });
  summary();

  function dateFor(offset) {
    var base = new Date(startInput.value + "T00:00:00");
    var date = new Date(base.getFullYear(), base.getMonth(), base.getDate());
    date.setDate(date.getDate() + offset);
    return date;
  }
  function dateText(date) { return (date.getMonth() + 1) + " 月 " + date.getDate() + " 日"; }
  function icsDate(date) { return date.getFullYear() + String(date.getMonth() + 1).padStart(2, "0") + String(date.getDate()).padStart(2, "0"); }
  function icsEscape(text) { return String(text).replace(/\\/g, "\\\\").replace(/;/g, "\\;").replace(/,/g, "\\,").replace(/\n/g, "\\n"); }

  function schedule(choices) {
    var list = tasks.slice().sort(function (a, b) { return a.offset - b.offset; }).map(function (task) { return { offset: task.offset, title: task.title, detail: task.detail }; });
    if (list.length && choices.method) {
      list[0].detail = choices.method.detail + "；" + (choices.pot ? choices.pot.label + "；" : "") + (choices.soil ? choices.soil.label + "；" : "") + (choices.compost ? choices.compost.label : "");
    }
    return list;
  }

  function render() {
    var choices = summary();
    var list = schedule(choices);
    var rows = list.map(function (task) {
      return "<tr><td>" + dateText(dateFor(task.offset)) + "</td><td><strong>" + task.title + "</strong></td><td>" + task.detail + "</td></tr>";
    }).join("");
    result.innerHTML = '<div class="plan-result-head"><h3>你的本茬计划</h3><button type="button" class="outline" id="plan-all-ics">下载 .ics 导入日历</button></div><div class="table-scroll"><table><thead><tr><th>日期</th><th>做什么</th><th>说明</th></tr></thead><tbody>' + rows + '</tbody></table></div><p class="meta">容器：' + (choices.pot ? choices.pot.label : "未选") + " · 土：" + (choices.soil ? choices.soil.label : "未选") + " · 堆肥：" + (choices.compost ? choices.compost.label : "未选") + " · 种法：" + (choices.method ? choices.method.label : "未选") + "</p><p class=\"meta\">任务日期按定植日期推算；天气、苗况变化时按实际调整。日历提醒：当天 08:00 + 提前一天。</p>";
    result.hidden = false;
    document.getElementById("plan-all-ics").addEventListener("click", function () { downloadIcs(choices); });
  }

  function downloadIcs(choices) {
    var list = schedule(choices);
    var lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//OpenGrow//Crop Plan//CN", "CALSCALE:GREGORIAN"];
    list.forEach(function (task, index) {
      var day = icsDate(dateFor(task.offset));
      lines.push("BEGIN:VEVENT", "UID:plan-all-" + index + "@opengrow.local", "DTSTAMP:20261129T000000Z", "DTSTART:" + day + "T080000", "DTEND:" + day + "T090000", "SUMMARY:" + icsEscape(task.title), "DESCRIPTION:" + icsEscape(task.detail), "BEGIN:VALARM", "TRIGGER:-P1D", "ACTION:DISPLAY", "DESCRIPTION:" + icsEscape(task.title), "END:VALARM", "BEGIN:VALARM", "TRIGGER:-PT0M", "ACTION:DISPLAY", "DESCRIPTION:" + icsEscape(task.title), "END:VALARM", "END:VEVENT");
    });
    lines.push("END:VCALENDAR");
    var blob = new Blob([lines.join("\r\n")], { type: "text/calendar;charset=utf-8" });
    var link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = "本茬计划.ics";
    link.click();
    setTimeout(function () { URL.revokeObjectURL(link.href); }, 1000);
  }

  generate.addEventListener("click", render);
  if (generate2) generate2.addEventListener("click", render);
})();
