// Forms marked data-scan-form take a barcode scanner, which types the code and then Enter: Enter in a one-line field
// moves to the next field instead of submitting. Enter on the last field, or on the Save button, submits.
(function () {
  var SKIP = ["hidden", "submit", "button", "reset", "file", "image"];
  function fields(form) {
    return Array.prototype.filter.call(form.elements, function (el) {
      var tag = el.tagName.toLowerCase();
      if (el.disabled || el.type === "hidden" || tag === "fieldset" || tag === "button") return false;
      return !(tag === "input" && SKIP.indexOf(el.type) >= 0);
    });
  }
  document.querySelectorAll("form[data-scan-form]").forEach(function (form) {
    form.addEventListener("keydown", function (e) {
      var el = e.target;
      if (e.key !== "Enter" || e.isComposing || el.tagName.toLowerCase() === "textarea") return;
      if (el.tagName.toLowerCase() === "button" || (el.type && SKIP.indexOf(el.type) >= 0)) return;
      var list = fields(form), i = list.indexOf(el);
      if (i < 0) return;
      e.preventDefault();
      if (i === list.length - 1) form.requestSubmit();
      else list[i + 1].focus();
    });
  });
})();
