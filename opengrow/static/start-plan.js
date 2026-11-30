(function () {
  "use strict";
  var tasks = [];
  try { tasks = JSON.parse(document.getElementById("plan-all-tasks").textContent); } catch (e) { tasks = []; }
  var startInput = document.getElementById("plan-all-start");
  var generate = document.getElementById("plan-all-generate");
  var result = document.getElementById("plan-all-result");
  if (!startInput || !generate || !result) return;
  function dateFor(offset) {
    var base = new Date(startInput.value + "T00:00:00");
    var date = new Date(base.getFullYear(), base.getMonth(), base.getDate());
    date.setDate(date.getDate() + offset);
    return date;
  }
  function dateText(date) { return (date.getMonth() + 1) + " 月 " + date.getDate() + " 日"; }
  function icsDate(date) { return date.getFullYear() + String(date.getMonth() + 1).padStart(2, "0") + String(date.getDate()).padStart(2, "0"); }
  function icsEscape(text) { return String(text).replace(/\\/g, "\\\\").replace(/;/g, "\\;").replace(/,/g, "\\,").replace(/\n/g, "\\n"); }
  function render() {
    var rows = tasks.slice().sort(function (a, b) { return a.offset - b.offset; }).map(function (task) {
      return "<tr><td>" + dateText(dateFor(task.offset)) + "</td><td><strong>" + task.title + "</strong></td><td>" + task.detail + "</td></tr>";
    }).join("");
    result.innerHTML = '<div class="plan-result-head"><h3>任务清单</h3><button type="button" class="outline" id="start-ics">下载 .ics 导入日历</button></div><div class="table-scroll"><table><thead><tr><th>日期</th><th>做什么</th><th>说明</th></tr></thead><tbody>' + rows + '</tbody></table></div><p class="meta">按定植日期推算；天气、苗况变化时按实际调整。日历会在任务当天 08:00 和提前一天提醒。</p>';
    result.hidden = false;
    document.getElementById("start-ics").addEventListener("click", download);
  }
  function download() {
    var lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//OpenGrow//Start Plan//CN", "CALSCALE:GREGORIAN"];
    tasks.slice().sort(function (a, b) { return a.offset - b.offset; }).forEach(function (task, index) {
      var day = icsDate(dateFor(task.offset));
      lines.push("BEGIN:VEVENT", "UID:start-plan-" + index + "@opengrow.local", "DTSTAMP:20261129T000000Z", "DTSTART:" + day + "T080000", "DTEND:" + day + "T090000", "SUMMARY:" + icsEscape(task.title), "DESCRIPTION:" + icsEscape(task.detail), "BEGIN:VALARM", "TRIGGER:-P1D", "ACTION:DISPLAY", "DESCRIPTION:" + icsEscape(task.title), "END:VALARM", "BEGIN:VALARM", "TRIGGER:-PT0M", "ACTION:DISPLAY", "DESCRIPTION:" + icsEscape(task.title), "END:VALARM", "END:VEVENT");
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
})();
