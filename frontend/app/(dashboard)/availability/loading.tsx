export default function Loading() {
  return (
    <div className="space-y-8" aria-busy="true" aria-label="Loading availability">
      <div className="flex items-end justify-between">
        <div className="space-y-2">
          <div className="skeleton h-7 w-40" />
          <div className="skeleton h-4 w-56" />
        </div>
        <div className="skeleton h-9 w-52" />
      </div>
      <div className="card space-y-3 p-4">
        {[0, 1, 2, 3, 4].map((i) => (
          <div key={i} className="flex items-center gap-2">
            <div className="skeleton h-4 w-36" />
            <div className="grid flex-1 grid-cols-7 gap-2">
              {Array.from({ length: 7 }, (_, j) => (
                <div key={j} className="skeleton h-[52px]" />
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
