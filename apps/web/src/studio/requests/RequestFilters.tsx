// The queue's filters (S7): words, type, region, how long waiting and how often asked, each in the
// page's URL.
import type { RequestFacetsOut } from "../../api/schema";
import { CONTROL } from "../../ui/classes";
import { Field, Select, TextInput } from "../../ui/Field";

export function RequestFilters({
  params,
  regions = [],
  filter,
}: {
  params: URLSearchParams;
  regions: RequestFacetsOut["regions"] | undefined;
  filter: (key: string, value: string) => void;
}) {
  const q = params.get("q") ?? "";
  return (
    <div className="flex flex-wrap gap-3">
      <Field label={<>Find a request </>} className="text-sm">
        <TextInput
          className={CONTROL}
          value={q}
          onChange={(event) => filter("q", event.target.value)}
        />
      </Field>
      <Field label={<>Type </>} className="text-sm">
        <Select
          className={CONTROL}
          value={params.get("kind") ?? ""}
          onChange={(event) => filter("kind", event.target.value)}
        >
          <option value="">All</option>
          <option value="goal">Goals</option>
          <option value="node">Nodes</option>
        </Select>
      </Field>
      <Field label={<>Region </>} className="text-sm">
        <Select
          className={CONTROL}
          value={params.get("region") ?? ""}
          onChange={(event) => filter("region", event.target.value)}
        >
          <option value="">All regions</option>
          {regions.map((item) => (
            <option key={item.id} value={item.id}>
              {item.name}
            </option>
          ))}
        </Select>
      </Field>
      <Field label={<>Waiting at least </>} className="text-sm">
        <TextInput
          type="number"
          className={`${CONTROL} w-20`}
          min={0}
          max={3650}
          value={params.get("older_days") ?? 0}
          onChange={(event) => filter("older_days", event.target.value)}
        />{" "}
        days
      </Field>
      <Field label={<>Asked at least </>} className="text-sm">
        <TextInput
          type="number"
          className={`${CONTROL} w-20`}
          min={0}
          max={10000}
          value={params.get("min_asked") ?? 0}
          onChange={(event) => filter("min_asked", event.target.value)}
        />
      </Field>
    </div>
  );
}
