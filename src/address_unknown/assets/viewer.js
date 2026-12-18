(() => {
  const root = document.documentElement;
  root.classList.replace("no-js", "js");
  const steps = [...document.querySelectorAll(".step")];
  const marks = [...document.querySelectorAll("[data-go]")];
  const counter = document.getElementById("at");
  const play = document.getElementById("play");
  if (!steps.length || !play) return;
  const still = window.matchMedia("(prefers-reduced-motion: reduce)");
  let at = 0;
  let timer = null;
  let turning = null;

  function fit(step) {
    step.querySelectorAll(".face").forEach((face) => {
      if (face.clientWidth)
        face.style.setProperty("--s", String(face.clientWidth / 600));
    });
  }
  function reveal(step, animate) {
    clearTimeout(turning);
    const card = step.querySelector(".card");
    if (!card) return;
    if (!animate || still.matches) {
      card.classList.add("turned");
      return;
    }
    card.classList.remove("turned");
    turning = setTimeout(() => card.classList.add("turned"), 1200);
  }
  function show(n, animate = true) {
    at = (n + steps.length) % steps.length;
    steps.forEach((step, k) => step.classList.toggle("active", k === at));
    marks.forEach((mark, k) => {
      mark.classList.toggle("active", k === at);
      mark.classList.toggle("seen", k < at);
      if (k === at) mark.setAttribute("aria-current", "step");
      else mark.removeAttribute("aria-current");
    });
    counter.textContent = String(at + 1);
    fit(steps[at]);
    reveal(steps[at], animate);
    history.replaceState(null, "", "#order-" + (at + 1));
  }
  function stop() {
    clearInterval(timer);
    timer = null;
    root.classList.remove("playing");
    play.setAttribute("aria-label", "Play");
  }
  function start() {
    if (at === steps.length - 1) show(0);
    root.classList.add("playing");
    play.setAttribute("aria-label", "Pause");
    timer = setInterval(
      () => (at === steps.length - 1 ? stop() : show(at + 1)),
      4200,
    );
  }

  play.addEventListener("click", () => (timer ? stop() : start()));
  document.getElementById("prev").addEventListener("click", () => {
    stop();
    show(at - 1);
  });
  document.getElementById("next").addEventListener("click", () => {
    stop();
    show(at + 1);
  });
  marks.forEach((mark, k) =>
    mark.addEventListener("click", () => {
      stop();
      show(k);
    }),
  );
  document.querySelectorAll(".turn").forEach((button) =>
    button.addEventListener("click", () => {
      clearTimeout(turning);
      button.closest(".step").querySelector(".card").classList.toggle("turned");
    }),
  );
  document.addEventListener("keydown", (event) => {
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    if (event.key === "ArrowRight") {
      event.preventDefault();
      stop();
      show(at + 1);
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      stop();
      show(at - 1);
    }
  });
  new ResizeObserver(() => fit(steps[at])).observe(
    document.querySelector(".stage"),
  );
  const linked = /^#order-(\d+)$/.exec(window.location.hash);
  show(linked ? Number(linked[1]) - 1 : 0, false);
})();
