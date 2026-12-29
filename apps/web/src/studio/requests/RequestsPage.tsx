// Requests (M7, S7): the queue, filtered and paged, one request open, and decisions on the chosen
// ones; nothing moves to Implementing until a person decides. Each change is a mutation (part 6,
// D6); the page composes the filters, the table, the open request and the decision.
import { useIsMutating, useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useSearchParams } from "react-router";
import {
  requestsChanged,
  useLinkTargets,
  useRequestFacets,
  useRequests,
  useRequestTargets,
} from "../../api/queries";
import { DECIDING, decideRequests, setRequestRegion } from "../../api/requests";
import { REQUEST_LABELS, REQUEST_STATES, TRIAGED } from "../../api/vocabulary";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { Segmented } from "../../ui/Segmented";
import { ShortcutScope } from "../../ui/shortcuts";
import { SavedViews } from "../shared/SavedViews";
import { DecisionPanel } from "./DecisionPanel";
import {
  type Action,
  among,
  decisionsOf,
  mayDecide,
  mergeChoices,
  useDecisionDraft,
} from "./decision";
import { RequestDetail } from "./RequestDetail";
import { RequestFilters } from "./RequestFilters";
import { RequestTable } from "./RequestTable";

// The queue's tabs: every state but implementing, whose requests the implementing page holds.
const STATES = REQUEST_STATES.filter((state) => state !== "implementing");

export function RequestsPage() {
  const [params, setParams] = useSearchParams();
  const state = params.get("state") ?? "requested";
  const q = params.get("q") ?? "";
  const offset = Math.max(0, Number(params.get("offset")) || 0);
  // No state asks for every state (the decided view); the queue refuses an empty one.
  const query = new URLSearchParams({ ...(state ? { state } : {}), q, offset: String(offset) });
  for (const key of ["region", "kind", "view", "older_days", "min_asked"])
    if (params.get(key)) query.set(key, params.get(key) ?? "");
  const client = useQueryClient();
  const data = useRequests(query.toString());
  const facets = useRequestFacets();
  const others = useRequestTargets();
  const targets = useLinkTargets();
  const [selected, setSelected] = useState<string[]>([]);
  const { draft, set, sent } = useDecisionDraft();
  const rows = data.data ?? [];
  const picked = rows.filter((row) => selected.includes(row.public_id));
  const active = rows.find((row) => row.public_id === params.get("id"));
  function filter(key: string, value: string) {
    const next = new URLSearchParams(params);
    next.set(key, value);
    if (key !== "offset") next.delete("offset");
    next.delete("id");
    setSelected([]);
    setParams(next);
  }
  // Asked again whenever a change is answered: a refused one may still have changed the queue.
  const invalidate = () => requestsChanged(client);
  const busy = useIsMutating({ mutationKey: DECIDING }) > 0;
  const decided = {
    mutationKey: DECIDING,
    onSuccess: () => {
      setSelected([]);
      sent();
    },
    onSettled: invalidate,
  };
  const decide = useMutation({
    ...decided,
    mutationFn: (action: Action) => decideRequests(decisionsOf(picked, action, draft)),
  });
  const region = useMutation({
    ...decided,
    mutationFn: () =>
      setRequestRegion(
        draft.region,
        picked.map((row) => ({ identity: row.public_id, version: row.version })),
      ),
  });
  const error = decide.error ?? region.error;
  const go = (action: Action) => {
    if (busy || picked.length === 0) return;
    region.reset();
    decide.mutate(action);
  };
  // What each decision needs before it may go, for its button and its key alike.
  const may = mayDecide(draft, picked.length > 0 && among(TRIAGED, state) && !busy);
  const pressed = (action: keyof typeof may) => () => {
    if (may[action]) go(action);
  };
  return (
    <>
      <header>
        <h1 className="text-[26px] font-semibold">Requests</h1>
        <p className="text-sm text-ink-2">Nothing moves to Implementing until a person decides.</p>
      </header>
      <nav aria-label="Request views" className="flex flex-wrap gap-2 border-b border-border pb-3">
        <Segmented
          label="Request view"
          className="flex-wrap"
          value={params.get("view") || state}
          onChange={(value) => {
            if (among(STATES, value)) {
              const next = new URLSearchParams(params);
              next.delete("view");
              next.set("state", value);
              next.delete("offset");
              next.delete("id");
              setParams(next);
            } else {
              setParams({ state: value === "decided" ? "" : "requested", view: value });
            }
            setSelected([]);
          }}
          options={[
            ...STATES.map((value) => ({
              key: value as string,
              label: `${REQUEST_LABELS[value]}${
                facets.data?.states[value] !== undefined ? ` (${facets.data.states[value]})` : ""
              }`,
            })),
            { key: "blocking", label: "Blocking routes" },
            { key: "duplicates", label: "Duplicates to merge" },
            { key: "decided", label: "Decided this week" },
          ]}
        />
      </nav>
      <SavedViews
        scope="requests"
        params={params}
        onApply={(next) => {
          setParams(next);
          setSelected([]);
        }}
      />
      <RequestFilters params={params} regions={facets.data?.regions} filter={filter} />
      {data.isPending && <p>Loading requests…</p>}
      {data.isError && <ErrorNotice error={data.error} />}
      {error && <ErrorNotice error={error} />}
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_380px]">
        <RequestTable
          rows={rows}
          shown={!data.isPending && !data.isError}
          selected={selected}
          busy={busy}
          offset={offset}
          onSelect={(identity, chosen) =>
            setSelected((current) =>
              chosen ? [...current, identity] : current.filter((id) => id !== identity),
            )
          }
          onOpen={(identity) => {
            const next = new URLSearchParams(params);
            next.set("id", identity);
            setParams(next);
            setSelected([identity]);
          }}
          onPage={(at) => filter("offset", String(at))}
        />
        <aside className="flex flex-col gap-3 rounded-panel border border-border bg-surface p-5">
          {/* 1 accept · 2 merge · 3 decline · H snooze, while focus is anywhere in the request, which
              a click in it gives (part 6, D4; its review: a box of its own, not display: contents). */}
          <ShortcutScope
            label="The request"
            keys={{
              "1": pressed("accept"),
              "2": pressed("merge"),
              "3": pressed("decline"),
              h: pressed("snooze"),
            }}
            className="flex flex-col gap-3 outline-none"
          >
            <RequestDetail
              key={active?.public_id ?? "none"}
              active={active}
              busy={busy}
              onUseTarget={(target, reason) => set({ target, reason })}
              onSettled={invalidate}
            />
            {picked.length > 0 && among(TRIAGED, state) && (
              <DecisionPanel
                count={picked.length}
                snoozed={state === "snoozed"}
                draft={draft}
                set={set}
                may={may}
                busy={busy}
                choices={mergeChoices(targets.data ?? [], active, others.data, rows, selected)}
                regions={facets.data?.regions ?? []}
                onDecide={go}
                onRegion={() => {
                  if (busy || picked.length === 0) return;
                  decide.reset();
                  region.mutate();
                }}
              />
            )}
          </ShortcutScope>
        </aside>
      </div>
    </>
  );
}
