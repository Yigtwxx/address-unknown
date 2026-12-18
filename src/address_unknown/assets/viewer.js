(() => {
  const root = document.documentElement;
  root.classList.remove('no-js');
  root.classList.add('js');
  const orders = [...document.querySelectorAll('.order')];
  const rail = [...document.querySelectorAll('[data-go]')];
  const play = document.getElementById('play');
  if (!orders.length) return;
  let at = 0;
  let timer = null;
  function show(i) {
    at = (i + orders.length) % orders.length;
    orders.forEach((o, k) => o.classList.toggle('active', k === at));
    rail.forEach((b, k) => {
      b.classList.toggle('active', k === at);
      b.classList.toggle('seen', k <= at);
    });
    rail[at].scrollIntoView({ block: 'nearest' });
  }
  function stop() {
    clearInterval(timer);
    timer = null;
    play.textContent = 'Play';
  }
  function start() {
    if (at === orders.length - 1) show(0);
    play.textContent = 'Pause';
    timer = setInterval(() => {
      if (at === orders.length - 1) stop();
      else show(at + 1);
    }, 2600);
  }
  play.addEventListener('click', () => (timer ? stop() : start()));
  rail.forEach((b, k) => b.addEventListener('click', () => { stop(); show(k); }));
  document.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowRight' || e.key === 'ArrowDown') { e.preventDefault(); stop(); show(at + 1); }
    else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') { e.preventDefault(); stop(); show(at - 1); }
    else if (e.key === ' ') { e.preventDefault(); timer ? stop() : start(); }
  });
  show(0);
})();
