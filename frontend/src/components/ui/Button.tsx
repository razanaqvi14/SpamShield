import { forwardRef } from "react";
import { cn } from "@/lib/utils";

type Variant = "primary" | "secondary" | "quiet";

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: "sm" | "md";
}

const VARIANTS: Record<Variant, string> = {
  primary:
    "bg-ink text-paper hover:bg-ink-2 disabled:bg-ink/35 disabled:text-paper/90 border border-ink disabled:border-transparent",
  secondary:
    "border border-rule-strong bg-sheet text-ink hover:border-ink disabled:text-ink-3 disabled:hover:border-rule-strong",
  quiet:
    "border border-transparent text-ink-2 underline decoration-rule-strong underline-offset-4 hover:text-ink hover:decoration-ink disabled:text-ink-3 disabled:no-underline",
};

const SIZES = {
  sm: "h-8 px-3 text-[13px]",
  md: "h-10 px-4 text-[14px]",
};

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = "primary", size = "md", className, type = "button", ...props },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-[2px] font-medium whitespace-nowrap transition-colors duration-150",
        VARIANTS[variant],
        SIZES[size],
        className,
      )}
      {...props}
    />
  );
});
