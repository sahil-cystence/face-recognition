import { ActionButton } from "@/components/common/ActionButton";
import { unassignEmployee } from "@/server-actions/devices";
import type { DeviceUser } from "@/utils/types";

export function RemovePersonButton({ person }: { person: DeviceUser }) {
  if (person.status === "removed" || person.status === "removing") return null;
  return (
    <ActionButton
      variant="danger"
      size="sm"
      action={unassignEmployee.bind(null, person.device, person.employee)}
      confirm={{
        title: `Remove ${person.employee_name} from ${person.device_name}?`,
        description:
          "The person, their face, cards and PIN are deleted from this device, so they can no longer enter there.",
        label: "Remove",
      }}
    >
      Remove
    </ActionButton>
  );
}
