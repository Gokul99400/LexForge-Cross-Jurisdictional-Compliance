import { useState } from 'react';
import { PageHeader } from '@/components/common/PageHeader';
import { Button } from '@/components/common/Button';
import { Field } from '@/components/common/FormControls';
import { Tabs } from '@/components/common/Tabs';
import { Disclaimer, LEGAL_NOTE } from '@/components/common/Disclaimer';
import { useAuth } from '@/hooks/useAuth';
import { useToast } from '@/hooks/useToast';
import { formatUserRole } from '@/utils/user';

const tabs = ['Workspace', 'User profile', 'Legal corpus', 'Analysis', 'Notifications', 'AI configuration', 'About'];
const Toggle = ({ label, defaultChecked }: { label: string; defaultChecked?: boolean }) => <label className="flex items-center justify-between gap-4 py-2 text-sm">{label}<input type="checkbox" defaultChecked={defaultChecked} className="h-4 w-4 accent-brand" /></label>;

export default function Settings() {
  const [tab, setTab] = useState(tabs[0]);
  const { user } = useAuth();
  const toast = useToast();
  const save = () => toast('Preferences saved for this session');
  return (
    <>
      <PageHeader title="Settings" description="Configure your regulatory workspace and review account configuration." />
      <Tabs tabs={tabs} active={tab} onChange={setTab} />
      <div className="card max-w-2xl space-y-4 p-5">
        {tab === 'Workspace' && <><Field label="Workspace name">{(id) => <input id={id} className="input" defaultValue={user?.organisation ?? 'MediBridge Healthcare'} />}</Field><Field label="Primary jurisdictions">{(id) => <input id={id} className="input" defaultValue="India, European Union" />}</Field></>}
        {tab === 'User profile' && (
          <>
            <Field label="Full name">{(id) => <input id={id} className="input" value={user?.full_name ?? ''} readOnly disabled />}</Field>
            <Field label="Work email">{(id) => <input id={id} className="input" value={user?.email ?? ''} readOnly disabled />}</Field>
            <Field label="Organisation">{(id) => <input id={id} className="input" value={user?.organisation ?? ''} readOnly disabled />}</Field>
            <Field label="Assigned role">{(id) => <input id={id} className="input" value={formatUserRole(user?.role)} readOnly disabled />}</Field>
          </>
        )}
        {tab === 'Legal corpus' && <><Toggle label="Require source URL for every document" defaultChecked /><Toggle label="Flag documents without a confirmed version" defaultChecked /></>}
        {tab === 'Analysis' && <><Toggle label="Require human review before reports are final" defaultChecked /><Toggle label="Show example-issue labels on findings" defaultChecked /></>}
        {tab === 'Notifications' && <><Toggle label="Pending legal reviews" defaultChecked /><Toggle label="Rejected quotations" defaultChecked /><Toggle label="Weekly summary" /></>}
        {tab === 'AI configuration' && (
          <>
            <Disclaimer tone="warn">Stage 2 connects FastAPI + PostgreSQL authentication. The Stage 3 RAG pipeline (pgvector statutory retrieval + server-side Gemini orchestration) is prepared via backend extension points and not active yet.</Disclaimer>
            <dl className="grid grid-cols-2 gap-3 text-sm"><div><dt className="meta">Model provider</dt><dd>Reserved server-side (Gemini)</dd></div><div><dt className="meta">Backend</dt><dd>FastAPI + PostgreSQL (Auth active)</dd></div><div><dt className="meta">Credentials</dt><dd>Managed server-side only</dd></div><div><dt className="meta">RAG status</dt><dd>Stage 3 extension points ready</dd></div></dl>
          </>
        )}
        {tab === 'About' && <><h2 className="h-section">LexForge — Cross-Jurisdictional Regulatory Conflict Resolver</h2><p className="text-sm text-muted">From Legal Evidence to Engineering Decisions. MediBridge Healthcare edition, Stage 2 (Authentication &amp; Backend Foundation).</p><Disclaimer>{LEGAL_NOTE}</Disclaimer></>}
        {tab !== 'AI configuration' && tab !== 'About' && tab !== 'User profile' && <div className="flex justify-end"><Button onClick={save}>Save changes</Button></div>}
      </div>
    </>
  );
}
