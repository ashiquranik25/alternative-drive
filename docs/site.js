/* Alternative Drive site: tiny progressive enhancements, no dependencies. */
(function () {
  "use strict";

  var doc = document;

  /* sticky header shadow */
  var top = doc.querySelector(".top");
  if (top) {
    var onScroll = function () {
      top.classList.toggle("scrolled", window.scrollY > 8);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
  }

  /* mobile menu */
  var menuBtn = doc.querySelector(".menu-btn");
  var mmenu = doc.getElementById("mobile-menu");
  if (menuBtn && mmenu) {
    var setMenu = function (open) {
      mmenu.hidden = !open;
      menuBtn.setAttribute("aria-expanded", open ? "true" : "false");
    };
    setMenu(false);
    menuBtn.addEventListener("click", function () {
      setMenu(mmenu.hidden);
    });
    mmenu.addEventListener("click", function (e) {
      if (e.target.closest("a")) setMenu(false);
    });
    doc.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && !mmenu.hidden) {
        setMenu(false);
        menuBtn.focus();
      }
    });
  }

  /* tabs: modes and install commands */
  var tabButtons = Array.prototype.slice.call(doc.querySelectorAll("[data-tab-target]"));
  tabButtons.forEach(function (btn) {
    btn.addEventListener("click", function () {
      var group = btn.getAttribute("data-tab-group");
      var targetId = btn.getAttribute("data-tab-target");
      doc.querySelectorAll('[data-tab-target][data-tab-group="' + group + '"]').forEach(function (b) {
        b.setAttribute("aria-selected", b === btn ? "true" : "false");
        b.tabIndex = b === btn ? 0 : -1;
      });
      doc.querySelectorAll('[data-tab-panel="' + group + '"]').forEach(function (p) {
        p.classList.toggle("on", p.id === targetId);
      });
    });
  });

  /* copy buttons */
  doc.querySelectorAll(".copy-btn").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var box = btn.closest(".codebox");
      var code = box ? box.querySelector("pre code") : null;
      var text = btn.getAttribute("data-copy") || (code ? code.innerText : "");
      var done = function () {
        var label = btn.querySelector("span");
        var old = label ? label.textContent : "";
        btn.classList.add("done");
        if (label) label.textContent = "Copied";
        setTimeout(function () {
          btn.classList.remove("done");
          if (label) label.textContent = old;
        }, 1600);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done, function () { fallbackCopy(text); done(); });
      } else {
        fallbackCopy(text);
        done();
      }
    });
  });

  function fallbackCopy(text) {
    var ta = doc.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    doc.body.appendChild(ta);
    ta.select();
    try { doc.execCommand("copy"); } catch (e) {}
    doc.body.removeChild(ta);
  }

  /* reveal on scroll */
  var reveals = Array.prototype.slice.call(doc.querySelectorAll(".reveal"));
  if (reveals.length) {
    if (!("IntersectionObserver" in window)) {
      reveals.forEach(function (el) { el.classList.add("in"); });
    } else {
      var io = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add("in");
            io.unobserve(entry.target);
          }
        });
      }, { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });
      reveals.forEach(function (el) { io.observe(el); });
    }
  }
})();
