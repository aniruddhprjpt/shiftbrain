export default function Loading() {
  return (
    <div className="space-y-6" aria-busy="true" aria-label="Loading rota">
      <div className="flex items-center justify-between">
        <div className="skeleton h-8 w-64" />
        <div className="skeleton h-11 w-48 rounded-btn" />
      </div>
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_18rem]">
        <div className="card space-y-3 p-4">
          {[0, 1, 2, 3].map((r) => (
            <div key={r} className="grid grid-cols-8 gap-2">
              <div className="skeleton h-10" />
              {Array.from({ length: 7 }, (_, i) => (
                <div key={i} className="space-y-1">
                  <div className="skeleton h-6 rounded-full" />
                  <div className="skeleton h-6 rounded-full" />
                </div>
              ))}
            </div>
          ))}
        </div>
        <div className="space-y-6">
          <div className="card skeleton h-36" />
          <div className="card skeleton h-56" />
        </div>
      </div>
    </div>
  );
}
