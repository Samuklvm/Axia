import * as React from 'react';

export function TooltipProvider({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}

export function Tooltip({
  children,
}: {
  delayDuration?: number;
  children: React.ReactNode;
}) {
  return <span className="inline-flex items-center">{children}</span>;
}

export function TooltipTrigger({
  children,
}: {
  asChild?: boolean;
  children: React.ReactNode;
}) {
  return <>{children}</>;
}

export function TooltipContent({
  children,
}: {
  side?: string;
  children: React.ReactNode;
}) {
  return <span className="sr-only">{children}</span>;
}
