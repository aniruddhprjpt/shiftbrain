export default function Loading() {
  return (
    <main className="mx-auto max-w-md px-4 pt-6" aria-busy="true" aria-label="Loading">
      <div className="skeleton h-4 w-28" />
      <div className="skeleton mt-2 h-7 w-36" />
      <div className="skeleton mt-6 h-11 w-full rounded-btn" />
      <ul className="mt-6 space-y-3">
        {Array.from({ length: 7 }, (_, i) => (
          <li key={i} className="card flex items-center gap-3 px-4 py-3">
            <div className="skeleton h-4 w-14" />
            <div className="grid flex-1 grid-cols-3 gap-1.5">
              <div className="skeleton h-11 rounded-btn" />
              <div className="skeleton h-11 rounded-btn" />
              <div className="skeleton h-11 rounded-btn" />
            </div>
          </li>
        ))}
      </ul>
    </main>
  );
}
