import { useIsMutating, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useSearchParams } from "react-router";
import { useMe, useRegions, useWork, workChanged } from "../../api/queries";
import type { WorkItemOut } from "../../api/schema";
import { WORK } from "../../api/work";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { CONTROL } from "../../ui/classes";
import { Field, Select, TextInput } from "../../ui/Field";
import { Segmented } from "../../ui/Segmented";
import { SavedViews } from "../shared/SavedViews";
import { StartWriting } from "./StartWriting";
import { TeamPanel } from "./TeamPanel";
import { WorkList } from "./WorkList";

export function ImplementingPage() {
  const client = useQueryClient();
  const [params, setParams] = useSearchParams();
  const view = params.get("view") ?? "all";
  const me = useMe();
  const work = useWork();
  const regions = useRegions();
  const [selected, setSelected] = useState<string[]>([]);
  const [opening, setOpening] = useState<WorkItemOut | null>(null);
  // Asked again whenever a change is answered: a refused one may still have changed the work.
  const refresh = () => workChanged(client);
  const busy = useIsMutating({ mutationKey: WORK }) > 0;
  const rows = (work.data ?? [])
    .filter(
      (row) =>
        (!params.get("region") || row.region === params.get("region")) &&
        (!params.get("q") ||
          row.title.toLowerCase().includes((params.get("q") ?? "").toLowerCase())) &&
        (row.routes_blocked ?? 0) >= Number(params.get("min_routes") ?? 0),
    )
    .filter((row) =>
      view === "unassigned"
        ? row.assignee_id === null
        : view === "mine"
          ? row.assignee_id === me.data?.user?.public_id ||
            row.reviewer_id === me.data?.user?.public_id
          : view === "waiting"
            ? row.stage === "waiting for review"
            : view === "stalled"
              ? row.stalled
              : true,
    );
  return (
    <>
      <header>
        <h1 className="text-[26px] font-semibold">Implementing</h1>
        <p className="text-sm text-ink-2">Accepted requests, from writing to review.</p>
      </header>
      <nav aria-label="Work views" className="flex flex-wrap gap-2 border-b border-border pb-3">
        <Segmented
          label="Work view"
          value={view}
          onChange={(value) => {
            const next = new URLSearchParams(params);
            next.set("view", value);
            setParams(next);
            setSelected([]);
          }}
          options={["all", "unassigned", "mine", "waiting", "stalled"].map((value) => ({
            key: value,
            label: value,
          }))}
        />
      </nav>
      <SavedViews
        scope="implementing"
        params={params}
        onApply={(next) => {
          setParams(next);
          setSelected([]);
        }}
      />
      <div className="flex flex-wrap gap-3">
        <Field label={<>Find work </>}>
          <TextInput
            className={CONTROL}
            value={params.get("q") ?? ""}
            onChange={(event) => {
              const next = new URLSearchParams(params);
              next.set("q", event.target.value);
              setParams(next);
              setSelected([]);
            }}
          />
        </Field>
        <Field label={<>Region </>}>
          <Select
            className={CONTROL}
            value={params.get("region") ?? ""}
            onChange={(event) => {
              const next = new URLSearchParams(params);
              next.set("region", event.target.value);
              setParams(next);
              setSelected([]);
            }}
          >
            <option value="">All regions</option>
            {regions.data?.map((region) => (
              <option key={region.id} value={region.id}>
                {region.name}
              </option>
            ))}
          </Select>
        </Field>
        <Field label={<>Routes blocked at least </>}>
          <TextInput
            className={`${CONTROL} w-20`}
            type="number"
            min={0}
            value={params.get("min_routes") ?? 0}
            onChange={(event) => {
              const next = new URLSearchParams(params);
              next.set("min_routes", event.target.value);
              setParams(next);
              setSelected([]);
            }}
          />
        </Field>
      </div>
      {work.isPending && <p>Loading work…</p>}
      {work.isError && <ErrorNotice error={work.error} />}
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_300px]">
        <section className="flex flex-col gap-4">
          {!work.isPending && !work.isError && rows.length === 0 && (
            <p>No accepted requests in this view.</p>
          )}
          <WorkList
            rows={rows}
            selected={selected}
            busy={busy}
            onSelect={(identity, chosen) =>
              setSelected((ids) =>
                chosen ? [...ids, identity] : ids.filter((id) => id !== identity),
              )
            }
            onStart={setOpening}
          />
        </section>
        <TeamPanel
          chosen={(work.data ?? []).filter((row) => selected.includes(row.public_id))}
          busy={busy}
          onAssigned={() => {
            setSelected([]);
            setOpening(null);
          }}
          onSettled={refresh}
        />
      </div>
      {opening && (
        <StartWriting
          key={opening.public_id}
          opening={opening}
          busy={busy}
          onStarted={() => {
            setOpening(null);
            setSelected([]);
          }}
          onSettled={refresh}
          onCancel={() => setOpening(null)}
        />
      )}
    </>
  );
}
