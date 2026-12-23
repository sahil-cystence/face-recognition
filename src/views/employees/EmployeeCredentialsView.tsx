import { ActionButton } from "@/components/common/ActionButton";
import { AutoRefresh } from "@/components/common/AutoRefresh";
import { DataTable } from "@/components/common/DataTable";
import { CardForm } from "@/components/forms/CardForm";
import { FaceEnrollForm, FaceUploadForm } from "@/components/forms/FaceForms";
import { PinForm } from "@/components/forms/PinForm";
import { Alert } from "@/components/ui/alert";
import { StatusBadge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import {
  allDevices,
  getCards,
  getEmployee,
  getEnrollments,
  getFace,
  getMe,
  getPinStatus,
} from "@/lib/queries";
import { removeCard, removeFace, removePin } from "@/server-actions/credentials";
import { formatDateTime } from "@/utils/date";
import { labelOf } from "@/utils/labels";
import type { IdParams } from "@/utils/types";

export async function EmployeeCredentialsView({ params }: { params: IdParams }) {
  const employee = await getEmployee((await params).id);
  const [me, face, cards, pin, enrollments, devices] = await Promise.all([
    getMe(),
    getFace(employee.id),
    getCards(employee.id),
    getPinStatus(employee.id),
    getEnrollments(employee.id),
    allDevices(),
  ]);
  const canAdd = me.canManage && employee.is_active;
  const cardNumbers = new Map(cards.map((card) => [card.id, card.card_number]));

  return (
    <>
      <AutoRefresh active={enrollments.some((row) => ["pending", "removing"].includes(row.status))} />
      {!employee.is_active && (
        <Alert>Reactivate this employee to add a face, a card or a PIN.</Alert>
      )}
      <Card
        title="Face"
        description={
          face
            ? `Photo stored ${formatDateTime(face.updated_at)}. For privacy it is never shown.`
            : "No photo stored."
        }
        actions={
          me.canManage &&
          face && (
            <ActionButton
              variant="danger"
              size="sm"
              action={removeFace.bind(null, employee.id)}
              confirm={{
                title: "Delete the face photo?",
                description: "The photo is deleted at once, and the face from every device.",
                label: "Delete photo",
              }}
            >
              Delete photo
            </ActionButton>
          )
        }
      >
        {canAdd && (
          <div className="flex flex-col gap-6">
            <FaceUploadForm employeeId={employee.id} replace={face !== null} />
            {face && (
              <FaceEnrollForm
                employeeId={employee.id}
                devices={devices
                  .filter((device) => device.is_active)
                  .map((device) => ({ value: String(device.id), label: device.name }))}
              />
            )}
          </div>
        )}
      </Card>
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <Card title="Cards" description="Sent to every device the employee is assigned to.">
          {cards.length > 0 && (
            <ul className="mb-4 divide-y divide-line">
              {cards.map((card) => (
                <li key={card.id} className="flex items-center justify-between gap-3 py-2.5">
                  <div className="min-w-0 text-sm">
                    <p className="font-mono break-all">{card.card_number}</p>
                    <p className="text-xs text-muted">{card.label || "No label"}</p>
                  </div>
                  {me.canManage && (
                    <ActionButton
                      variant="danger"
                      size="sm"
                      action={removeCard.bind(null, employee.id, card.id)}
                      confirm={{
                        title: `Remove card ${card.card_number}?`,
                        description:
                          "It stops opening doors once each device confirms, and can then be given to someone else.",
                        label: "Remove card",
                      }}
                    >
                      Remove
                    </ActionButton>
                  )}
                </li>
              ))}
            </ul>
          )}
          {canAdd ? (
            <CardForm employeeId={employee.id} />
          ) : (
            !cards.length && <p className="text-sm text-muted">No cards.</p>
          )}
        </Card>
        <Card
          title="PIN"
          description={pin.is_set ? `Set ${formatDateTime(pin.updated_at)}.` : "Not set."}
          actions={
            me.canManage &&
            pin.is_set && (
              <ActionButton
                variant="danger"
                size="sm"
                action={removePin.bind(null, employee.id)}
                confirm={{
                  title: "Remove the PIN?",
                  description: "It is deleted here at once and from every device.",
                  label: "Remove PIN",
                }}
              >
                Remove
              </ActionButton>
            )
          }
        >
          {canAdd && <PinForm employeeId={employee.id} replace={pin.is_set} />}
        </Card>
      </div>
      <section className="flex flex-col gap-3">
        <h2 className="text-base font-semibold">On devices</h2>
        <DataTable
          caption="Credentials on devices"
          rows={enrollments}
          rowKey={(row) => row.id}
          empty="Nothing has been sent to a device yet."
          columns={[
            { header: "Device", cell: (row) => row.device_name },
            {
              header: "Credential",
              cell: (row) => (
                <>
                  {labelOf(row.kind)}{" "}
                  {row.card != null && (
                    <span className="font-mono text-xs text-muted">
                      {cardNumbers.get(row.card) ?? "removed card"}
                    </span>
                  )}
                </>
              ),
            },
            {
              header: "Status",
              cell: (row) => (
                <>
                  <StatusBadge status={row.status} />
                  {row.message && <p className="mt-1 text-xs text-muted">{row.message}</p>}
                </>
              ),
            },
            { header: "Last written", cell: (row) => formatDateTime(row.synced_at) },
          ]}
        />
      </section>
    </>
  );
}
