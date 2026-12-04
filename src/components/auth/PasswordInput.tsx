import { useState, type InputHTMLAttributes } from 'react';
import { Check, Eye, EyeOff, X } from 'lucide-react';
import { cn } from '@/utils/cn';
import { evaluatePasswordStrength } from '@/utils/authValidation';

interface PasswordInputProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'type'> {
  id: string;
  showStrength?: boolean;
}

const barColors = ['bg-slate-200', 'bg-danger', 'bg-warn', 'bg-brand', 'bg-ok'];
const labelColors = ['text-muted', 'text-danger', 'text-warn', 'text-brand', 'text-ok'];

export function PasswordInput({
  id,
  value = '',
  showStrength = false,
  className,
  ...rest
}: PasswordInputProps) {
  const [visible, setVisible] = useState(false);
  const strValue = typeof value === 'string' ? value : String(value);
  const strength = showStrength ? evaluatePasswordStrength(strValue) : null;

  return (
    <div>
      <div className="relative">
        <input
          id={id}
          type={visible ? 'text' : 'password'}
          value={value}
          className={cn('input pr-10', className)}
          {...rest}
        />
        <button
          type="button"
          onClick={() => setVisible((v) => !v)}
          aria-label={visible ? 'Hide password' : 'Show password'}
          className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-1 text-muted transition-colors hover:bg-slate-100 hover:text-ink"
        >
          {visible ? <EyeOff className="h-4 w-4" aria-hidden /> : <Eye className="h-4 w-4" aria-hidden />}
        </button>
      </div>

      {strength && strValue.length > 0 && (
        <div className="mt-2.5 space-y-2">
          <div className="flex items-center justify-between text-xs">
            <span className="text-muted">Password strength</span>
            <span className={cn('font-medium', labelColors[strength.score])}>{strength.label}</span>
          </div>
          <div className="grid grid-cols-4 gap-1.5" aria-hidden>
            {[1, 2, 3, 4].map((segment) => (
              <span
                key={segment}
                className={cn(
                  'h-1.5 rounded-full transition-colors',
                  strength.score >= segment ? barColors[strength.score] : 'bg-slate-200',
                )}
              />
            ))}
          </div>
          <ul className="grid grid-cols-1 gap-1 text-xs sm:grid-cols-2">
            {strength.rules.map((rule) => (
              <li
                key={rule.id}
                className={cn('flex items-center gap-1.5', rule.passed ? 'text-ok' : 'text-muted')}
              >
                {rule.passed ? <Check className="h-3.5 w-3.5 shrink-0" aria-hidden /> : <X className="h-3.5 w-3.5 shrink-0 text-slate-300" aria-hidden />}
                <span>{rule.label}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
