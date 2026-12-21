// Make the site title at the top left a link to the home page, as the logo is.
// The logo's link already points at the current language's home page.
(function () {
  function linkTitle() {
    var logo = document.querySelector(".md-header__button.md-logo");
    var title = document.querySelector(".md-header__title .md-header__topic:first-child .md-ellipsis");
    if (!logo || !title || title.querySelector("a")) return;
    var a = document.createElement("a");
    a.href = logo.getAttribute("href");
    a.className = "zwo-home-title";
    a.textContent = title.textContent.trim();
    title.textContent = "";
    title.appendChild(a);
  }
  if (window.document$) window.document$.subscribe(linkTitle);
  else document.addEventListener("DOMContentLoaded", linkTitle);
})();
