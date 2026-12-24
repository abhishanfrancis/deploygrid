import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import type { ComponentProps } from "react";

// DeployGrid adaptation of the shadcn/ui Button.
const variants = cva("button", {
  variants: {
    variant: {
      default: "primary",
      outline: "outline-button",
      ghost: "ghost",
      destructive: "destructive",
    },
    size: { default: "", sm: "small", lg: "large" },
  },
  defaultVariants: { variant: "default", size: "default" },
});
export function Button({
  asChild = false,
  variant,
  size,
  className,
  ...props
}: ComponentProps<"button"> &
  VariantProps<typeof variants> & { asChild?: boolean }) {
  const Component = asChild ? Slot : "button";
  return (
    <Component className={variants({ variant, size, className })} {...props} />
  );
}
