"use client";
import React from "react";

/**
 * Vanta NET background: drifting points joined by lines, like hand-tracking landmarks.
 * Loaded only when the section is near the screen, destroyed when it leaves (WebGL is costly),
 * and skipped for reduced motion or devices without WebGL; the section's solid colour shows instead.
 */
export function VantaNet({ className = "" }: { className?: string }) {
  const ref = React.useRef<HTMLDivElement>(null);

  React.useEffect(() => {
    const el = ref.current;
    if (!el || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let effect: { destroy: () => void } | null = null;
    let cancelled = false;

    const start = async () => {
      if (effect) return;
      const [THREE, { default: NET }] = await Promise.all([import("three"), import("vanta/dist/vanta.net.min")]);
      if (cancelled || effect) return;
      try {
        effect = NET({
          el,
          THREE,
          mouseControls: true,
          touchControls: false,
          gyroControls: false,
          scale: 1,
          scaleMobile: 1,
          color: 0x2bb3a3, // teal lines
          backgroundColor: 0x0c1f22, // site ink
          backgroundAlpha: 0,
          points: 9,
          maxDistance: 22,
          spacing: 18,
          showDots: true,
        });
      } catch {
        effect = null; // no WebGL: keep the plain background
      }
    };
    const stop = () => {
      effect?.destroy();
      effect = null;
    };

    const io = new IntersectionObserver(([e]) => (e.isIntersecting ? start() : stop()), { rootMargin: "100px" });
    io.observe(el);
    return () => {
      cancelled = true;
      io.disconnect();
      stop();
    };
  }, []);

  return <div ref={ref} aria-hidden="true" className={`pointer-events-none absolute inset-0 ${className}`} />;
}

export default VantaNet;
