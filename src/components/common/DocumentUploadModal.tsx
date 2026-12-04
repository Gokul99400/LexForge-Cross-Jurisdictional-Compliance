import { useState } from 'react';
import { Loader2, Upload } from 'lucide-react';
import { Modal } from './Modal';
import { Button } from './Button';
import { Field } from './FormControls';
import { Disclaimer } from './Disclaimer';
import type { UploadMetadata } from '@/services/documentService';

export interface UploadInput {
  files: File[];
  metadata: UploadMetadata[];
}

const empty = {
  title: '',
  jurisdiction: '' as UploadMetadata['jurisdiction'] | '',
  source_url: '',
  version: '',
  authority: '',
  regulatory_category: '',
  document_type: '',
  act_identifier: '',
  description: '',
  language: 'English',
  publication_date: '',
  effective_from: '',
  effective_to: '',
};
const maxBytes = 20 * 1024 * 1024;
const accept = '.pdf,.docx,.txt,.html,.htm';

export function DocumentUploadModal({
  open,
  onOpenChange,
  onSubmit,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSubmit: (input: UploadInput) => Promise<void>;
}) {
  const [form, setForm] = useState(empty);
  const [files, setFiles] = useState<File[]>([]);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const update = (key: keyof typeof empty) => (event: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
    setForm((current) => ({ ...current, [key]: event.target.value }));
  };

  const submit = async () => {
    const nextErrors: Record<string, string> = {};
    if (!form.title.trim()) nextErrors.title = 'Enter the document title.';
    if (!form.jurisdiction) nextErrors.jurisdiction = 'Choose a jurisdiction.';
    if (!form.authority.trim()) nextErrors.authority = 'Enter the issuing authority.';
    if (!form.regulatory_category.trim()) nextErrors.regulatory_category = 'Enter the regulatory category.';
    if (!form.document_type.trim()) nextErrors.document_type = 'Enter the document type.';
    if (!form.act_identifier.trim()) nextErrors.act_identifier = 'Enter the official Act or instrument identifier.';
    if (!form.version.trim()) nextErrors.version = 'Enter the source version.';
    if (!form.source_url.trim() || !/^https?:\/\//i.test(form.source_url)) nextErrors.source_url = 'Enter the official HTTP(S) source URL.';
    if (!form.effective_from) nextErrors.effective_from = 'Enter the effective-from date.';
    if (form.effective_to && form.effective_from && form.effective_to < form.effective_from) {
      nextErrors.effective_to = 'The effective-to date must not precede the effective-from date.';
    }
    if (!files.length) nextErrors.files = 'Select at least one source file.';
    if (files.some((file) => file.size > maxBytes)) nextErrors.files = 'Each file must be 20 MB or smaller.';
    if (files.some((file) => !/\.(pdf|docx|txt|html?)$/i.test(file.name))) {
      nextErrors.files = 'Choose PDF, DOCX, TXT, or HTML files.';
    }
    setErrors(nextErrors);
    setError('');
    if (Object.keys(nextErrors).length) return;

    const metadata = files.map((file) => ({
      jurisdiction: form.jurisdiction as UploadMetadata['jurisdiction'],
      title: files.length === 1 ? form.title.trim() : `${form.title.trim()} — ${file.name}`,
      source_url: form.source_url.trim(),
      version: form.version.trim(),
      authority: form.authority.trim(),
      regulatory_category: form.regulatory_category.trim(),
      document_type: form.document_type.trim(),
      act_identifier: form.act_identifier.trim(),
      description: form.description.trim(),
      language: form.language.trim() || 'English',
      publication_date: form.publication_date || null,
      effective_from: form.effective_from,
      effective_to: form.effective_to || null,
    }));

    setBusy(true);
    try {
      await onSubmit({ files, metadata });
      setForm(empty);
      setFiles([]);
      onOpenChange(false);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Upload failed. Please try again.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      open={open}
      onOpenChange={(value) => { if (!busy) onOpenChange(value); }}
      title="Upload legal source"
      description="Add an authoritative source for private extraction and independent legal review."
      wide
      footer={(
        <>
          <Button variant="secondary" disabled={busy} onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button disabled={busy} onClick={() => void submit()}>
            {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />}
            {busy ? 'Uploading…' : `Upload ${files.length || ''} document${files.length === 1 ? '' : 's'}`}
          </Button>
        </>
      )}
    >
      <Disclaimer tone="warn" className="mb-4">
        Source files are privately stored and extracted text remains unavailable to legal-answer retrieval until an authorised reviewer verifies it. Scanned-only PDFs are reported as OCR-required; OCR is not enabled.
      </Disclaimer>
      {error && <div role="alert" className="mb-4 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error}</div>}
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <Field label="Document title" required error={errors.title}>
            {(id) => <input id={id} className="input" value={form.title} onChange={update('title')} maxLength={300} />}
          </Field>
        </div>
        <Field label="Jurisdiction" required error={errors.jurisdiction}>
          {(id) => (
            <select id={id} className="input" value={form.jurisdiction} onChange={update('jurisdiction')}>
              <option value="">Select…</option><option value="India">India</option><option value="European Union">European Union</option>
            </select>
          )}
        </Field>
        <Field label="Issuing authority" required error={errors.authority}>
          {(id) => <input id={id} className="input" value={form.authority} onChange={update('authority')} maxLength={200} />}
        </Field>
        <Field label="Regulatory category" required error={errors.regulatory_category}>
          {(id) => <input id={id} className="input" placeholder="e.g. Data protection" value={form.regulatory_category} onChange={update('regulatory_category')} maxLength={100} />}
        </Field>
        <Field label="Document type" required error={errors.document_type}>
          {(id) => <input id={id} className="input" placeholder="Act, Rules, Regulation, Guidance…" value={form.document_type} onChange={update('document_type')} maxLength={80} />}
        </Field>
        <Field label="Official Act / instrument identifier" required error={errors.act_identifier}>
          {(id) => <input id={id} className="input" value={form.act_identifier} onChange={update('act_identifier')} maxLength={160} />}
        </Field>
        <Field label="Version" required error={errors.version}>
          {(id) => <input id={id} className="input" placeholder="Official version or publication identifier" value={form.version} onChange={update('version')} maxLength={120} />}
        </Field>
        <div className="sm:col-span-2">
          <Field label="Official source URL" required error={errors.source_url}>
            {(id) => <input id={id} className="input" type="url" placeholder="https://" value={form.source_url} onChange={update('source_url')} />}
          </Field>
        </div>
        <Field label="Publication date">
          {(id) => <input id={id} type="date" className="input" value={form.publication_date} onChange={update('publication_date')} />}
        </Field>
        <Field label="Effective from" required error={errors.effective_from}>
          {(id) => <input id={id} type="date" className="input" value={form.effective_from} onChange={update('effective_from')} />}
        </Field>
        <Field label="Effective to (optional)" error={errors.effective_to}>
          {(id) => <input id={id} type="date" className="input" value={form.effective_to} onChange={update('effective_to')} />}
        </Field>
        <Field label="Source language">
          {(id) => <input id={id} className="input" value={form.language} onChange={update('language')} maxLength={40} />}
        </Field>
        <div className="sm:col-span-2">
          <Field label="Description (optional)">
            {(id) => <textarea id={id} className="input min-h-20" value={form.description} onChange={update('description')} maxLength={2000} />}
          </Field>
        </div>
        <div className="sm:col-span-2">
          <Field label="Source file" required error={errors.files} hint={files.length ? files.map((file) => `${file.name} (${Math.ceil(file.size / 1024)} KB)`).join(' · ') : 'PDF, DOCX, TXT, or HTML; maximum 20 MB.'}>
            {(id) => <input id={id} type="file" accept={accept} className="input file:mr-3 file:rounded file:border-0 file:bg-slate-100 file:px-2 file:py-1 file:text-xs" onChange={(event) => setFiles(Array.from(event.target.files ?? []))} />}
          </Field>
        </div>
      </div>
    </Modal>
  );
}
