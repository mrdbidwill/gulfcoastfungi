// A photo chosen in a field marked data-shrink is made smaller in the browser before it is sent: phone photos are often
// larger than the server accepts. If the browser cannot do it, the photo goes as it is (the server resizes it too).
(function () {
  var MAX = 2000;
  document.querySelectorAll("input[type=file][data-shrink]").forEach(function (input) {
    var button = input.form.querySelector("button[type=submit]");
    input.addEventListener("change", function () {
      var file = input.files[0];
      if (!file || file.size < 1000000 || !window.createImageBitmap || !window.DataTransfer) return;
      button.disabled = true;
      createImageBitmap(file).then(function (photo) {
        var scale = Math.min(1, MAX / Math.max(photo.width, photo.height));
        var canvas = document.createElement("canvas");
        canvas.width = Math.round(photo.width * scale);
        canvas.height = Math.round(photo.height * scale);
        var draw = canvas.getContext("2d");
        draw.fillStyle = "#fff";
        draw.fillRect(0, 0, canvas.width, canvas.height);
        draw.drawImage(photo, 0, 0, canvas.width, canvas.height);
        return new Promise(function (done) { canvas.toBlob(done, "image/jpeg", 0.9); });
      }).then(function (blob) {
        if (!blob || blob.size >= file.size) return;
        var smaller = new DataTransfer();
        smaller.items.add(new File([blob], "photo.jpg", { type: "image/jpeg" }));
        input.files = smaller.files;
      }).catch(function () {}).then(function () { button.disabled = false; });
    });
  });
})();
