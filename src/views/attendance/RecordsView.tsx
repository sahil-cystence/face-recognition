import { FilterBar } from "@/components/common/FilterBar";
import { Pagination } from "@/components/common/Pagination";
import { RecordsTable } from "@/components/tables/RecordsTable";
import { Alert } from "@/components/ui/alert";
import { departmentOptions, deviceOptions, listRecords, readParams } from "@/lib/queries";
import { toOptions } from "@/utils/labels";
import type { SearchParams } from "@/utils/types";

export async function RecordsView({ searchParams }: { searchParams: SearchParams }) {
  const params = await readParams(searchParams);
  const { search, date_from, date_to, department, device, direction, auth_method, page } = params;
  const [records, departments, devices] = await Promise.all([
    listRecords({
      search,
      date_from,
      date_to,
      department,
      device,
      direction,
      auth_method,
      page,
    }),
    departmentOptions(),
    deviceOptions(),
  ]);
  return (
    <>
      <FilterBar
        filters={[
          { name: "search", label: "Search", type: "text", placeholder: "Name or code" },
          { name: "date_from", label: "From", type: "date" },
          { name: "date_to", label: "To", type: "date" },
          { name: "department", label: "Department", type: "select", options: departments },
          { name: "device", label: "Device", type: "select", options: devices },
          {
            name: "direction",
            label: "Direction",
            type: "select",
            options: toOptions("in", "out", "unspecified"),
          },
          {
            name: "auth_method",
            label: "Method",
            type: "select",
            options: toOptions("face", "card", "pin", "mixed"),
          },
        ]}
      />
      {records.error && <Alert>{records.error}</Alert>}
      <RecordsTable rows={records.results} />
      <Pagination count={records.count} params={params} />
    </>
  );
}
