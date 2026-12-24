import * as React from 'react';
import { cn } from '@/open-artifacts/lib/parseArtifactMessage';

export function Alert({
  variant = 'default',
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement> & { variant?: 'default' | 'destructive' }) {
  return (
    <div
      role="alert"
      className={cn(
        'relative w-full rounded-xl border p-4 text-sm flex flex-col gap-1.5',
        variant === 'destructive'
          ? 'border-red-500/40 bg-red-500/10 text-red-200'
          : 'border-[var(--border)] bg-[var(--bg-tertiary)] text-[var(--text-primary)]',
        className,
      )}
      {...props}
    />
  );
}

export function AlertTitle({ className, ...props }: React.HTMLAttributes<HTMLHeadingElement>) {
  return <h5 className={cn('font-semibold leading-none tracking-tight flex items-center gap-2', className)} {...props} />;
}

export function AlertDescription({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn('text-xs leading-relaxed opacity-90', className)} {...props} />;
}
