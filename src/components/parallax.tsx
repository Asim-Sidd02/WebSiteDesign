"use client";
import React from "react";
import { gsap, useGSAP, MOTION_OK } from "./motion";

/**
 * Moves its child slightly slower/faster than the page as it scrolls past (scrubbed ScrollTrigger).
 * Put it inside an element with overflow-hidden and give the child a little extra size (e.g. scale-110)
 * so the edges never show.
 */
export function Parallax({ children, amount = 10, className = "" }: { children: React.ReactNode; amount?: number; className?: string }) {
  const ref = React.useRef<HTMLDivElement>(null);
  useGSAP(
    () => {
      const mm = gsap.matchMedia();
      mm.add(MOTION_OK, () => {
        gsap.fromTo(
          ref.current,
          { yPercent: -amount },
          { yPercent: amount, ease: "none", scrollTrigger: { trigger: ref.current, start: "top bottom", end: "bottom top", scrub: true } }
        );
      });
      return () => mm.revert();
    },
    { scope: ref }
  );
  return (
    <div ref={ref} className={`will-change-transform ${className}`}>
      {children}
    </div>
  );
}

export default Parallax;
