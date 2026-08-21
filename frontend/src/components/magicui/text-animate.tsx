"use client";

import React, { ElementType, useEffect, useRef } from "react";
import {
  motion,
  MotionProps,
  useAnimation,
  useInView,
  Variants,
} from "framer-motion";
import { cn } from "@/lib/utils";

export type AnimationType =
  | "fadeIn"
  | "blurIn"
  | "blurInUp"
  | "blurInDown"
  | "slideUp"
  | "slideDown"
  | "slideLeft"
  | "slideRight"
  | "scaleUp"
  | "scaleDown";

export type SegmentType = "character" | "word" | "line" | "text";

export interface TextAnimateProps extends Omit<MotionProps, "children"> {
  /**
   * The text content to animate
   */
  children: string;
  /**
   * How to segment the text ("character" | "word" | "line" | "text")
   * @default "character"
   */
  by?: SegmentType;
  /**
   * The animation preset to apply
   * @default "blurInUp"
   */
  animation?: AnimationType;
  /**
   * Initial delay in seconds before animation begins
   * @default 0
   */
  delay?: number;
  /**
   * Duration of each segment's transition in seconds
   * @default 0.35
   */
  duration?: number;
  /**
   * Delay between subsequent segment animations in seconds
   * @default 0.025
   */
  staggerDelay?: number;
  /**
   * CSS class applied to the outer container
   */
  className?: string;
  /**
   * CSS class applied to each individual animated segment
   */
  segmentClassName?: string;
  /**
   * HTML tag / component to render container as
   * @default "span"
   */
  as?: ElementType;
  /**
   * Custom Framer Motion variants
   */
  variants?: Variants;
  /**
   * Only trigger animation when scrolled into viewport
   * @default false
   */
  startOnView?: boolean;
  /**
   * When startOnView is true, only animate once
   * @default true
   */
  once?: boolean;
}

const defaultVariants: Record<AnimationType, Variants> = {
  fadeIn: {
    initial: { opacity: 0 },
    animate: { opacity: 1 },
    exit: { opacity: 0 },
  },
  blurIn: {
    initial: { opacity: 0, filter: "blur(12px)" },
    animate: { opacity: 1, filter: "blur(0px)" },
    exit: { opacity: 0, filter: "blur(12px)" },
  },
  blurInUp: {
    initial: { opacity: 0, filter: "blur(10px)", y: 24 },
    animate: { opacity: 1, filter: "blur(0px)", y: 0 },
    exit: { opacity: 0, filter: "blur(10px)", y: -24 },
  },
  blurInDown: {
    initial: { opacity: 0, filter: "blur(10px)", y: -24 },
    animate: { opacity: 1, filter: "blur(0px)", y: 0 },
    exit: { opacity: 0, filter: "blur(10px)", y: 24 },
  },
  slideUp: {
    initial: { opacity: 0, y: 24 },
    animate: { opacity: 1, y: 0 },
    exit: { opacity: 0, y: -24 },
  },
  slideDown: {
    initial: { opacity: 0, y: -24 },
    animate: { opacity: 1, y: 0 },
    exit: { opacity: 0, y: 24 },
  },
  slideLeft: {
    initial: { opacity: 0, x: -24 },
    animate: { opacity: 1, x: 0 },
    exit: { opacity: 0, x: 24 },
  },
  slideRight: {
    initial: { opacity: 0, x: 24 },
    animate: { opacity: 1, x: 0 },
    exit: { opacity: 0, x: -24 },
  },
  scaleUp: {
    initial: { opacity: 0, scale: 0.8, filter: "blur(6px)" },
    animate: { opacity: 1, scale: 1, filter: "blur(0px)" },
    exit: { opacity: 0, scale: 0.8, filter: "blur(6px)" },
  },
  scaleDown: {
    initial: { opacity: 0, scale: 1.2, filter: "blur(6px)" },
    animate: { opacity: 1, scale: 1, filter: "blur(0px)" },
    exit: { opacity: 0, scale: 1.2, filter: "blur(6px)" },
  },
};

export function TextAnimate({
  children,
  by = "character",
  animation = "blurInUp",
  delay = 0,
  duration = 0.35,
  staggerDelay = 0.025,
  className,
  segmentClassName,
  as: Component = "span",
  variants,
  startOnView = false,
  once = true,
  ...props
}: TextAnimateProps) {
  const activeVariants = variants || defaultVariants[animation] || defaultVariants.blurInUp;
  const containerRef = useRef<HTMLDivElement>(null);
  const isInView = useInView(containerRef, { once, amount: 0.3 });
  const controls = useAnimation();

  useEffect(() => {
    if (!startOnView) return;
    if (isInView) {
      controls.start("animate");
    } else if (!once) {
      controls.start("initial");
    }
  }, [isInView, startOnView, once, controls]);

  const animationState = startOnView ? controls : "animate";

  if (typeof children !== "string") {
    return (
      <Component className={className} {...props}>
        {children}
      </Component>
    );
  }

  // Detect gradient styling to propagate to individual segments
  const isGradient = Boolean(className?.includes("bg-clip-text") || className?.includes("text-transparent"));
  const effectiveSegmentClass = cn(
    segmentClassName,
    isGradient && !segmentClassName ? className : undefined
  );
  const containerClass = isGradient && !segmentClassName
    ? className?.replace(/bg-gradient-[^\s]+/g, "").replace(/bg-clip-text/g, "").replace(/text-transparent/g, "").replace(/from-[^\s]+/g, "").replace(/to-[^\s]+/g, "").replace(/via-[^\s]+/g, "").trim()
    : className;

  // CHARACTER LEVEL SEGMENTATION (word-wrapped to prevent mid-word layout line breaks)
  if (by === "character") {
    const words = children.split(" ");
    let globalCharIndex = 0;

    return (
      <Component
        ref={containerRef}
        className={cn("inline-flex flex-wrap items-center justify-center", containerClass)}
        {...props}
      >
        {words.map((word, wordIdx) => {
          const chars = Array.from(word);
          return (
            <span
              key={`word-${wordIdx}`}
              className={cn("inline-block whitespace-nowrap", isGradient ? effectiveSegmentClass : undefined)}
            >
              {chars.map((char, charIdx) => {
                const index = globalCharIndex++;
                return (
                  <motion.span
                    key={`char-${wordIdx}-${charIdx}`}
                    variants={activeVariants}
                    initial="initial"
                    animate={animationState}
                    exit="exit"
                    transition={{
                      duration,
                      delay: delay + index * staggerDelay,
                      ease: [0.16, 1, 0.3, 1],
                    }}
                    className={cn("inline-block", !isGradient ? effectiveSegmentClass : undefined)}
                    style={{
                      willChange: "transform, opacity, filter",
                    }}
                  >
                    {char}
                  </motion.span>
                );
              })}
              {wordIdx < words.length - 1 && (
                <span className="inline-block">&nbsp;</span>
              )}
            </span>
          );
        })}
      </Component>
    );
  }

  // WORD LEVEL SEGMENTATION
  if (by === "word") {
    const words = children.split(" ");

    return (
      <Component
        ref={containerRef}
        className={cn("inline-flex flex-wrap items-center justify-center", containerClass)}
        {...props}
      >
        {words.map((word, index) => (
          <React.Fragment key={`word-${index}`}>
            <motion.span
              variants={activeVariants}
              initial="initial"
              animate={animationState}
              exit="exit"
              transition={{
                duration,
                delay: delay + index * staggerDelay,
                ease: [0.16, 1, 0.3, 1],
              }}
              className={cn("inline-block whitespace-nowrap", effectiveSegmentClass)}
              style={{
                willChange: "transform, opacity, filter",
              }}
            >
              {word}
            </motion.span>
            {index < words.length - 1 && (
              <span className="inline-block">&nbsp;</span>
            )}
          </React.Fragment>
        ))}
      </Component>
    );
  }

  // LINE LEVEL SEGMENTATION
  if (by === "line") {
    const lines = children.split("\n");

    return (
      <Component
        ref={containerRef}
        className={cn("block", className)}
        {...props}
      >
        {lines.map((line, index) => (
          <motion.span
            key={`line-${index}`}
            variants={activeVariants}
            initial="initial"
            animate={animationState}
            exit="exit"
            transition={{
              duration,
              delay: delay + index * staggerDelay,
              ease: [0.16, 1, 0.3, 1],
            }}
            className={cn("block", segmentClassName)}
            style={{
              willChange: "transform, opacity, filter",
            }}
          >
            {line}
          </motion.span>
        ))}
      </Component>
    );
  }

  // FULL TEXT SEGMENTATION (whole unit)
  return (
    <Component
      ref={containerRef}
      className={cn("inline-block", className)}
      {...props}
    >
      <motion.span
        variants={activeVariants}
        initial="initial"
        animate={animationState}
        exit="exit"
        transition={{
          duration,
          delay,
          ease: [0.16, 1, 0.3, 1],
        }}
        className={cn("inline-block", segmentClassName)}
        style={{
          willChange: "transform, opacity, filter",
        }}
      >
        {children}
      </motion.span>
    </Component>
  );
}
