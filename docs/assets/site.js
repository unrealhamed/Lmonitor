// Parts further down the page come in softly while scrolling. Without this file everything is simply there.
(function () {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
    document.querySelectorAll('video[autoplay]').forEach(function (v) { v.removeAttribute('autoplay'); v.pause(); });
    return;
  }
  if (!('IntersectionObserver' in window)) return;
  var io = new IntersectionObserver(function (seen) {
    seen.forEach(function (e) { if (e.isIntersecting) { e.target.classList.remove('wait'); io.unobserve(e.target); } });
  }, { threshold: 0.12 });
  document.querySelectorAll('.rv').forEach(function (el) {
    if (el.getBoundingClientRect().top > innerHeight) { el.classList.add('wait'); io.observe(el); }
  });
})();
