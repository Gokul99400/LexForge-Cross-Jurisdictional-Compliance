import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ArrowUp, BookOpenCheck, CalendarDays, CheckCircle2, Clock3, ExternalLink,
  FileSearch2, LoaderCircle, MessageSquarePlus, Search, ShieldAlert, Trash2,
} from 'lucide-react';
import { Disclaimer, LEGAL_NOTE } from '@/components/common/Disclaimer';
import { chatService, type AssistantJurisdiction, type ChatConversation, type ChatMessage, type CorpusOption } from '@/services/chatService';
import type { FeatureInput } from '@/types';

const suggestedQuestions = [
  'What are the requirements for processing health data under GDPR?',
  'What conditions apply to international patient-data transfers?',
  'What data protection requirements should MediBridge consider in India?',
  'Compare the relevant GDPR and DPDP requirements.',
  'What technical safeguards should MediBridge implement?',
  'What information is missing to assess international doctor access?',
];

const jurisdictionOptions: AssistantJurisdiction[] = ['India', 'European Union', 'Both jurisdictions'];

function jurisdictionsFor(selection: AssistantJurisdiction): string[] {
  return selection === 'Both jurisdictions' ? ['India', 'European Union'] : [selection];
}

function createFeatureDraft(question: string): FeatureInput {
  const mentionsGermany = /\b(germany|german|doctor in germany)\b/i.test(question);
  return {
    productName: 'MediBridge International Healthcare',
    featureName: 'International Doctor Access',
    description: question,
    jurisdictions: ['India', 'European Union'],
    dataCategories: ['Patient identity', 'Medical history', 'Diagnosis', 'Prescriptions', 'Laboratory reports', 'Consultation records'],
    origin: 'India',
    destination: mentionsGermany ? 'Germany' : '',
    purpose: 'International medical consultation and continuity of healthcare',
    controller: 'MediBridge International Healthcare',
    processor: '',
    userRoles: ['Authorised doctor', 'Patient'],
    storageLocation: 'India',
    recipients: mentionsGermany ? ['Authorised doctors in Germany'] : [],
    retention: '',
    specialCategory: true,
  };
}

function CitationCard({ citation }: { citation: NonNullable<ChatMessage['answer']>['citations'][number] }) {
  return (
    <article className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-sm font-semibold text-slate-900">{citation.document_name}</p>
          <p className="mt-1 text-xs text-slate-500">{citation.jurisdiction} · {citation.provision_reference}{citation.page_number ? ` · p. ${citation.page_number}${citation.page_number_end && citation.page_number_end !== citation.page_number ? `–${citation.page_number_end}` : ''}` : ''}</p>
          <p className="mt-1 text-xs text-slate-500">{citation.authority} · {citation.document_type}{citation.act_identifier ? ` · ${citation.act_identifier}` : ''}</p>
        </div>
        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-700">
          <CheckCircle2 className="h-3.5 w-3.5" aria-hidden /> {citation.evidence_verification_status}
        </span>
      </div>
      <blockquote className="mt-3 border-l-2 border-indigo-300 pl-3 text-sm leading-6 text-slate-700">
        “{citation.exact_quotation}”
      </blockquote>
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
        <span>Version: {citation.document_version} · Effective: {citation.effective_date ?? citation.effective_status} · {citation.evidence_verification_status}</span>
        <a className="inline-flex items-center gap-1 font-medium text-indigo-700 hover:text-indigo-900" href={citation.source_url} target="_blank" rel="noreferrer">
          View source <ExternalLink className="h-3.5 w-3.5" aria-hidden />
        </a>
      </div>
    </article>
  );
}

function AnswerCard({ message, onRunAnalysis }: { message: ChatMessage; onRunAnalysis: () => void }) {
  const answer = message.answer;
  if (!answer) {
    return <div className="rounded-2xl rounded-tl-sm border border-slate-200 bg-white p-4 text-sm leading-6 text-slate-700">{message.content}</div>;
  }
  return (
    <div className="space-y-4">
      <section className="rounded-2xl rounded-tl-sm border border-indigo-100 bg-white p-5 shadow-sm">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <BookOpenCheck className="h-4 w-4 text-indigo-600" aria-hidden /> Evidence-grounded response
          </div>
          {answer.requires_human_review && <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-1 text-[11px] font-medium text-amber-800"><ShieldAlert className="h-3.5 w-3.5" aria-hidden /> Legal review recommended</span>}
        </div>
        <p className="mt-3 whitespace-pre-wrap text-sm leading-6 text-slate-700">{answer.direct_answer}</p>
        {answer.relevant_provisions.length > 0 && <AnswerList title="Relevant legal provisions" items={answer.relevant_provisions} />}
        {answer.applicability && <AnswerText title="Applicability" text={answer.applicability} />}
        {answer.comparison && <AnswerText title="Cross-jurisdiction comparison" text={answer.comparison} />}
        {answer.technical_implications.length > 0 && <AnswerList title="Technical implications" items={answer.technical_implications} />}
        {answer.assumptions.length > 0 && <AnswerList title="Assumptions" items={answer.assumptions} />}
        {answer.missing_facts.length > 0 && <AnswerList title="Missing facts and uncertainty" items={answer.missing_facts} />}
        {answer.follow_up_questions.length > 0 && <AnswerList title="Useful follow-up questions" items={answer.follow_up_questions} />}
        <RetrievalDiagnosticsPanel diagnostics={answer.retrieval_diagnostics} />
        <button type="button" className="mt-4 inline-flex items-center gap-2 rounded-md border border-indigo-200 px-3 py-2 text-xs font-semibold text-indigo-800 hover:bg-indigo-50" onClick={onRunAnalysis}>
          <FileSearch2 className="h-4 w-4" aria-hidden /> Run Full Regulatory Analysis
        </button>
      </section>
      {answer.citations.length > 0 && (
        <section className="space-y-2" aria-label="Verified legal citations">
          <h3 className="px-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Verified legal sources</h3>
          {answer.citations.map((citation) => <CitationCard key={citation.provision_id} citation={citation} />)}
        </section>
      )}
    </div>
  );
}

function AnswerList({ title, items }: { title: string; items: string[] }) {
  return <div className="mt-4"><h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">{title}</h3><ul className="mt-2 list-disc space-y-1 pl-5 text-sm leading-6 text-slate-700">{items.map((item, index) => <li key={`${title}-${index}`}>{item}</li>)}</ul></div>;
}

function AnswerText({ title, text }: { title: string; text: string }) {
  return <div className="mt-4"><h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">{title}</h3><p className="mt-2 text-sm leading-6 text-slate-700">{text}</p></div>;
}

function RetrievalDiagnosticsPanel({ diagnostics }: { diagnostics: NonNullable<ChatMessage['answer']>['retrieval_diagnostics'] }) {
  if (!diagnostics) return null;
  return (
    <details className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-xs text-slate-600">
      <summary className="cursor-pointer font-semibold text-slate-700">Retrieval diagnostics · developer view</summary>
      <dl className="mt-3 grid gap-x-6 gap-y-2 sm:grid-cols-2">
        <div><dt className="font-medium">Verified provisions considered</dt><dd>{diagnostics.considered_provisions}</dd></div>
        <div><dt className="font-medium">Keyword results</dt><dd>{diagnostics.keyword_results}</dd></div>
        <div><dt className="font-medium">Vector results</dt><dd>{diagnostics.vector_results}</dd></div>
        <div><dt className="font-medium">Selected provisions</dt><dd>{diagnostics.selected_provisions}</dd></div>
        <div><dt className="font-medium">Retrieval time</dt><dd>{diagnostics.retrieval_duration_ms} ms</dd></div>
        <div><dt className="font-medium">Citation validation</dt><dd>{diagnostics.citation_validation_result}</dd></div>
        <div><dt className="font-medium">Ranking</dt><dd>{diagnostics.ranking_strategy}</dd></div>
        <div className="sm:col-span-2">
          <dt className="font-medium">Jurisdictions searched</dt>
          <dd>{diagnostics.jurisdictions_searched.join(', ') || 'None'}</dd>
        </div>
        <div className="sm:col-span-2">
          <dt className="font-medium">Query understanding (not a legal applicability finding)</dt>
          <dd>
            Inferred jurisdictions: {diagnostics.inferred_jurisdictions.join(', ') || 'Not detected'} · Data: {diagnostics.data_categories.join(', ') || 'Not detected'} · Purpose: {diagnostics.purpose ?? 'Not detected'} · Topics: {diagnostics.topics.join(', ') || 'Not detected'}
          </dd>
        </div>
        <div className="sm:col-span-2">
          <dt className="font-medium">Filters</dt>
          <dd>{Object.entries(diagnostics.filters_applied).map(([key, value]) => `${key}: ${value ?? 'any'}`).join(' · ') || 'None'}</dd>
        </div>
        <div className="sm:col-span-2">
          <dt className="font-medium">Excluded / inapplicable evidence</dt>
          <dd>
            {diagnostics.unverified_documents_excluded} unverified document(s), {diagnostics.unknown_effective_date_count} unknown-date provision(s), {diagnostics.not_yet_effective_count} not-yet-effective provision(s), {diagnostics.expired_count} expired provision(s)
          </dd>
        </div>
        {diagnostics.missing_verified_jurisdictions.length > 0 && (
          <div className="sm:col-span-2">
            <dt className="font-medium">No verified documents found for</dt>
            <dd>{diagnostics.missing_verified_jurisdictions.join(', ')}</dd>
          </div>
        )}
        {diagnostics.retrieved_references.length > 0 && (
          <div className="sm:col-span-2">
            <dt className="font-medium">Retrieved references</dt>
            <dd><ul className="mt-1 list-disc pl-5">{diagnostics.retrieved_references.map((item) => <li key={item}>{item}</li>)}</ul></dd>
          </div>
        )}
      </dl>
    </details>
  );
}

export default function Assistant() {
  const navigate = useNavigate();
  const [conversations, setConversations] = useState<ChatConversation[]>([]);
  const [corpusOptions, setCorpusOptions] = useState<CorpusOption[]>([]);
  const [active, setActive] = useState<ChatConversation | null>(null);
  const [jurisdiction, setJurisdiction] = useState<AssistantJurisdiction>('Both jurisdictions');
  const [selectedDocumentId, setSelectedDocumentId] = useState('');
  const [legalDate, setLegalDate] = useState('');
  const [version, setVersion] = useState('');
  const [regulatoryCategory, setRegulatoryCategory] = useState('');
  const [query, setQuery] = useState('');
  const [search, setSearch] = useState('');
  const [loadingList, setLoadingList] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const bottomRef = useRef<HTMLDivElement>(null);
  const messages = active?.messages ?? [];

  const filteredConversations = useMemo(() => {
    const term = search.trim().toLowerCase();
    return term ? conversations.filter((conversation) => conversation.title.toLowerCase().includes(term)) : conversations;
  }, [conversations, search]);

  useEffect(() => {
    let mounted = true;
    chatService.list()
      .then((items) => { if (mounted) setConversations(items); })
      .catch((cause: unknown) => { if (mounted) setError(cause instanceof Error ? cause.message : 'Could not load conversation history.'); })
      .finally(() => { if (mounted) setLoadingList(false); });
    return () => { mounted = false; };
  }, []);

  useEffect(() => {
    chatService.listCorpus()
      .then(setCorpusOptions)
      .catch((cause: unknown) => setError(cause instanceof Error ? cause.message : 'Could not load verified corpus versions.'));
  }, []);

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }); }, [messages.length, sending]);

  const startConversation = async () => {
    setError('');
    try {
      const created = await chatService.create(jurisdictionsFor(jurisdiction), regulatoryCategory || null);
      setConversations((items) => [created, ...items]);
      setActive({ ...created, messages: [] });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not create a conversation.');
    }
  };

  const openConversation = async (conversation: ChatConversation) => {
    setError('');
    try {
      const detail = await chatService.get(conversation.id);
      setActive(detail);
      const selections = detail.jurisdictions.length === 2 ? 'Both jurisdictions' : detail.jurisdictions[0];
      if (jurisdictionOptions.includes(selections as AssistantJurisdiction)) setJurisdiction(selections as AssistantJurisdiction);
      setLegalDate(detail.legal_date ?? '');
      setSelectedDocumentId(detail.document_id ?? '');
      setVersion(detail.document_version ?? '');
      setRegulatoryCategory(detail.regulatory_category ?? '');
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not load this conversation.');
    }
  };

  const send = async (event?: FormEvent, suggested?: string) => {
    event?.preventDefault();
    const content = (suggested ?? query).trim();
    if (!content || sending) return;
    setSending(true);
    setError('');
    let conversation = active;
    try {
      if (!conversation) {
        conversation = await chatService.create(jurisdictionsFor(jurisdiction), regulatoryCategory || null);
        setActive({ ...conversation, messages: [] });
        setConversations((items) => [conversation as ChatConversation, ...items]);
      }
      const userMessage: ChatMessage = {
        id: `pending-${Date.now()}`, role: 'user', content, created_at: new Date().toISOString(),
        answer: null, citation_verification_status: 'pending',
      };
      setActive((current) => current && current.id === conversation?.id
        ? { ...current, messages: [...(current.messages ?? []), userMessage] } : current);
      setQuery('');
      const response = await chatService.send(conversation.id, {
        content,
        jurisdictions: jurisdictionsFor(jurisdiction),
        document_id: selectedDocumentId || null,
        legal_date: legalDate || null,
        document_version: version.trim() || null,
        regulatory_category: regulatoryCategory || null,
      });
      setActive((current) => current && current.id === conversation?.id
        ? {
          ...current,
          messages: [
            ...(current.messages ?? []).map((item) => item.id === userMessage.id ? { ...item, id: `sent-${item.id}` } : item),
            response,
          ],
        } : current);
      setConversations((items) => items.map((item) => item.id === conversation?.id
        ? { ...item, title: item.title === 'New conversation' ? content.slice(0, 80) : item.title, updated_at: response.created_at }
        : item).sort((a, b) => b.updated_at.localeCompare(a.updated_at)));
    } catch (cause) {
      setActive((current) => current && current.id === conversation?.id
        ? { ...current, messages: (current.messages ?? []).filter((item) => !item.id.startsWith('pending-')) } : current);
      setError(cause instanceof Error ? cause.message : 'The assistant could not complete this request.');
      setQuery(content);
    } finally {
      setSending(false);
    }
  };

  const removeConversation = async (conversation: ChatConversation) => {
    if (!window.confirm('Delete this conversation and its messages? This cannot be undone.')) return;
    setError('');
    try {
      await chatService.remove(conversation.id);
      setConversations((items) => items.filter((item) => item.id !== conversation.id));
      setActive((current) => current?.id === conversation.id ? null : current);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not delete the conversation.');
    }
  };

  const runAnalysis = (question: string) => {
    try {
      sessionStorage.setItem('lexforge-assistant-feature-draft', JSON.stringify(createFeatureDraft(question)));
      navigate('/feature-analysis');
    } catch {
      setError('Could not transfer the conversation details to Feature Analysis.');
    }
  };

  const clearConversation = () => {
    if (active) void removeConversation(active);
    else setActive(null);
  };

  return (
    <div className="grid min-h-[calc(100vh-9rem)] overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm lg:grid-cols-[270px_minmax(0,1fr)]">
      <aside className="flex max-h-64 flex-col border-b border-slate-200 bg-slate-50 lg:max-h-none lg:border-b-0 lg:border-r">
        <div className="p-4">
          <button type="button" onClick={() => void startConversation()} className="flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-700 px-3 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-800">
            <MessageSquarePlus className="h-4 w-4" aria-hidden /> New conversation
          </button>
          <label className="relative mt-3 block">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" aria-hidden />
            <input aria-label="Search conversations" className="w-full rounded-lg border border-slate-200 bg-white py-2 pl-9 pr-3 text-sm outline-none focus:border-indigo-400" placeholder="Search conversations" value={search} onChange={(event) => setSearch(event.target.value)} />
          </label>
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto px-3 pb-3">
          <h2 className="px-2 py-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">Recent conversations</h2>
          {loadingList && <p className="px-2 py-3 text-xs text-slate-500">Loading history…</p>}
          {!loadingList && filteredConversations.length === 0 && <p className="px-2 py-3 text-xs leading-5 text-slate-500">No conversations yet. Your conversation history is private to your account.</p>}
          <ul className="space-y-1">
            {filteredConversations.map((conversation) => (
              <li key={conversation.id} className={`group flex items-center gap-1 rounded-lg ${active?.id === conversation.id ? 'bg-indigo-100' : 'hover:bg-white'}`}>
                <button type="button" onClick={() => void openConversation(conversation)} className="min-w-0 flex-1 px-2.5 py-2 text-left">
                  <span className="block truncate text-xs font-medium text-slate-800">{conversation.title}</span>
                  <span className="mt-1 flex items-center gap-1 text-[10px] text-slate-500"><Clock3 className="h-3 w-3" aria-hidden />{new Date(conversation.updated_at).toLocaleDateString()}</span>
                </button>
                <button type="button" aria-label={`Delete ${conversation.title}`} title="Delete conversation" onClick={() => void removeConversation(conversation)} className="mr-1 rounded p-1.5 text-slate-400 opacity-0 hover:bg-red-50 hover:text-red-600 focus:opacity-100 group-hover:opacity-100"><Trash2 className="h-3.5 w-3.5" aria-hidden /></button>
              </li>
            ))}
          </ul>
        </div>
        <div className="hidden border-t border-slate-200 p-3 text-[11px] leading-5 text-slate-500 lg:block">From Legal Evidence to Engineering Decisions.</div>
      </aside>

      <section className="flex min-h-[36rem] min-w-0 flex-col">
        <header className="border-b border-slate-100 px-5 py-4 sm:px-7">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-indigo-600">LEXFORGE · LEGAL EVIDENCE</p>
              <h1 className="mt-1 text-xl font-semibold tracking-tight text-slate-900">LexForge AI Legal Assistant</h1>
              <p className="mt-1 max-w-2xl text-sm text-slate-500">Ask regulatory questions grounded in verified provisions from the approved legal corpus.</p>
            </div>
            {active && <button type="button" onClick={clearConversation} className="rounded-md px-2 py-1.5 text-xs font-medium text-slate-500 hover:bg-slate-100 hover:text-red-700"><Trash2 className="mr-1 inline h-3.5 w-3.5" aria-hidden /> Clear conversation</button>}
          </div>
          <div className="mt-4 grid gap-2 sm:grid-cols-3">
            <label className="text-[11px] font-medium text-slate-500">Jurisdiction
              <select value={jurisdiction} onChange={(event) => {
                const next = event.target.value as AssistantJurisdiction;
                setJurisdiction(next);
                const selected = corpusOptions.find((document) => document.id === selectedDocumentId);
                if (selected && !jurisdictionsFor(next).includes(selected.jurisdiction)) {
                  setSelectedDocumentId('');
                  setVersion('');
                }
                const availableCategories = corpusOptions
                  .filter((document) => jurisdictionsFor(next).includes(document.jurisdiction))
                  .map((document) => document.regulatory_category);
                if (regulatoryCategory && !availableCategories.includes(regulatoryCategory)) setRegulatoryCategory('');
              }} className="mt-1 w-full rounded-md border border-slate-200 bg-white px-2.5 py-2 text-xs text-slate-800">
                {jurisdictionOptions.map((option) => <option key={option}>{option}</option>)}
              </select>
            </label>
            <label className="text-[11px] font-medium text-slate-500">Applicable legal date
              <span className="relative mt-1 block"><CalendarDays className="absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" aria-hidden /><input type="date" value={legalDate} onChange={(event) => setLegalDate(event.target.value)} className="w-full rounded-md border border-slate-200 bg-white py-1.5 pl-8 pr-2 text-xs text-slate-800" /></span>
            </label>
            <label className="text-[11px] font-medium text-slate-500">Exact corpus version (optional)
              <input value={version} onChange={(event) => setVersion(event.target.value)} placeholder="Any verified version" className="mt-1 w-full rounded-md border border-slate-200 bg-white px-2.5 py-2 text-xs text-slate-800 placeholder:text-slate-400" />
            </label>
            <label className="text-[11px] font-medium text-slate-500">Legal framework (optional)
              <select value={regulatoryCategory} onChange={(event) => setRegulatoryCategory(event.target.value)} className="mt-1 w-full rounded-md border border-slate-200 bg-white px-2.5 py-2 text-xs text-slate-800">
                <option value="">All verified frameworks</option>
                {[...new Set(corpusOptions.filter((document) => jurisdictionsFor(jurisdiction).includes(document.jurisdiction)).map((document) => document.regulatory_category).filter(Boolean))].sort().map((category) => <option key={category} value={category}>{category}</option>)}
              </select>
            </label>
            <label className="text-[11px] font-medium text-slate-500 sm:col-span-3">Legal document (optional)
              <select value={selectedDocumentId} onChange={(event) => {
                const selected = corpusOptions.find((document) => document.id === event.target.value);
                setSelectedDocumentId(selected?.id ?? '');
                setVersion(selected?.version ?? '');
                setRegulatoryCategory(selected?.regulatory_category ?? '');
                if (selected) setJurisdiction(selected.jurisdiction as AssistantJurisdiction);
              }} className="mt-1 w-full rounded-md border border-slate-200 bg-white px-2.5 py-2 text-xs text-slate-800">
                <option value="">All verified documents</option>
                {corpusOptions.map((document) => <option key={document.id} value={document.id}>{document.jurisdiction} · {document.title} · {document.version}</option>)}
              </select>
            </label>
          </div>
        </header>

        <div className="min-h-0 flex-1 overflow-y-auto px-4 py-5 sm:px-7">
          <Disclaimer tone="warn" className="mb-5">{LEGAL_NOTE} Answers require verified provisions from the LexForge corpus. No statutory text is simulated in this interface.</Disclaimer>
          {error && <div role="alert" className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">{error}</div>}
          {messages.length === 0 ? (
            <div className="mx-auto max-w-3xl py-5">
              <div className="rounded-2xl border border-indigo-100 bg-gradient-to-br from-indigo-50 to-white p-5 sm:p-7">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-100 text-indigo-700"><BookOpenCheck className="h-5 w-5" aria-hidden /></div>
                <h2 className="mt-4 text-lg font-semibold text-slate-900">A legal question, grounded in evidence.</h2>
                <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-600">LexForge retrieves effective, verified statutory provisions before generating an answer. Each response separates legal text from interpretation and identifies uncertainty.</p>
              </div>
              <h2 className="mb-3 mt-6 text-xs font-semibold uppercase tracking-wider text-slate-500">Suggested questions</h2>
              <div className="grid gap-2 sm:grid-cols-2">
                {suggestedQuestions.map((question) => <button key={question} type="button" onClick={() => void send(undefined, question)} disabled={sending} className="rounded-lg border border-slate-200 bg-white p-3 text-left text-xs leading-5 text-slate-700 transition hover:border-indigo-300 hover:bg-indigo-50 disabled:opacity-60">{question}</button>)}
              </div>
            </div>
          ) : (
            <div className="mx-auto max-w-3xl space-y-6">
              {messages.map((message) => (
                <article key={message.id} className={message.role === 'user' ? 'ml-auto max-w-[88%]' : 'mr-auto w-full max-w-[96%]'}>
                  {message.role === 'user'
                    ? <div className="rounded-2xl rounded-tr-sm bg-indigo-700 px-4 py-3 text-sm leading-6 text-white">{message.content}</div>
                    : <AnswerCard message={message} onRunAnalysis={() => runAnalysis([...messages].reverse().find((item) => item.role === 'user')?.content ?? '')} />}
                </article>
              ))}
              {sending && <div className="flex items-center gap-2 text-xs text-slate-500"><LoaderCircle className="h-4 w-4 animate-spin text-indigo-600" aria-hidden /> Retrieving verified legal evidence…</div>}
              <div ref={bottomRef} />
            </div>
          )}
        </div>

        <form onSubmit={(event) => void send(event)} className="border-t border-slate-100 bg-white px-4 py-4 sm:px-7">
          <div className="mx-auto flex max-w-3xl items-end gap-2 rounded-xl border border-slate-300 bg-white p-2 shadow-sm focus-within:border-indigo-400 focus-within:ring-2 focus-within:ring-indigo-100">
            <textarea aria-label="Ask a legal question" rows={1} maxLength={4000} value={query} onChange={(event) => setQuery(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); void send(); } }} placeholder="Ask a legal or regulatory question…" className="max-h-32 min-h-10 flex-1 resize-y border-0 bg-transparent px-2 py-2 text-sm text-slate-800 outline-none placeholder:text-slate-400" />
            <button type="submit" disabled={sending || !query.trim()} aria-label="Send message" className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-indigo-700 text-white hover:bg-indigo-800 disabled:cursor-not-allowed disabled:bg-slate-300"><ArrowUp className="h-4 w-4" aria-hidden /></button>
          </div>
          <p className="mx-auto mt-2 max-w-3xl text-center text-[10px] text-slate-400">Do not submit real patient records or other sensitive personal data. AI output requires appropriate legal review.</p>
        </form>
      </section>
    </div>
  );
}
