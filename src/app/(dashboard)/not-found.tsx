import { ButtonLink } from "@/components/ui/button";
import { routes } from "@/config/routes";

export default function NotFound() {
  return (
    <div className="mx-auto max-w-md px-4 py-16 text-center">
      <h1 className="text-xl font-semibold">Page not found</h1>
      <p className="mt-2 mb-6 text-sm text-muted">
        It does not exist, or your role does not include it.
      </p>
      <ButtonLink href={routes.dashboard}>Go to the dashboard</ButtonLink>
    </div>
  );
}
