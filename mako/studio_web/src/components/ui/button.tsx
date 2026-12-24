import * as React from 'react';
import { cn } from '@/open-artifacts/lib/parseArtifactMessage';

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'default' | 'outline' | 'ghost' | 'link' | 'destructive';
  size?: 'default' | 'sm' | 'icon';
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = 'default', size = 'default', type = 'button', ...props }, ref) => {
    const variantClasses: Record<string, string> = {
      default: 'bg-[var(--accent)] text-white hover:bg-[var(--accent-hover)]',
      outline:
        'border border-[var(--border-light)] bg-[var(--bg-tertiary)] text-[var(--text-primary)] hover:bg-[var(--bg-hover)] hover:border-[var(--accent)]',
      ghost: 'bg-transparent text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]',
      link: 'bg-transparent text-[var(--accent)] hover:underline px-2',
      destructive: 'bg-red-600 text-white hover:bg-red-700',
    };

    const sizeClasses: Record<string, string> = {
      default: 'h-9 px-3 py-1.5 text-sm',
      sm: 'h-7 px-2.5 text-xs',
      icon: 'h-8 w-8 p-0',
    };

    return (
      <button
        ref={ref}
        type={type}
        className={cn(
          'inline-flex items-center justify-center gap-1.5 rounded-lg font-medium transition-colors disabled:opacity-45 disabled:pointer-events-none',
          variantClasses[variant] || variantClasses.default,
          sizeClasses[size] || sizeClasses.default,
          className,
        )}
        {...props}
      />
    );
  },
);
Button.displayName = 'Button';
