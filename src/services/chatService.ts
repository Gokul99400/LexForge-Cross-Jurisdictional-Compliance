import { requestJson } from './apiClient';

export type AssistantJurisdiction = 'India' | 'European Union' | 'Both jurisdictions';

export interface ChatCitation {
  provision_id: string;
  jurisdiction: string;
  document_name: string;
  authority: string;
  regulatory_category: string;
  document_type: string;
  act_identifier: string | null;
  provision_reference: string;
  exact_quotation: string;
  source_url: string;
  document_version: string;
  page_number: number | null;
  page_number_end: number | null;
  effective_date: string | null;
  effective_status: string;
  evidence_verification_status: string;
}

export interface ChatAnswer {
  direct_answer: string;
  relevant_provisions: string[];
  applicability: string;
  comparison: string | null;
  technical_implications: string[];
  assumptions: string[];
  missing_facts: string[];
  follow_up_questions: string[];
  citations: ChatCitation[];
  requires_human_review: boolean;
  retrieval_diagnostics: RetrievalDiagnostics | null;
}

export interface RetrievalDiagnostics {
  considered_provisions: number;
  keyword_results: number;
  vector_results: number;
  selected_provisions: number;
  jurisdictions_searched: string[];
  filters_applied: Record<string, string | null>;
  retrieval_duration_ms: number;
  retrieved_references: string[];
  topics: string[];
  inferred_jurisdictions: string[];
  data_categories: string[];
  purpose: string | null;
  missing_verified_jurisdictions: string[];
  unverified_documents_excluded: number;
  unknown_effective_date_count: number;
  not_yet_effective_count: number;
  expired_count: number;
  ranking_strategy: string;
  citation_validation_result: 'passed' | 'rejected' | 'not_run';
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  created_at: string;
  answer: ChatAnswer | null;
  retrieved_evidence_ids?: string[];
  model_configuration?: Record<string, unknown>;
  citation_verification_status: string;
}

export interface ChatConversation {
  id: string;
  title: string;
  jurisdictions: string[];
  document_id: string | null;
  legal_date: string | null;
  document_version: string | null;
  regulatory_category: string | null;
  updated_at: string;
  messages?: ChatMessage[];
}

export interface CorpusOption {
  id: string;
  jurisdiction: string;
  title: string;
  version: string;
  authority: string;
  regulatory_category: string;
  act_identifier: string | null;
  effective_from: string | null;
  effective_to: string | null;
}

export interface SendChatMessage {
  content: string;
  jurisdictions: string[];
  document_id: string | null;
  legal_date: string | null;
  document_version: string | null;
  regulatory_category: string | null;
}

export const chatService = {
  list: () => requestJson<ChatConversation[]>('/api/chat/conversations'),
  listCorpus: () => requestJson<CorpusOption[]>('/api/chat/corpus'),
  get: (id: string) => requestJson<ChatConversation>(`/api/chat/conversations/${id}`),
  create: (jurisdictions: string[], regulatoryCategory: string | null = null) =>
    requestJson<ChatConversation>('/api/chat/conversations', {
      method: 'POST',
      body: JSON.stringify({ jurisdictions, regulatory_category: regulatoryCategory }),
    }),
  remove: (id: string) =>
    requestJson<{ message: string }>(`/api/chat/conversations/${id}`, { method: 'DELETE' }),
  send: (id: string, message: SendChatMessage) =>
    requestJson<ChatMessage>(`/api/chat/conversations/${id}/messages`, {
      method: 'POST',
      body: JSON.stringify(message),
    }),
};
