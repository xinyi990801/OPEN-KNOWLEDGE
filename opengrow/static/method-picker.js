(function () {
  "use strict";

  function initPicker(root) {
    var trigger = root.querySelector("#mp-trigger");
    var menu = root.querySelector("#mp-listbox");
    var options = Array.prototype.slice.call(menu.querySelectorAll(".mp-option"));
    var mark = root.querySelector("#mp-mark");
    var name = root.querySelector("#mp-name");
    var en = root.querySelector("#mp-en");
    var empty = root.querySelector("#mp-empty");
    var selectedBox = root.querySelector("#mp-selected");
    var detailTitle = root.querySelector("#mp-detail-title");
    var detailText = root.querySelector("#mp-detail-text");
    var action = root.querySelector("#mp-action");
    var actionLabel = root.querySelector("#mp-action-label");
    var activeIndex = -1;
    var selected = null;

    function setOpen(open) {
      menu.hidden = !open;
      trigger.setAttribute("aria-expanded", String(open));
      root.classList.toggle("is-open", open);
      if (!open) {
        activeIndex = -1;
        trigger.removeAttribute("aria-activedescendant");
        options.forEach(function (option) { option.classList.remove("is-active"); });
      } else {
        activeIndex = selected ? options.indexOf(selected) : 0;
        highlight();
      }
    }

    function highlight() {
      options.forEach(function (option, index) {
        option.classList.toggle("is-active", index === activeIndex);
      });
      if (activeIndex >= 0 && options[activeIndex]) {
        trigger.setAttribute("aria-activedescendant", options[activeIndex].id);
        options[activeIndex].scrollIntoView({ block: "nearest" });
      }
    }

    function choose(option) {
      selected = option;
      mark.textContent = option.dataset.mark || "";
      name.textContent = option.dataset.name || "";
      en.textContent = option.dataset.en || "";
      trigger.classList.add("has-value");
      options.forEach(function (row) {
        row.setAttribute("aria-selected", String(row === option));
      });
      empty.hidden = true;
      selectedBox.hidden = false;
      detailTitle.textContent = "关于" + option.dataset.name;
      detailText.textContent = option.dataset.desc || "";
      action.setAttribute("href", option.dataset.href || "#");
      actionLabel.textContent = option.dataset.action || "开始种植探索";
      action.classList.remove("is-disabled");
      action.removeAttribute("aria-disabled");
      action.removeAttribute("tabindex");
      setOpen(false);
      trigger.focus();
    }

    trigger.addEventListener("click", function () {
      setOpen(menu.hidden);
    });

    trigger.addEventListener("keydown", function (event) {
      var key = event.key;
      if (!menu.hidden) {
        if (key === "ArrowDown" || key === "ArrowUp") {
          event.preventDefault();
          var step = key === "ArrowDown" ? 1 : -1;
          activeIndex = (activeIndex + step + options.length) % options.length;
          highlight();
          return;
        }
        if (key === "Enter" || key === " ") {
          event.preventDefault();
          if (activeIndex >= 0) choose(options[activeIndex]);
          return;
        }
        if (key === "Home" || key === "End") {
          event.preventDefault();
          activeIndex = key === "Home" ? 0 : options.length - 1;
          highlight();
          return;
        }
      }
      if (key === "Escape") {
        if (!menu.hidden) {
          event.preventDefault();
          setOpen(false);
          trigger.focus();
        }
        return;
      }
      if (key === "Enter" || key === " " || key === "ArrowDown" || key === "ArrowUp") {
        if (menu.hidden) {
          event.preventDefault();
          setOpen(true);
        }
      }
    });

    menu.addEventListener("click", function (event) {
      var option = event.target.closest(".mp-option");
      if (option) choose(option);
    });

    menu.addEventListener("mousemove", function (event) {
      var option = event.target.closest(".mp-option");
      if (option) {
        activeIndex = options.indexOf(option);
        highlight();
      }
    });

    action.addEventListener("click", function (event) {
      if (action.classList.contains("is-disabled")) event.preventDefault();
    });

    document.addEventListener("click", function (event) {
      if (!root.contains(event.target)) setOpen(false);
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    Array.prototype.forEach.call(document.querySelectorAll("[data-method-picker]"), initPicker);
  });
})();
