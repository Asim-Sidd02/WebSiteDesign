"use client";
import React from "react";
import Image from "next/image";
import Reveal from "@/components/reveal";
import SplitReveal from "@/components/split-reveal";
import Magnetic from "@/components/magnetic";
import { gsap, SplitText, useGSAP, MOTION_OK } from "@/components/motion";

const CURRENT_YEAR = new Date().getFullYear();

export function Footer() {
  const root = React.useRef<HTMLElement>(null);
  const panel = React.useRef<HTMLDivElement>(null);
  const word = React.useRef<HTMLParagraphElement>(null);

  useGSAP(
    () => {
      const mm = gsap.matchMedia();
      mm.add(MOTION_OK, () => {
        // The dark panel opens from a rounded card to full width as it scrolls in.
        gsap.fromTo(
          panel.current,
          { scale: 0.94, borderRadius: 40 },
          { scale: 1, borderRadius: 0, ease: "none", scrollTrigger: { trigger: root.current, start: "top bottom", end: "top 35%", scrub: true } }
        );
        // Giant wordmark: letters rise one after another, tied to the scroll.
        const split = SplitText.create(word.current, { type: "chars", mask: "chars" });
        gsap.from(split.chars, {
          yPercent: 100,
          ease: "none",
          stagger: 0.06,
          scrollTrigger: { trigger: word.current, start: "top bottom", end: "bottom bottom", scrub: 0.6 },
        });
        return () => split.revert();
      });
      return () => mm.revert();
    },
    { scope: root }
  );

  return (
    <footer ref={root} className="relative bg-paper">
      <div ref={panel} className="relative origin-top overflow-hidden bg-ink text-white will-change-transform">
        <div className="relative mx-auto max-w-7xl px-5 pt-16 sm:px-8 sm:pt-28">
          <Reveal className="max-w-4xl">
            <p className="label text-white/55">Get in touch</p>
            <SplitReveal as="h2" className="display mt-5 text-[2.6rem] sm:text-6xl">
              Every signer deserves to be understood.
            </SplitReveal>
            <p className="mt-6 max-w-xl text-lg leading-8 text-white/70">
              Try the free demo today, or write to us. We especially want to hear from Deaf signers, families and interpreters.
            </p>
            <div className="mt-8 grid gap-3 sm:flex sm:flex-wrap">
              <Magnetic>
                <a href="/demo" className="btn w-full bg-white text-ink hover:bg-brand-100">
                  Try the free demo
                </a>
              </Magnetic>
              <a href="mailto:hello@signsense.app" className="btn border border-white/40 text-white hover:border-white/70">
                Contact our team
              </a>
            </div>
          </Reveal>

          <div className="mt-14 flex flex-col gap-6 border-t border-white/15 pt-7 text-base text-white/65 sm:mt-20 sm:flex-row sm:items-center sm:justify-between">
            <a href="/" className="flex items-center gap-3 text-white">
              <Image src="/image/signsense-mark.png" alt="" width={52} height={52} className="h-11 w-11 object-contain sm:h-[52px] sm:w-[52px]" />
              <span className="font-serif text-2xl font-semibold tracking-tight">SignSense</span>
            </a>
            <nav aria-label="Footer navigation" className="grid grid-cols-2 gap-x-6 gap-y-3 sm:flex sm:flex-wrap sm:gap-6">
              <a href="/#features" className="link-underline hover:text-white">Platform</a>
              <a href="/#how" className="link-underline hover:text-white">How it works</a>
              <a href="/#use-case" className="link-underline hover:text-white">Use cases</a>
              <a href="/signs" className="link-underline hover:text-white">Sign dictionary</a>
              <a href="mailto:hello@signsense.app" className="link-underline hover:text-white">Contact</a>
            </nav>
            <p>© {CURRENT_YEAR} SignSense</p>
          </div>
        </div>

        {/* Oversized wordmark, cropped at the bottom edge */}
        <p
          ref={word}
          aria-hidden="true"
          className="pointer-events-none mt-10 select-none whitespace-nowrap text-center font-serif text-[22vw] font-semibold leading-[0.78] tracking-[-0.06em] text-white/[0.07]"
        >
          SignSense
        </p>
      </div>
    </footer>
  );
}

export default Footer;
