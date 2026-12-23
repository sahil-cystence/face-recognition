import Link from "next/link";

export function StatTile({
  label,
  value,
  note,
  href,
}: {
  label: string;
  value: number | string;
  note?: string;
  href?: string;
}) {
  const content = (
    <>
      <p className="text-sm text-muted">{label}</p>
      <p className="mt-1 text-3xl font-semibold tracking-tight">{value}</p>
      {note && <p className="mt-1 text-xs text-muted">{note}</p>}
    </>
  );
  const look = "rounded-xl border border-line bg-surface p-4";
  return href ? (
    <Link href={href} className={`${look} transition-colors hover:border-brand`}>
      {content}
    </Link>
  ) : (
    <div className={look}>{content}</div>
  );
}
