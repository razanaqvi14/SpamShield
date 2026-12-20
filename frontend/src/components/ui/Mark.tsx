/**
 * SpamShield mark: a message frame split by the decision boundary. The solid half is the
 * part that gets filtered. Kept deliberately simple so it reads at 16px.
 */
export function Mark({ className = "h-5 w-5" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden="true" focusable="false">
      <rect x="2.5" y="4.5" width="19" height="15" fill="none" stroke="currentColor" strokeWidth="1.6" />
      <path d="M12 4.5h9.5v15H12z" fill="currentColor" />
      <path d="M12 2v20" stroke="currentColor" strokeWidth="1.6" />
    </svg>
  );
}
