"use client";
import React from "react";
import HeroAvatar from "@/components/hero-avatar";
import SplitReveal from "@/components/split-reveal";
import Magnetic from "@/components/magnetic";
import { gsap, useGSAP, MOTION_OK } from "@/components/motion";
import { SIGN_COUNT } from "@/components/sign-stats";

const FACTS = [
  [String(SIGN_COUNT), "signs ready to watch"],
  ["2", "open ISL datasets"],
  ["0", "sign-ups needed"],
];

function Hero() {
  const root = React.useRef<HTMLElement>(null);

  useGSAP(
    () => {
      const mm = gsap.matchMedia();
      mm.add(MOTION_OK, () => {
        // Entrance: the headline (SplitReveal) starts at once; everything else follows it in.
        gsap.timeline({ defaults: { ease: "expo.out", duration: 1.2 } })
          .from("[data-hero=badge]", { y: 16, autoAlpha: 0, duration: 0.8 }, 0.05)
          .from("[data-hero=lead]", { y: 24, autoAlpha: 0 }, 0.45)
          .from("[data-hero=cta] > *", { y: 20, autoAlpha: 0, stagger: 0.08 }, 0.6)
          .from("[data-hero=fact]", { y: 18, autoAlpha: 0, stagger: 0.07 }, 0.75)
          .from("[data-hero=avatar]", { y: 40, scale: 0.96, autoAlpha: 0, duration: 1.6 }, 0.2);

        // Scroll away: copy drifts up faster than the avatar, for a little depth.
        const st = { trigger: root.current, start: "top top", end: "bottom top", scrub: true };
        gsap.to("[data-hero=copy]", { yPercent: -12, autoAlpha: 0.2, ease: "none", scrollTrigger: st });
        gsap.to("[data-hero=avatar]", { yPercent: -5, ease: "none", scrollTrigger: { ...st } });
      });
      return () => mm.revert();
    },
    { scope: root }
  );

  return (
    <section ref={root} className="relative overflow-hidden bg-[linear-gradient(180deg,#e4f3ef_0%,#fbf8f1_85%)]">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 bg-[radial-gradient(rgba(12,31,34,0.07)_1px,transparent_1px)] [background-size:22px_22px] [mask-image:linear-gradient(to_bottom,black,transparent_70%)]"
      />
      <div className="relative mx-auto grid max-w-7xl items-center gap-14 px-5 pb-20 pt-32 sm:px-8 sm:pt-40 lg:grid-cols-[1.05fr_0.95fr] lg:gap-16 lg:pb-28">
        <div data-hero="copy">
          <a
            data-hero="badge"
            href="/signs"
            className="inline-flex items-center gap-2 rounded-full bg-white/80 py-1.5 pl-1.5 pr-4 text-sm font-bold text-ink/70 shadow-sm ring-1 ring-ink/10 backdrop-blur transition hover:ring-brand-500/40"
          >
            <span className="rounded-full bg-brand-500 px-2.5 py-0.5 text-xs text-white">New</span>
            {SIGN_COUNT} signs in the ISL dictionary <span aria-hidden="true">→</span>
          </a>
          <SplitReveal as="h1" onLoad delay={0.15} className="display mt-7 text-[3.1rem] sm:text-7xl lg:text-[5.25rem]">
            Sign freely.
            <br />
            <span className="text-brand-500">Be understood.</span>
          </SplitReveal>
          <p data-hero="lead" className="lead mt-6 max-w-xl">
            SignSense turns your Indian Sign Language into text and speech, and turns the other person&rsquo;s words into signs, shown by a 3D avatar.
          </p>
          <div data-hero="cta" className="mt-9 flex flex-col gap-3 sm:flex-row">
            <Magnetic>
              <a href="/demo" className="btn-primary w-full px-8">
                Try the full demo <span aria-hidden="true">→</span>
              </a>
            </Magnetic>
            <a href="#how" className="btn-secondary bg-white/70 px-8">
              See how it works
            </a>
          </div>
          <dl className="mt-12 grid max-w-lg grid-cols-3 gap-4 border-t border-ink/10 pt-7">
            {FACTS.map(([value, label]) => (
              <div key={label} data-hero="fact">
                <dt className="sr-only">{label}</dt>
                <dd>
                  <span className="block font-serif text-3xl font-semibold tracking-tight sm:text-4xl">{value}</span>
                  <span className="mt-1 block text-sm leading-5 text-ink/60">{label}</span>
                </dd>
              </div>
            ))}
          </dl>
        </div>

        <div data-hero="avatar">
          <HeroAvatar />
        </div>
      </div>
    </section>
  );
}

export default Hero;
