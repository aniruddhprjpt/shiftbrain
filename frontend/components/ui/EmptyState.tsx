export function EmptyState({ title, body, action }: { title: string; body: string; action?: React.ReactNode }) {
  return (
    <div className="card flex flex-col items-center px-6 py-14 text-center">
      <svg width="120" height="88" viewBox="0 0 120 88" fill="none" aria-hidden="true" className="mb-6">
        <rect x="8" y="12" width="104" height="68" rx="10" fill="#EFEEFF" />
        <rect x="20" y="26" width="24" height="10" rx="5" fill="#6C63FF" opacity=".85" />
        <rect x="48" y="26" width="32" height="10" rx="5" fill="#22C55E" opacity=".6" />
        <rect x="20" y="42" width="40" height="10" rx="5" fill="#F59E0B" opacity=".6" />
        <rect x="64" y="42" width="24" height="10" rx="5" fill="#6C63FF" opacity=".4" />
        <rect x="20" y="58" width="28" height="10" rx="5" fill="#6C63FF" opacity=".25" />
        <circle cx="98" cy="16" r="12" fill="#fff" stroke="#6C63FF" strokeWidth="2" />
        <path d="M98 11v10M93 16h10" stroke="#6C63FF" strokeWidth="2" strokeLinecap="round" />
      </svg>
      <h2 className="text-lg font-semibold">{title}</h2>
      <p className="mt-2 max-w-sm text-[15px] text-ink-muted">{body}</p>
      {action ? <div className="mt-6">{action}</div> : null}
    </div>
  );
}
