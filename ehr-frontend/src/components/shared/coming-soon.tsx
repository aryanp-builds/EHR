import type { LucideIcon } from "lucide-react";
import { PageHeader } from "./page-header";
import { EmptyState } from "./empty-state";

/** Temporary placeholder used by routes that are wired to real APIs in Phase 5. */
export function ComingSoon({
  title,
  description,
  icon,
  note = "This module is being connected to your REST APIs in the next phase.",
}: {
  title: string;
  description?: string;
  icon: LucideIcon;
  note?: string;
}) {
  return (
    <>
      <PageHeader title={title} description={description} />
      <EmptyState icon={icon} title={`${title} — coming next`} description={note} />
    </>
  );
}
