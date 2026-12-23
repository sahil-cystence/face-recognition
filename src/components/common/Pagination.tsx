import { ChevronLeft, ChevronRight } from "lucide-react";
import { ButtonLink } from "@/components/ui/button";

export const PAGE_SIZE = 25;

export function Pagination({
  count,
  params,
}: {
  count: number;
  /** The page's current search parameters, so that filters survive. */
  params: Record<string, string>;
}) {
  if (!count) return null;
  const page = Number(params.page) || 1;
  const pages = Math.ceil(count / PAGE_SIZE);
  const href = (target: number) => `?${new URLSearchParams({ ...params, page: String(target) })}`;
  return (
    <nav
      aria-label="Pagination"
      className="flex flex-wrap items-center justify-between gap-3 text-sm text-muted"
    >
      <span>
        {(page - 1) * PAGE_SIZE + 1}–{Math.min(page * PAGE_SIZE, count)} of {count}
      </span>
      {pages > 1 && (
        <div className="flex gap-2">
          {page > 1 && (
            <ButtonLink href={href(page - 1)} variant="secondary" size="sm">
              <ChevronLeft aria-hidden /> Previous
            </ButtonLink>
          )}
          {page < pages && (
            <ButtonLink href={href(page + 1)} variant="secondary" size="sm">
              Next <ChevronRight aria-hidden />
            </ButtonLink>
          )}
        </div>
      )}
    </nav>
  );
}
