"use client";

import React from "react";

type Variant = "primary" | "dark" | "secondary" | "ghost";
type Size = "sm" | "md";

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
}

const VARIANT_CLASSES: Record<Variant, string> = {
  primary: "bg-[#2563EB] text-white hover:bg-[#1D4ED8] border border-[#2563EB]",
  dark: "bg-zinc-950 text-white hover:bg-zinc-800 border border-zinc-950",
  secondary: "bg-white text-zinc-800 hover:bg-zinc-50 border border-zinc-200",
  ghost: "bg-transparent text-zinc-600 hover:bg-zinc-100 hover:text-zinc-950 border border-transparent",
};

const SIZE_CLASSES: Record<Size, string> = {
  sm: "h-9 px-3.5 gap-1.5",
  md: "h-10 px-4 gap-2",
};

export function Button({
  variant = "secondary",
  size = "sm",
  className = "",
  children,
  ...props
}: ButtonProps) {
  return (
    <button
      className={`type-body inline-flex items-center justify-center rounded-md font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB]/30 disabled:pointer-events-none disabled:opacity-50 ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}
