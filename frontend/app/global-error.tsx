"use client";

// Last resort when the root layout itself fails: no Tailwind/fonts guaranteed, so plain inline styles.
export default function GlobalError({ reset }: { error: Error; reset: () => void }) {
  return (
    <html lang="en-GB">
      <body style={{ fontFamily: "system-ui, sans-serif", background: "#FAFAFA", color: "#1a1a2e", textAlign: "center", padding: "80px 16px" }}>
        <h1 style={{ fontSize: 20 }}>Something went wrong</h1>
        <p style={{ color: "#5b5b70" }}>Please refresh the page. If it keeps happening, try again in a few minutes.</p>
        <button onClick={reset} style={{ marginTop: 16, padding: "10px 16px", borderRadius: 8, border: 0, background: "#6C63FF", color: "white", fontSize: 15 }}>
          Try again
        </button>
      </body>
    </html>
  );
}
