import { useId, type ReactNode } from 'react';

export function Field({ label, required, error, hint, children }: { label: string; required?: boolean; error?: string; hint?: string; children: (id: string) => ReactNode }) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className="label">{label}{required && <span className="text-danger" aria-hidden> *</span>}</label>
      {children(id)}
      {hint && !error && <p className="meta mt-1">{hint}</p>}
      {error && <p className="mt-1 text-xs text-danger" role="alert">{error}</p>}
    </div>
  );
}

export function MultiSelect({ label, options, value, onChange, required, error }: { label: string; options: string[]; value: string[]; onChange: (v: string[]) => void; required?: boolean; error?: string }) {
  const toggle = (o: string) => onChange(value.includes(o) ? value.filter((x) => x !== o) : [...value, o]);
  return (
    <fieldset>
      <legend className="label">{label}{required && <span className="text-danger" aria-hidden> *</span>}</legend>
      <div className="flex flex-wrap gap-2">
        {options.map((o) => (
          <label key={o} className={`flex cursor-pointer items-center gap-2 rounded-md border px-2.5 py-1.5 text-sm has-[:focus-visible]:outline has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-brand ${value.includes(o) ? 'border-brand bg-blue-50 text-brand' : 'border-line bg-white'}`}>
            <input type="checkbox" className="sr-only" checked={value.includes(o)} onChange={() => toggle(o)} />{o}
          </label>
        ))}
      </div>
      {error && <p className="mt-1 text-xs text-danger" role="alert">{error}</p>}
    </fieldset>
  );
}
