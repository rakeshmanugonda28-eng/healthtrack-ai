// Highlights a symptom chip while its checkbox is ticked.
// The page works without this file: the native checkbox still shows the tick.
(function () {
  "use strict";

  var grid = document.querySelector(".chip-grid");
  if (!grid) {
    return;
  }

  grid.addEventListener("change", function (event) {
    var box = event.target;
    if (box.matches('input[type="checkbox"]')) {
      box.closest(".chip").classList.toggle("is-selected", box.checked);
    }
  });
})();
