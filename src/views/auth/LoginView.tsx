import { Brand } from "@/components/common/AppSidebar";
import { LoginForm } from "@/components/forms/LoginForm";
import { Alert } from "@/components/ui/alert";
import { readParams } from "@/lib/queries";
import type { SearchParams } from "@/utils/types";

export async function LoginView({ searchParams }: { searchParams: SearchParams }) {
  const { next = "", expired } = await readParams(searchParams);
  return (
    <div className="w-full max-w-sm">
      <Brand />
      <h1 className="mt-8 mb-6 text-2xl font-semibold tracking-tight">Sign in</h1>
      {expired && (
        <div className="mb-4">
          <Alert>Your session has ended. Sign in again.</Alert>
        </div>
      )}
      <LoginForm next={next} />
      <p className="mt-6 text-sm text-muted">
        No account, or a forgotten password? Ask your administrator.
      </p>
    </div>
  );
}
