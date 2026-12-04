import { requestBlob, requestJson, requestText } from './apiClient';

export type CorpusJurisdiction = 'India' | 'European Union';
export type CorpusStatus =
  | 'UPLOADED'
  | 'PROCESSING'
  | 'PENDING_REVIEW'
  | 'VERIFIED'
  | 'REJECTED'
  | 'FAILED'
  | 'ARCHIVED';

export interface LegalCorpusDocument {
  id: string;
  jurisdiction: CorpusJurisdiction;
  title: string;
  source_url: string;
  version: string;
  effective_from: string | null;
  effective_to: string | null;
  description: string;
  authority: string;
  regulatory_category: string;
  document_type: string;
  act_identifier: string | null;
  publication_date: string | null;
  language: string;
  verification_status: CorpusStatus;
  original_filename: string | null;
  file_size_bytes: number | null;
  uploaded_at: string;
  verified_at: string | null;
  provisions_count: number;
}

export interface LegalProvisionRecord {
  id: string;
  reference: string;
  section: string | null;
  text: string;
  page_number: number | null;
  page_number_end: number | null;
  chunk_index: number | null;
  effective_from: string | null;
  effective_to: string | null;
  verification_status: CorpusStatus;
}

export interface ProcessingJob {
  id: string;
  document_id: string;
  status: 'QUEUED' | 'PROCESSING' | 'COMPLETED' | 'FAILED';
  attempt_count: number;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface DocumentAuditEvent {
  id: string;
  actor_id: string | null;
  action: string;
  previous_status: string | null;
  new_status: string | null;
  comment: string | null;
  details: Record<string, unknown>;
  created_at: string;
}

export interface LegalDocumentDetail {
  document: Omit<LegalCorpusDocument, 'provisions_count'> & { provisions: LegalProvisionRecord[] };
  jobs: ProcessingJob[];
  audit_events: DocumentAuditEvent[];
}

export interface DocumentList {
  items: LegalCorpusDocument[];
  total: number;
  page: number;
  page_size: number;
  status_counts: Record<string, number>;
}

export interface UploadMetadata {
  jurisdiction: CorpusJurisdiction;
  title: string;
  source_url: string;
  version: string;
  authority: string;
  regulatory_category: string;
  document_type: string;
  act_identifier: string;
  description: string;
  language: string;
  publication_date: string | null;
  effective_from: string;
  effective_to: string | null;
}

export interface DocumentUploadResult {
  document: LegalDocumentDetail['document'];
  job: ProcessingJob;
}

export interface DocumentUploadResponse {
  results: DocumentUploadResult[];
}

export interface DocumentListFilters {
  q?: string;
  jurisdiction?: string;
  verification_status?: string;
  page?: number;
  page_size?: number;
}

export interface MetadataPatch {
  title?: string;
  source_url?: string;
  description?: string;
  authority?: string;
  regulatory_category?: string;
  document_type?: string;
  language?: string;
  publication_date?: string | null;
  effective_from?: string | null;
  effective_to?: string | null;
}

function documentPath(id: string) {
  return `/api/legal-corpus/documents/${encodeURIComponent(id)}`;
}

export const documentService = {
  list(filters: DocumentListFilters = {}) {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([key, value]) => {
      if (value !== undefined && value !== '') params.set(key, String(value));
    });
    return requestJson<DocumentList>(`/api/legal-corpus/documents?${params.toString()}`);
  },

  detail: (id: string) => requestJson<LegalDocumentDetail>(documentPath(id)),
  chunks: (id: string) => requestJson<LegalProvisionRecord[]>(`${documentPath(id)}/chunks`),
  versions: (jurisdiction: CorpusJurisdiction, actIdentifier: string) => {
    const params = new URLSearchParams({ jurisdiction, act_identifier: actIdentifier });
    return requestJson<{ act_identifier: string; versions: LegalDocumentDetail['document'][] }>(
      `/api/legal-corpus/documents/versions?${params.toString()}`,
    );
  },

  upload(files: File[], metadata: UploadMetadata[]) {
    const formData = new FormData();
    files.forEach((file) => formData.append('files', file));
    formData.append('metadata', JSON.stringify(metadata));
    return requestJson<DocumentUploadResponse>('/api/legal-corpus/documents/upload', {
      method: 'POST',
      body: formData,
    });
  },

  verify(id: string, comment: string) {
    return requestJson<LegalDocumentDetail['document']>(`${documentPath(id)}/verify`, {
      method: 'POST',
      body: JSON.stringify({ confirm_official_source_and_exact_text_reviewed: true, comment }),
    });
  },

  reject(id: string, comment: string) {
    return requestJson<LegalDocumentDetail['document']>(`${documentPath(id)}/reject`, {
      method: 'POST',
      body: JSON.stringify({ comment }),
    });
  },

  requestCorrection(id: string, comment: string) {
    return requestJson<LegalDocumentDetail['document']>(`${documentPath(id)}/request-correction`, {
      method: 'POST',
      body: JSON.stringify({ comment }),
    });
  },

  archive(id: string, comment: string) {
    return requestJson<LegalDocumentDetail['document']>(`${documentPath(id)}/archive`, {
      method: 'POST',
      body: JSON.stringify({ comment }),
    });
  },

  reprocess: (id: string) =>
    requestJson<DocumentUploadResult>(`${documentPath(id)}/reprocess`, { method: 'POST' }),

  updateMetadata: (id: string, patch: MetadataPatch) =>
    requestJson<LegalDocumentDetail['document']>(documentPath(id), {
      method: 'PATCH',
      body: JSON.stringify(patch),
    }),

  jobs: (id: string) => requestJson<ProcessingJob[]>(`${documentPath(id)}/jobs`),
  extractedText: (id: string) => requestText(`${documentPath(id)}/text`),

  async download(id: string, filename: string) {
    const blob = await requestBlob(`${documentPath(id)}/download`);
    const url = URL.createObjectURL(blob);
    const anchor = window.document.createElement('a');
    anchor.href = url;
    anchor.download = filename;
    anchor.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  },
};
