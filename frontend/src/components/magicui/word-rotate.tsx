"use client";

import React, { useEffect, useState } from "react";
import { AnimatePresence, motion, HTMLMotionProps } from "framer-motion";
import { cn } from "@/lib/utils";
import {
  TextAnimate,
  AnimationType,
  SegmentType,
} from "@/components/magicui/text-animate";

export interface WordRotateProps {
  /**
   * List of words or phrases to rotate through
   */
  words: string[];
  /**
   * Duration in ms each word stays visible before rotating
   * @default 3000
   */
  duration?: number;
  /**
   * Custom Framer Motion props
   */
  framerProps?: HTMLMotionProps<"span">;
  /**
   * Class name for the rotating text
   */
  className?: string;
  /**
   * Class name for the outer container
   */
  containerClassName?: string;
  /**
   * Class name for each animated segment (character or word)
   */
  segmentClassName?: string;
  /**
   * Segmentation type for text animation ("character" | "word" | "line" | "text")
   * @default "character"
   */
  by?: SegmentType;
  /**
   * Animation preset
   * @default "blurInUp"
   */
  animation?: AnimationType;
  /**
   * Stagger delay between characters/words in seconds
   * @default 0.025
   */
  staggerDelay?: number;
  /**
   * Duration of each segment animation in seconds
   * @default 0.35
   */
  transitionDuration?: number;
  /**
   * Whether to automatically rotate through words
   * @default true
   */
  autoRotate?: boolean;
}

export function WordRotate({
  words,
  duration = 3000,
  framerProps,
  className,
  containerClassName,
  segmentClassName,
  by = "character",
  animation = "blurInUp",
  staggerDelay = 0.025,
  transitionDuration = 0.35,
  autoRotate = true,
}: WordRotateProps) {
  const [index, setIndex] = useState(0);

  useEffect(() => {
    if (!autoRotate || !words || words.length <= 1) return;

    const interval = setInterval(() => {
      setIndex((prevIndex) => (prevIndex + 1) % words.length);
    }, duration);

    return () => clearInterval(interval);
  }, [words, duration, autoRotate]);

  if (!words || words.length === 0) return null;

  const currentWord = words[index] || "";

  if (by === "text") {
    return (
      <span
        className={cn(
          "relative inline-flex items-center justify-center min-h-[1.2em] align-middle overflow-visible",
          containerClassName
        )}
      >
        <AnimatePresence mode="wait" initial={false}>
          <motion.span
            key={currentWord}
            initial={{ opacity: 0, filter: "blur(10px)", y: 24 }}
            animate={{ opacity: 1, filter: "blur(0px)", y: 0 }}
            exit={{ opacity: 0, filter: "blur(10px)", y: -24 }}
            transition={{
              duration: transitionDuration,
              ease: [0.16, 1, 0.3, 1],
            }}
            className={cn("inline-block whitespace-nowrap", className)}
            style={{
              willChange: "transform, opacity, filter",
            }}
            {...framerProps}
          >
            {currentWord}
          </motion.span>
        </AnimatePresence>
      </span>
    );
  }

  return (
    <span
      className={cn(
        "relative inline-flex items-center justify-center min-h-[1.2em] align-middle overflow-visible",
        containerClassName
      )}
    >
      <AnimatePresence mode="wait" initial={false}>
        <motion.span
          key={currentWord}
          className="inline-flex items-center justify-center"
          {...framerProps}
        >
          <TextAnimate
            by={by}
            animation={animation}
            duration={transitionDuration}
            staggerDelay={staggerDelay}
            className={className}
            segmentClassName={segmentClassName}
          >
            {currentWord}
          </TextAnimate>
        </motion.span>
      </AnimatePresence>
    </span>
  );
}

