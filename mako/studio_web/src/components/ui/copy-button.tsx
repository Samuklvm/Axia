import { useState } from 'react';
import { Check, Copy } from 'lucide-react';
import { Button, ButtonProps } from './button';

export function CopyButton({
  content,
  className,
  variant = 'ghost',
}: {
  content: string;
  className?: string;
  variant?: ButtonProps['variant'];
}) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(content || '');
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // clipboard blocked
    }
  };

  return (
    <Button
      variant={variant}
      size="icon"
      className={className}
      onClick={handleCopy}
      title={copied ? 'Copiado!' : 'Copiar'}
      aria-label={copied ? 'Copiado' : 'Copiar'}
    >
      {copied ? <Check className="h-4 w-4 text-emerald-400" /> : <Copy className="h-4 w-4" />}
    </Button>
  );
}
