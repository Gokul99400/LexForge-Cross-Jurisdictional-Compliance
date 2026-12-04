import { useCallback, useEffect, useMemo, useState } from 'react';
import { Download, Eye, FileClock, FileSearch, ListTree, Loader2, Pencil, RefreshCw, ShieldCheck, Upload } from 'lucide-react';
import { Button } from '@/components/common/Button';
import { DataTable } from '@/components/common/DataTable';
import { Disclaimer } from '@/components/common/Disclaimer';
import { Field } from '@/components/common/FormControls';
import { JurisdictionBadge } from '@/components/common/JurisdictionBadge';
import { Modal } from '@/components/common/Modal';
import { PageHeader } from '@/components/common/PageHeader';
import { SearchFilter } from '@/components/common/SearchFilter';
import { StatCard } from '@/components/common/StatCard';
import { StatusBadge } from '@/components/common/StatusBadge';
import { ErrorState, LoadingState } from '@/components/common/States';
import { DocumentUploadModal, type UploadInput } from '@/components/common/DocumentUploadModal';
import { useAuth } from '@/hooks/useAuth';
import { useToast } from '@/hooks/useToast';
import {
  documentService,
  type DocumentAuditEvent,
  type DocumentList,
  type LegalCorpusDocument,
  type LegalDocumentDetail,
  type LegalProvisionRecord,
  type MetadataPatch,
  type ProcessingJob,
} from '@/services/documentService';

type ReviewAction = 'VERIFY' | 'REJECT' | 'CORRECTION' | 'ARCHIVE' | 'REPROCESS';
const statusOptions = ['UPLOADED', 'PROCESSING', 'PENDING_REVIEW', 'VERIFIED', 'REJECTED', 'FAILED', 'ARCHIVED'];

function documentDate(value: string | null) {
  return value ? new Date(`${value.slice(0, 10)}T00:00:00`).toLocaleDateString() : 'Not specified';
}

function formatBytes(size: number | null) {
  if (!size) return '—';
  return size < 1024 * 1024 ? `${Math.ceil(size / 1024)} KB` : `${(size / (1024 * 1024)).toFixed(1)} MB`;
}

export default function LegalCorpus() {
  const { user } = useAuth();
  const toast = useToast();
  const canManage = user?.role === 'ADMIN' || user?.role === 'LEGAL_REVIEWER';
  const [list, setList] = useState<DocumentList | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [jurisdiction, setJurisdiction] = useState('All');
  const [status, setStatus] = useState('All');
  const [page, setPage] = useState(1);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [detail, setDetail] = useState<LegalDocumentDetail | null>(null);
  const [detailBusy, setDetailBusy] = useState(false);
  const [chunks, setChunks] = useState<LegalProvisionRecord[] | null>(null);
  const [versions, setVersions] = useState<LegalDocumentDetail['document'][] | null>(null);
  const [reviewAction, setReviewAction] = useState<{ document: LegalCorpusDocument; action: ReviewAction } | null>(null);
  const [reviewComment, setReviewComment] = useState('');
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [edit, setEdit] = useState<MetadataPatch | null>(null);

  const reload = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const result = await documentService.list({
        q: search.trim() || undefined,
        jurisdiction: jurisdiction === 'All' ? undefined : jurisdiction,
        verification_status: canManage && status !== 'All' ? status : undefined,
        page,
      });
      setList(result);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not load legal documents.');
    } finally {
      setLoading(false);
    }
  }, [canManage, jurisdiction, page, search, status]);

  useEffect(() => { void reload(); }, [reload]);

  const visibleStatuses = useMemo(() => canManage
    ? ['All', ...statusOptions]
    : ['All'], [canManage]);

  const openDetail = async (document: LegalCorpusDocument) => {
    setDetailBusy(true);
    try {
      setDetail(await documentService.detail(document.id));
      setEdit(null);
    } catch (cause) {
      toast(cause instanceof Error ? cause.message : 'Could not load document details.');
    } finally {
      setDetailBusy(false);
    }
  };

  const showChunks = async (document: LegalCorpusDocument) => {
    try {
      setChunks(await documentService.chunks(document.id));
    } catch (cause) {
      toast(cause instanceof Error ? cause.message : 'Could not load extracted provisions.');
    }
  };

  const showVersions = async (document: LegalCorpusDocument) => {
    if (!document.act_identifier) {
      toast('This record has no Act or instrument identifier for version grouping.');
      return;
    }
    try {
      const result = await documentService.versions(document.jurisdiction, document.act_identifier);
      setVersions(result.versions);
    } catch (cause) {
      toast(cause instanceof Error ? cause.message : 'Could not load version history.');
    }
  };

  const performReviewAction = async () => {
    if (!reviewAction || busy) return;
    if (['REJECT', 'CORRECTION'].includes(reviewAction.action) && reviewComment.trim().length < 5) {
      toast('Enter a review reason of at least five characters.');
      return;
    }
    if (reviewAction.action === 'VERIFY' && !confirmed) {
      toast('Confirm that the official source and exact text were reviewed.');
      return;
    }
    setBusy(true);
    try {
      const { document, action } = reviewAction;
      if (action === 'VERIFY') await documentService.verify(document.id, reviewComment.trim());
      if (action === 'REJECT') await documentService.reject(document.id, reviewComment.trim());
      if (action === 'CORRECTION') await documentService.requestCorrection(document.id, reviewComment.trim());
      if (action === 'ARCHIVE') await documentService.archive(document.id, reviewComment.trim());
      if (action === 'REPROCESS') await documentService.reprocess(document.id);
      toast(action === 'VERIFY' ? 'Document verified and published to RAG retrieval.' : `Document action ${action.toLowerCase()} completed.`);
      setReviewAction(null);
      setReviewComment('');
      setConfirmed(false);
      await reload();
      if (detail?.document.id === document.id) await openDetail(document);
    } catch (cause) {
      toast(cause instanceof Error ? cause.message : 'The document action failed.');
    } finally {
      setBusy(false);
    }
  };

  const saveMetadata = async () => {
    if (!detail || !edit || busy) return;
    if (!edit.title?.trim() || !edit.source_url?.trim() || !edit.effective_from) {
      toast('Title, official source URL, and effective-from date are required.');
      return;
    }
    setBusy(true);
    try {
      await documentService.updateMetadata(detail.document.id, edit);
      toast('Metadata saved. The document returned to pending legal review.');
      setEdit(null);
      await reload();
      await openDetail({
        ...detail.document,
        provisions_count: detail.document.provisions.length,
      });
    } catch (cause) {
      toast(cause instanceof Error ? cause.message : 'Metadata could not be saved.');
    } finally {
      setBusy(false);
    }
  };

  const uploadDocuments = async ({ files, metadata }: UploadInput) => {
    const result = await documentService.upload(files, metadata);
    toast(`${result.results.length} document upload${result.results.length === 1 ? '' : 's'} queued for processing.`);
    await reload();
  };

  const columns = [
    {
      key: 'title',
      header: 'Legal source',
      sortValue: (document: LegalCorpusDocument) => document.title,
      render: (document: LegalCorpusDocument) => (
        <div className="max-w-sm">
          <p className="font-medium text-slate-900">{document.title}</p>
          <p className="meta">{document.authority} · {document.act_identifier ?? 'Identifier unavailable'}</p>
        </div>
      ),
    },
    {
      key: 'jurisdiction',
      header: 'Jurisdiction',
      sortValue: (document: LegalCorpusDocument) => document.jurisdiction,
      render: (document: LegalCorpusDocument) => <JurisdictionBadge name={document.jurisdiction} />,
    },
    {
      key: 'category',
      header: 'Framework / version',
      render: (document: LegalCorpusDocument) => <span className="text-xs">{document.regulatory_category} · {document.version}</span>,
    },
    {
      key: 'date',
      header: 'Effective',
      render: (document: LegalCorpusDocument) => <span className="text-xs">{documentDate(document.effective_from)}</span>,
    },
    {
      key: 'chunks',
      header: 'Provisions',
      sortValue: (document: LegalCorpusDocument) => document.provisions_count,
      render: (document: LegalCorpusDocument) => <span>{document.provisions_count}</span>,
    },
    {
      key: 'status',
      header: 'Lifecycle',
      sortValue: (document: LegalCorpusDocument) => document.verification_status,
      render: (document: LegalCorpusDocument) => <StatusBadge status={document.verification_status} />,
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (document: LegalCorpusDocument) => (
        <div className="flex flex-wrap gap-1">
          <Button size="sm" variant="ghost" aria-label={`View ${document.title}`} onClick={() => void openDetail(document)}><Eye className="h-4 w-4" /></Button>
          <Button size="sm" variant="ghost" aria-label={`View provisions of ${document.title}`} onClick={() => void showChunks(document)}><ListTree className="h-4 w-4" /></Button>
          {document.act_identifier && <Button size="sm" variant="ghost" aria-label={`View versions of ${document.title}`} onClick={() => void showVersions(document)}><FileClock className="h-4 w-4" /></Button>}
          {canManage && document.original_filename && <Button size="sm" variant="ghost" aria-label={`Download ${document.title}`} onClick={() => void documentService.download(document.id, document.original_filename ?? 'source-file').catch((cause: unknown) => toast(cause instanceof Error ? cause.message : 'Download failed.'))}><Download className="h-4 w-4" /></Button>}
          {canManage && document.verification_status === 'PENDING_REVIEW' && (
            <>
              <Button size="sm" variant="secondary" aria-label={`Verify ${document.title}`} onClick={() => { setReviewAction({ document, action: 'VERIFY' }); setReviewComment(''); setConfirmed(false); }}><ShieldCheck className="h-4 w-4" /></Button>
              <Button size="sm" variant="danger" aria-label={`Reject ${document.title}`} onClick={() => { setReviewAction({ document, action: 'REJECT' }); setReviewComment(''); setConfirmed(false); }}>Reject</Button>
              <Button size="sm" variant="ghost" aria-label={`Request correction for ${document.title}`} onClick={() => { setReviewAction({ document, action: 'CORRECTION' }); setReviewComment(''); setConfirmed(false); }}>Correction</Button>
            </>
          )}
          {canManage && document.verification_status === 'FAILED' && <Button size="sm" variant="secondary" aria-label={`Retry processing ${document.title}`} onClick={() => { setReviewAction({ document, action: 'REPROCESS' }); setReviewComment(''); setConfirmed(false); }}><RefreshCw className="h-4 w-4" /></Button>}
          {canManage && !['ARCHIVED', 'PROCESSING'].includes(document.verification_status) && <Button size="sm" variant="ghost" aria-label={`Archive ${document.title}`} onClick={() => { setReviewAction({ document, action: 'ARCHIVE' }); setReviewComment(''); setConfirmed(false); }}>Archive</Button>}
        </div>
      ),
    },
  ];

  if (loading && !list) return <LoadingState label="Loading verified legal sources" />;
  if (error && !list) return <ErrorState message={error} onRetry={() => void reload()} />;

  return (
    <>
      <PageHeader
        title={canManage ? 'Legal Corpus Management' : 'Verified Legal Corpus'}
        description={canManage
          ? 'Upload official sources, review extracted evidence, and manage immutable versions.'
          : 'Browse approved legal sources and provisions available to evidence-grounded analysis.'}
        actions={canManage ? <Button onClick={() => setUploadOpen(true)}><Upload className="h-4 w-4" /> Upload source</Button> : undefined}
      />
      {error && <div role="alert" className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">{error}</div>}
      <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard label="Documents" value={list?.total ?? 0} />
        <StatCard label="Verified" value={list?.status_counts.VERIFIED ?? 0} accent="ok" />
        <StatCard label="Pending review" value={list?.status_counts.PENDING_REVIEW ?? 0} accent="warn" />
        <StatCard label="Failed processing" value={list?.status_counts.FAILED ?? 0} accent="warn" />
      </div>
      <Disclaimer className="mb-4">
        Only VERIFIED documents and provisions are eligible for assistant retrieval. Uploaded text is not legal advice; reviewers must independently check the official source, version, exact wording, and effective status.
      </Disclaimer>
      <SearchFilter
        search={search}
        onSearch={(value) => { setSearch(value); setPage(1); }}
        placeholder="Search title, authority, Act identifier…"
        filters={[
          { id: 'document-jurisdiction', label: 'Jurisdiction', value: jurisdiction, options: ['India', 'European Union'], onChange: (value) => { setJurisdiction(value); setPage(1); } },
          ...(canManage ? [{ id: 'document-status', label: 'Lifecycle', value: status, options: visibleStatuses.slice(1), onChange: (value: string) => { setStatus(value); setPage(1); } }] : []),
        ]}
      />
      {loading && list && <div className="my-3 flex items-center gap-2 text-xs text-muted"><Loader2 className="h-4 w-4 animate-spin" /> Refreshing documents…</div>}
      <DataTable<LegalCorpusDocument>
        caption="Legal corpus documents"
        rows={list?.items ?? []}
        rowKey={(document) => document.id}
        emptyTitle="No legal sources match"
        columns={columns}
      />
      {list && list.total > list.page_size && (
        <div className="mt-4 flex items-center justify-between text-sm">
          <span className="text-muted">Page {page} of {Math.ceil(list.total / list.page_size)}</span>
          <div className="flex gap-2">
            <Button size="sm" variant="secondary" disabled={page <= 1} onClick={() => setPage((value) => value - 1)}>Previous</Button>
            <Button size="sm" variant="secondary" disabled={page * list.page_size >= list.total} onClick={() => setPage((value) => value + 1)}>Next</Button>
          </div>
        </div>
      )}

      {canManage && <DocumentUploadModal open={uploadOpen} onOpenChange={setUploadOpen} onSubmit={uploadDocuments} />}

      <Modal
        open={!!detail || detailBusy}
        onOpenChange={(open) => { if (!open) { setDetail(null); setEdit(null); } }}
        title={detail?.document.title ?? 'Loading document'}
        description="Source metadata, processing attempts, and review history."
        side="right"
        wide
      >
        {detailBusy && <LoadingState label="Loading document details" />}
        {detail && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <StatusBadge status={detail.document.verification_status} />
              {canManage && <Button size="sm" variant="secondary" onClick={() => setEdit({
                title: detail.document.title,
                source_url: detail.document.source_url,
                description: detail.document.description,
                authority: detail.document.authority,
                regulatory_category: detail.document.regulatory_category,
                document_type: detail.document.document_type,
                language: detail.document.language,
                publication_date: detail.document.publication_date,
                effective_from: detail.document.effective_from,
                effective_to: detail.document.effective_to,
              })}><Pencil className="h-4 w-4" /> Edit metadata</Button>}
            </div>
            {edit ? (
              <div className="space-y-3">
                <Field label="Title" required>{(id) => <input id={id} className="input" value={edit.title ?? ''} onChange={(event) => setEdit({ ...edit, title: event.target.value })} />}</Field>
                <Field label="Official source URL" required>{(id) => <input id={id} className="input" value={edit.source_url ?? ''} onChange={(event) => setEdit({ ...edit, source_url: event.target.value })} />}</Field>
                <div className="grid gap-3 sm:grid-cols-2">
                  <Field label="Authority">{(id) => <input id={id} className="input" value={edit.authority ?? ''} onChange={(event) => setEdit({ ...edit, authority: event.target.value })} />}</Field>
                  <Field label="Regulatory category">{(id) => <input id={id} className="input" value={edit.regulatory_category ?? ''} onChange={(event) => setEdit({ ...edit, regulatory_category: event.target.value })} />}</Field>
                  <Field label="Document type">{(id) => <input id={id} className="input" value={edit.document_type ?? ''} onChange={(event) => setEdit({ ...edit, document_type: event.target.value })} />}</Field>
                  <Field label="Language">{(id) => <input id={id} className="input" value={edit.language ?? ''} onChange={(event) => setEdit({ ...edit, language: event.target.value })} />}</Field>
                  <Field label="Publication date">{(id) => <input id={id} type="date" className="input" value={edit.publication_date ?? ''} onChange={(event) => setEdit({ ...edit, publication_date: event.target.value || null })} />}</Field>
                  <Field label="Effective from" required>{(id) => <input id={id} type="date" className="input" value={edit.effective_from ?? ''} onChange={(event) => setEdit({ ...edit, effective_from: event.target.value || null })} />}</Field>
                  <Field label="Effective to">{(id) => <input id={id} type="date" className="input" value={edit.effective_to ?? ''} onChange={(event) => setEdit({ ...edit, effective_to: event.target.value || null })} />}</Field>
                </div>
                <Field label="Description">{(id) => <textarea id={id} className="input min-h-20" value={edit.description ?? ''} onChange={(event) => setEdit({ ...edit, description: event.target.value })} />}</Field>
                <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setEdit(null)}>Cancel</Button><Button disabled={busy} onClick={() => void saveMetadata()}>{busy ? 'Saving…' : 'Save metadata'}</Button></div>
              </div>
            ) : (
              <dl className="grid gap-x-4 gap-y-3 text-sm sm:grid-cols-2">
                {([
                  ['Jurisdiction', detail.document.jurisdiction],
                  ['Authority', detail.document.authority],
                  ['Act / instrument', detail.document.act_identifier ?? 'Not recorded'],
                  ['Type / category', `${detail.document.document_type} · ${detail.document.regulatory_category}`],
                  ['Version', detail.document.version],
                  ['Language', detail.document.language],
                  ['Publication date', documentDate(detail.document.publication_date)],
                  ['Effective range', `${documentDate(detail.document.effective_from)} – ${documentDate(detail.document.effective_to)}`],
                  ['Original filename', detail.document.original_filename ?? 'Text submitted directly'],
                  ['File size', formatBytes(detail.document.file_size_bytes)],
                  ['Extracted provisions', String(detail.document.provisions.length)],
                  ['Verified at', detail.document.verified_at ? new Date(detail.document.verified_at).toLocaleString() : 'Not verified'],
                  ['Source URL', detail.document.source_url],
                  ['Description', detail.document.description || '—'],
                ] as const).map(([label, value]) => (
                  <div key={label} className={label === 'Source URL' || label === 'Description' ? 'sm:col-span-2' : ''}>
                    <dt className="meta">{label}</dt>
                    <dd className="mt-1 break-words">{label === 'Source URL' ? <a href={value} target="_blank" rel="noreferrer" className="text-indigo-700 underline">{value}</a> : value}</dd>
                  </div>
                ))}
              </dl>
            )}
            {canManage && (
              <>
                <section>
                  <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold"><FileSearch className="h-4 w-4" /> Processing attempts</h3>
                  {detail.jobs.length ? <ul className="space-y-2">{detail.jobs.map((job: ProcessingJob) => <li key={job.id} className="rounded-md border border-line p-3 text-xs"><div className="flex justify-between gap-3"><StatusBadge status={job.status} /><span>Attempt {job.attempt_count}</span></div>{job.error_message && <p className="mt-2 text-red-700">{job.error_message}</p>}<p className="meta mt-1">{new Date(job.created_at).toLocaleString()}</p></li>)}</ul> : <p className="text-sm text-muted">No file-processing job was created for this record.</p>}
                </section>
                <section>
                  <h3 className="mb-2 text-sm font-semibold">Append-only review and processing history</h3>
                  {detail.audit_events.length ? <ol className="space-y-2">{detail.audit_events.map((event: DocumentAuditEvent) => <li key={event.id} className="rounded-md border border-line p-3 text-xs"><div className="flex justify-between gap-3"><span className="font-medium">{event.action}</span><time className="meta">{new Date(event.created_at).toLocaleString()}</time></div>{event.comment && <p className="mt-2 text-slate-600">{event.comment}</p>}</li>)}</ol> : <p className="text-sm text-muted">No audit events recorded.</p>}
                </section>
              </>
            )}
          </div>
        )}
      </Modal>

      <Modal open={chunks !== null} onOpenChange={(open) => { if (!open) setChunks(null); }} title="Extracted provisions and chunks" description="Source text with extraction provenance; generated chunk references are not statutory section numbers." side="right" wide>
        {chunks?.length ? <div className="space-y-4">{chunks.map((chunk) => <article key={chunk.id} className="rounded-lg border border-line p-4"><div className="flex flex-wrap justify-between gap-2"><h3 className="text-sm font-semibold">{chunk.reference}</h3><span className="meta">{chunk.page_number ? `Page ${chunk.page_number}${chunk.page_number_end && chunk.page_number_end !== chunk.page_number ? `–${chunk.page_number_end}` : ''}` : 'Page not available'} · {chunk.verification_status}</span></div><p className="mt-3 whitespace-pre-wrap text-sm leading-6 text-slate-700">{chunk.text}</p></article>)}</div> : chunks && <p className="text-sm text-muted">No extracted provisions are available.</p>}
      </Modal>

      <Modal open={versions !== null} onOpenChange={(open) => { if (!open) setVersions(null); }} title="Document version history" description="Versions remain independently reviewable; only verified effective versions are retrievable." side="right">
        {versions?.length ? <ol className="space-y-3">{versions.map((document) => <li key={document.id} className="rounded-md border border-line p-3"><div className="flex items-center justify-between gap-3"><span className="font-medium">{document.version}</span><StatusBadge status={document.verification_status} /></div><p className="meta mt-2">Published {documentDate(document.publication_date)} · Effective {documentDate(document.effective_from)}</p><p className="mt-1 text-xs">{document.title}</p></li>)}</ol> : versions && <p className="text-sm text-muted">No accessible versions found.</p>}
      </Modal>

      <Modal
        open={reviewAction !== null}
        onOpenChange={(open) => { if (!open && !busy) setReviewAction(null); }}
        title={reviewAction ? `${reviewAction.action === 'CORRECTION' ? 'Request correction' : reviewAction.action.charAt(0) + reviewAction.action.slice(1).toLowerCase()} — ${reviewAction.document.title}` : 'Review action'}
        description="This action is recorded in the document audit history."
        footer={<><Button variant="secondary" disabled={busy} onClick={() => setReviewAction(null)}>Cancel</Button><Button variant={reviewAction?.action === 'REJECT' ? 'danger' : 'primary'} disabled={busy} onClick={() => void performReviewAction()}>{busy ? 'Working…' : 'Confirm action'}</Button></>}
      >
        {reviewAction?.action === 'VERIFY' && (
          <label className="mb-4 flex items-start gap-2 text-sm"><input type="checkbox" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} /><span>I verified the official source, exact extracted wording, document version, and effective dates.</span></label>
        )}
        {reviewAction && ['REJECT', 'CORRECTION', 'ARCHIVE'].includes(reviewAction.action) && (
          <Field label={reviewAction.action === 'ARCHIVE' ? 'Archive note (optional)' : 'Review reason'} required={reviewAction.action !== 'ARCHIVE'}>
            {(id) => <textarea id={id} className="input min-h-24" value={reviewComment} onChange={(event) => setReviewComment(event.target.value)} maxLength={2000} />}
          </Field>
        )}
        {reviewAction?.action === 'REPROCESS' && <p className="text-sm text-slate-600">Re-run private extraction and embedding for this failed source. Existing legal evidence is not published by retrying.</p>}
        {reviewAction?.action === 'ARCHIVE' && <p className="mt-3 text-sm text-slate-600">Archiving removes this version from future assistant retrieval without deleting its source, evidence, or audit history.</p>}
      </Modal>

      <p className="sr-only" aria-live="polite">{detailBusy ? 'Loading document details' : ''}</p>
    </>
  );
}
