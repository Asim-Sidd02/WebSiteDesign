"use client";
import React from "react";
import { gsap, SplitText, useGSAP, MOTION_OK } from "./motion";

type Tag = "h1" | "h2" | "h3" | "p";

/**
 * Headline that rises into view line by line from behind a mask (GSAP SplitText).
 * `onLoad` plays immediately (hero); otherwise it plays when scrolled into view.
 * Text stays readable without JS and for reduced-motion users: nothing is hidden until GSAP runs.
 */
export function SplitReveal({
  as: Tag = "h2",
  children,
  className = "",
  id,
  onLoad = false,
  delay = 0,
}: {
  as?: Tag;
  children: React.ReactNode;
  className?: string;
  id?: string;
  onLoad?: boolean;
  delay?: number;
}) {
  const ref = React.useRef<HTMLHeadingElement>(null);

  useGSAP(
    () => {
      const el = ref.current;
      if (!el) return;
      const mm = gsap.matchMedia();
      mm.add(MOTION_OK, () => {
        const split = SplitText.create(el, {
          type: "lines",
          mask: "lines",
          linesClass: "split-line",
          autoSplit: true, // re-split after web fonts load or the width changes
          onSplit: (self) =>
            gsap.from(self.lines, {
              yPercent: 110,
              duration: 1.1,
              ease: "expo.out",
              stagger: 0.09,
              delay,
              scrollTrigger: onLoad ? undefined : { trigger: el, start: "top 85%", once: true },
            }),
        });
        return () => split.revert();
      });
      return () => mm.revert();
    },
    { scope: ref }
  );

  return React.createElement(Tag, { ref, id, className }, children);
}

export default SplitReveal;
