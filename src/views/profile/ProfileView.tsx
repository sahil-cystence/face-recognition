import { ProfileForm } from "@/components/forms/ProfileForm";
import { PageHeader } from "@/components/common/PageHeader";
import { Card } from "@/components/ui/card";
import { getMe } from "@/lib/queries";
import { labelOf } from "@/utils/labels";

export async function ProfileView() {
  const me = await getMe();
  return (
    <>
      <PageHeader title="Profile" description={`${me.username}, ${labelOf(me.role)}`} />
      <Card className="max-w-2xl">
        <ProfileForm profile={me} />
      </Card>
      <p className="text-sm text-muted">
        An administrator changes your password, user name or role.
      </p>
    </>
  );
}
