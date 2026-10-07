export default function Loading() {
  return (
    <div className="space-y-8" aria-busy="true" aria-label="Loading team">
      <div className="flex items-end justify-between">
        <div className="space-y-2">
          <div className="skeleton h-7 w-28" />
          <div className="skeleton h-4 w-40" />
        </div>
        <div className="skeleton h-11 w-44 rounded-btn" />
      </div>
      <ul className="space-y-3">
        {[0, 1, 2, 3].map((i) => (
          <li key={i} className="card flex items-center gap-4 p-5">
            <div className="skeleton h-11 w-11 rounded-full" />
            <div className="flex-1 space-y-2">
              <div className="skeleton h-4 w-36" />
              <div className="skeleton h-3 w-56" />
            </div>
            <div className="skeleton hidden h-11 w-28 rounded-btn sm:block" />
          </li>
        ))}
      </ul>
    </div>
  );
}
