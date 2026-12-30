/* AERA — interaction layer. No dependencies. */
(() => {
  const doc = document.documentElement;
  const body = document.body;
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const fine = window.matchMedia("(pointer: fine)").matches;

  /* ── Load state ─────────────────────────────────────────────────── */
  const start = () => requestAnimationFrame(() => body.classList.add("is-loaded"));
  if (document.readyState === "complete") start();
  else window.addEventListener("load", start, { once: true });

  /* ── Custom cursor ──────────────────────────────────────────────── */
  const dot = document.querySelector(".cursor-dot");
  const ring = document.querySelector(".cursor-ring");
  let mx = window.innerWidth / 2, my = window.innerHeight / 2;
  let rx = mx, ry = my;
  let px = 0, py = 0;       // pointer, normalised -1..1
  let tx = 0, ty = 0;       // eased parallax

  if (fine && dot && ring) {
    window.addEventListener("pointermove", (e) => {
      mx = e.clientX; my = e.clientY;
      px = (e.clientX / window.innerWidth) * 2 - 1;
      py = (e.clientY / window.innerHeight) * 2 - 1;
      body.classList.add("cursor-ready");
    }, { passive: true });

    document.addEventListener("pointerover", (e) => {
      const hit = e.target.closest("a, button, .part, .orb, .hotspot, .night-orb, input");
      body.classList.toggle("cursor-hover", Boolean(hit));
    });
    document.addEventListener("pointerleave", () => body.classList.remove("cursor-ready"));
  }

  /* ── Hero parallax ──────────────────────────────────────────────── */
  const heroStage = document.querySelector(".hero-stage");
  const portal = document.getElementById("portal");
  const portalInner = portal ? portal.querySelector(".portal-inner") : null;
  const orbWrap = document.getElementById("orbWrap");
  const depthNodes = Array.from(document.querySelectorAll("[data-depth]"));
  const nightOrb = document.getElementById("nightOrb");

  const desktop = () => window.innerWidth > 760 && fine && !reduce;

  function frame() {
    tx += (px - tx) * 0.065;
    ty += (py - ty) * 0.065;

    if (fine) {
      rx += (mx - rx) * 0.16;
      ry += (my - ry) * 0.16;
      if (dot && ring) {
        dot.style.transform = `translate3d(${mx}px, ${my}px, 0)`;
        ring.style.transform = `translate3d(${rx}px, ${ry}px, 0)`;
      }
    }

    if (desktop() && portal) {
      portal.style.transform =
        `translate3d(${tx * 16}px, calc(-50% + ${ty * 10}px), 0) ` +
        `rotateX(${-ty * 1.6}deg) rotateY(${tx * 1.6}deg)`;
      if (portalInner) {
        portalInner.style.backgroundPosition =
          `${50 + tx * 3.2}% ${50 + ty * 3.2}%`;
      }
      if (orbWrap) {
        orbWrap.style.transform = `translate3d(${tx * 30}px, ${ty * 20}px, 0)`;
      }
      depthNodes.forEach((node) => {
        const d = parseFloat(node.dataset.depth || "1");
        // `translate` composes with each node's own transform (the crosses
        // are centred with translate(-50%, -50%); labels are not).
        node.style.translate = `${tx * d * 7}px ${ty * d * 6}px`;
      });
    }

    // Scroll: the hero recedes as the page moves on.
    const y = window.scrollY || 0;
    if (heroStage && !reduce) {
      const vh = window.innerHeight;
      const p = Math.min(1, y / vh);
      heroStage.style.transform = `translate3d(0, ${y * 0.16}px, 0)`;
      heroStage.style.opacity = String(Math.max(0, 1 - p * 1.05));
    }
    if (nightOrb && !reduce) {
      const rect = nightOrb.getBoundingClientRect();
      const vh = window.innerHeight;
      const p = Math.max(-1, Math.min(1, (rect.top + rect.height / 2 - vh / 2) / vh));
      nightOrb.style.transform = `translate3d(0, ${p * -26}px, 0)`;
    }

    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);

  /* ── Header state ───────────────────────────────────────────────── */
  const header = document.getElementById("header");
  const acoustics = document.getElementById("acoustics");
  const onScroll = () => {
    if (!header) return;
    header.classList.toggle("scrolled", window.scrollY > 36);
    if (acoustics) {
      const rect = acoustics.getBoundingClientRect();
      header.classList.toggle("on-dark", rect.top <= 70 && rect.bottom >= 70);
    }
  };
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  /* ── Reveal on scroll ───────────────────────────────────────────── */
  const revealNodes = Array.from(document.querySelectorAll("[data-reveal]"));
  revealNodes.forEach((node) => {
    const delay = parseFloat(node.dataset.delay || "0");
    node.style.transitionDelay = `${delay * 110}ms`;
  });

  if ("IntersectionObserver" in window && !reduce) {
    // A line mask clips its own span while the span waits below the fold,
    // so the observer watches the mask (.line) and reveals its span.
    const targets = new Map();
    revealNodes.forEach((node) => {
      const target = node.closest(".line") || node;
      if (!targets.has(target)) targets.set(target, []);
      targets.get(target).push(node);
    });
    const io = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          (targets.get(entry.target) || [entry.target]).forEach((node) =>
            node.classList.add("in")
          );
          io.unobserve(entry.target);
        }
      });
    }, { threshold: 0.12, rootMargin: "0px 0px -7% 0px" });
    targets.forEach((_, target) => io.observe(target));
  } else {
    revealNodes.forEach((node) => node.classList.add("in"));
  }

  /* ── Anatomy: hover a part, light its hotspot ───────────────────── */
  const parts = Array.from(document.querySelectorAll(".part"));
  const hotspots = Array.from(document.querySelectorAll(".hotspot"));

  function activatePart(key) {
    parts.forEach((p) => p.classList.toggle("active", p.dataset.part === key));
    hotspots.forEach((h) => h.classList.toggle("active", h.dataset.part === key));
  }
  parts.forEach((part) => {
    part.addEventListener("mouseenter", () => activatePart(part.dataset.part));
    part.addEventListener("focusin", () => activatePart(part.dataset.part));
    part.addEventListener("click", () => activatePart(part.dataset.part));
    part.setAttribute("tabindex", "0");
  });
  hotspots.forEach((spot) => {
    spot.addEventListener("mouseenter", () => activatePart(spot.dataset.part));
  });

  const anatomy = document.getElementById("anatomy");
  if (anatomy && "IntersectionObserver" in window) {
    const anatomyIO = new IntersectionObserver((entries) => {
      if (entries[0].isIntersecting) {
        setTimeout(() => activatePart("coil"), 550);
        anatomyIO.disconnect();
      }
    }, { threshold: 0.28 });
    anatomyIO.observe(anatomy);
  }

  /* ── Product data from the Pano API ──────────────────────────────── */
  const specsList = document.getElementById("specsList");
  const heroPrice = document.getElementById("hero-price");
  const reservePrice = document.getElementById("reserve-price");
  const reservedCount = document.getElementById("reserved-count");
  // GitHub Pages serves the same page without the Pano API; the static
  // markup already carries the specs, so skip the request there.
  const staticPreview =
    /\.github\.io$/.test(location.hostname) || location.protocol === "file:";
  let edition = 500;

  function money(value) {
    return "$" + Number(value).toLocaleString("en-US");
  }

  function paintCount(reserved) {
    if (!reservedCount) return;
    reservedCount.textContent = reserved > 0
      ? `${reserved} / ${edition} reserved`
      : `Edition of ${edition}`;
  }

  if (!staticPreview) fetch("api/product")
    .then((res) => (res.ok ? res.json() : Promise.reject(new Error("api"))))
    .then((product) => {
      if (product.specs && specsList) {
        specsList.innerHTML = product.specs
          .map((row) => `<div class="spec-row"><span>${row.label}</span><span>${row.value}</span></div>`)
          .join("");
      }
      if (product.price) {
        if (heroPrice) heroPrice.textContent = money(product.price);
        if (reservePrice) reservePrice.textContent = money(product.price);
      }
      if (product.edition) edition = product.edition;
      paintCount(product.reserved || 0);
    })
    .catch(() => { /* the static markup stays as a fallback */ });

  /* ── Reservation form ───────────────────────────────────────────── */
  const form = document.getElementById("reserveForm");
  const emailInput = document.getElementById("email");
  const submitBtn = document.getElementById("reserveBtn");
  const message = document.getElementById("reserveMsg");

  if (form && emailInput && submitBtn && message) {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const email = emailInput.value.trim();
      message.classList.remove("ok");

      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
        message.textContent = "Please enter a valid email address.";
        emailInput.focus();
        return;
      }

      if (staticPreview) {
        message.textContent =
          "Online reservations are offline in this static preview — write to hello@aera.objects.";
        return;
      }

      submitBtn.disabled = true;
      message.textContent = "Reserving…";

      try {
        const res = await fetch("api/reserve", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email })
        });
        const data = await res.json();
        if (!res.ok || !data.ok) {
          throw new Error(data.error || "Something went wrong.");
        }
        message.classList.add("ok");
        message.textContent =
          `Reserved. You are No. ${String(data.position).padStart(3, "0")} in line — watch your inbox.`;
        if (data.reserved != null) paintCount(data.reserved);
        emailInput.value = "";
        submitBtn.textContent = "✓";
      } catch (err) {
        message.textContent =
          "Online reservations are offline in this static preview — write to hello@aera.objects.";
        submitBtn.disabled = false;
      }
    });
  }
})();
