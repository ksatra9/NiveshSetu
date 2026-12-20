import { forwardRef, type ButtonHTMLAttributes } from 'react';
import { cva, type VariantProps } from 'class-variance-authority';
import { clsx } from 'clsx';
import { twMerge } from 'tailwind-merge';

const buttonVariants = cva('inline-flex items-center justify-center rounded-lg font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 disabled:opacity-50', {
  variants: { variant: {
    default: 'bg-[var(--navy)] text-white',
    outline: 'bg-white text-[var(--navy)]',
  } },
  defaultVariants: { variant: 'outline' },
});

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & VariantProps<typeof buttonVariants>;
export const Button = forwardRef<HTMLButtonElement, ButtonProps>(({ className, variant, ...props }, ref) =>
  <button ref={ref} className={twMerge(clsx(buttonVariants({ variant }), className))} {...props} />);
Button.displayName = 'Button';
