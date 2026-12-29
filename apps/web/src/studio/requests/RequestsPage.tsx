import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useSearchParams } from "react-router";
import { sendJson } from "../../api/client";
import {
  requestsChanged,
  useLinkTargets,
  useRequestFacets,
  useRequests,
  useRequestTargets,
} from "../../api/queries";
import type { DecisionIn, RequestState } from "../../api/schema";
import { LIVE_REQUESTS, REQUEST_LABELS, REQUEST_STATES, TRIAGED } from "../../api/vocabulary";
import { PRIMARY, SECONDARY } from "../../layout/buttons";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { CONTROL } from "../../ui/classes";
import { Field, Select, TextArea, TextInput } from "../../ui/Field";
import { Segmented } from "../../ui/Segmented";
import { ShortcutScope } from "../../ui/shortcuts";
import { mergeText, readMergeTarget } from "../shared/refs";
import { SavedViews } from "../shared/SavedViews";
import { ProposalDetails } from "./ProposalDetails";

// The queue's tabs: every state but implementing, whose requests the implementing page holds.
const STATES = REQUEST_STATES.filter((state) => state !== "implementing");
const among = (states: readonly RequestState[], state: string) =>
  (states as readonly string[]).includes(state);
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
  const [reason, setReason] = useState("");
  const [target, setTarget] = useState("");
  const [until, setUntil] = useState("");
  const [region, setRegion] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Error | null>(null);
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
  const invalidate = () => requestsChanged(client);
  async function decide(action: DecisionIn["action"] | "region") {
    if (busy || picked.length === 0) return;
    const merged = readMergeTarget(target);
    setBusy(true);
    setError(null);
    try {
      await sendJson(
        "POST",
        `/api/studio/requests/${action === "region" ? "region" : "decisions"}`,
        action === "region"
          ? {
              region,
              items: picked.map((row) => ({ identity: row.public_id, version: row.version })),
            }
          : {
              decisions: picked.map((row) => ({
                identity: row.public_id,
                version: row.version,
                action,
                reason,
                node_id: action === "merge" && merged?.kind === "node" ? merged.id : "",
                target_request: action === "merge" && merged?.kind === "request" ? merged.id : null,
                until: action === "snooze" && until ? new Date(until).toISOString() : null,
              })),
            },
      );
      setSelected([]);
      setReason("");
    } catch (caught) {
      setError(caught as Error);
    } finally {
      await invalidate();
      setBusy(false);
    }
  }
  // What each decision needs before it may go, for its button and its key alike.
  const deciding = picked.length > 0 && among(TRIAGED, state) && !busy;
  const may = {
    accept: deciding,
    merge: deciding && reason.trim() !== "" && target !== "",
    decline: deciding && reason.trim() !== "",
    snooze: deciding && reason.trim() !== "" && until !== "",
  };
  const pressed = (action: keyof typeof may) => () => {
    if (may[action]) void decide(action);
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
            {facets.data?.regions.map((item) => (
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
      {data.isPending && <p>Loading requests…</p>}
      {data.isError && <ErrorNotice error={data.error} />}
      {error && <ErrorNotice error={error} />}
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_380px]">
        <section className="overflow-auto rounded-panel border border-border bg-surface">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-border text-ink-3">
                <th className="p-3">Select</th>
                <th>Request</th>
                <th>Asked</th>
                <th>Routes blocked</th>
                <th>Waiting since</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.public_id} className="border-b border-border">
                  <td className="p-3">
                    <input
                      type="checkbox"
                      aria-label={`Select ${row.title}`}
                      checked={selected.includes(row.public_id)}
                      disabled={
                        busy || (selected.length >= 50 && !selected.includes(row.public_id))
                      }
                      onChange={(event) =>
                        setSelected((current) =>
                          event.target.checked
                            ? [...current, row.public_id]
                            : current.filter((id) => id !== row.public_id),
                        )
                      }
                    />
                  </td>
                  <td>
                    <button
                      type="button"
                      className="py-3 font-medium text-sel"
                      onClick={() => {
                        const next = new URLSearchParams(params);
                        next.set("id", row.public_id);
                        setParams(next);
                        setSelected([row.public_id]);
                      }}
                    >
                      {row.title}
                    </button>
                    <p className="text-xs text-ink-3">
                      {row.request_type} · {row.region || "No region"}
                    </p>
                  </td>
                  <td>{row.asked}</td>
                  <td>{row.blocked_routes?.length ?? 0}</td>
                  <td>{new Date(row.created_at).toLocaleDateString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {!data.isPending && !data.isError && rows.length === 0 && (
            <p className="p-5 text-ink-2">No requests in this view.</p>
          )}
          <div className="flex gap-3 p-3">
            <button
              type="button"
              className={SECONDARY}
              disabled={offset === 0}
              onClick={() => filter("offset", String(Math.max(0, offset - 100)))}
            >
              Previous
            </button>
            <button
              type="button"
              className={SECONDARY}
              disabled={rows.length < 100}
              onClick={() => filter("offset", String(offset + 100))}
            >
              Next
            </button>
          </div>
        </section>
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
            {active ? (
              <>
                <h2 className="font-semibold">{active.title}</h2>
                <p className="whitespace-pre-wrap text-sm">{active.description}</p>
                <p className="text-xs text-ink-3">
                  {active.state} · revision {active.version}
                </p>
                {active.earlier && (
                  <p className="text-sm text-ink-2">
                    {active.earlier.reason
                      ? `Asked before and declined: ${active.earlier.reason}`
                      : "Asked before and declined."}
                  </p>
                )}
                <ProposalDetails proposal={active.proposal} />
                {[...new Set(active.submission_notes ?? [])]
                  .filter((description) => description !== active.description)
                  .map((description) => (
                    <p key={description} className="text-sm text-ink-2">
                      {description}
                    </p>
                  ))}
                <h3 className="text-sm font-medium">Model suggestions · you decide</h3>
                {active.grouping_state === "unavailable" && (
                  <p className="text-xs text-ink-3">
                    Suggestions unavailable. You can triage by hand.
                  </p>
                )}
                <ul>
                  {(active.suggestions ?? []).map((suggestion) => (
                    <li
                      className="my-2 text-sm"
                      key={`${String(suggestion.kind)}:${String(suggestion.target)}`}
                    >
                      <p className="font-medium">{String(suggestion.title ?? suggestion.target)}</p>
                      <p>{String(suggestion.reason)}</p>
                      <button
                        type="button"
                        className={SECONDARY}
                        onClick={() => {
                          setTarget(
                            mergeText({
                              kind: suggestion.kind === "node" ? "node" : "request",
                              id: String(suggestion.target),
                            }),
                          );
                          setReason(String(suggestion.reason));
                        }}
                      >
                        Use as merge target
                      </button>
                    </li>
                  ))}
                </ul>
                <button
                  type="button"
                  className={SECONDARY}
                  disabled={
                    busy ||
                    ["pending", "running"].includes(active.grouping_state) ||
                    !among(TRIAGED, active.state)
                  }
                  onClick={async () => {
                    setBusy(true);
                    setError(null);
                    try {
                      await sendJson(
                        "POST",
                        `/api/studio/requests/${active.public_id}/grouping`,
                        {},
                      );
                      await invalidate();
                    } catch (caught) {
                      setError(caught as Error);
                    } finally {
                      setBusy(false);
                    }
                  }}
                >
                  Refresh suggestions
                </button>
                <h3 className="text-sm font-medium">Blocked route attempts</h3>
                <ul>
                  {(active.blocked_routes ?? []).map((goals) => (
                    <li key={goals.join(",")} className="text-xs">
                      {goals.join(" → ")}
                    </li>
                  ))}
                </ul>
                <h3 className="text-sm font-medium">Decision history</h3>
                <ol className="flex flex-col gap-2">
                  {active.decisions.map((decision) => (
                    <li key={decision.version} className="text-xs text-ink-2">
                      {decision.actor} · {decision.action}
                      <p>{decision.reason}</p>
                    </li>
                  ))}
                </ol>
              </>
            ) : (
              <p className="text-sm text-ink-2">Select a request to read its details.</p>
            )}
            {picked.length > 0 && among(TRIAGED, state) && (
              <>
                <h3 className="font-medium">Decide {picked.length} selected</h3>
                <Field label="Reason" className="text-sm">
                  <TextArea
                    className={`${CONTROL} block w-full`}
                    maxLength={4000}
                    value={reason}
                    onChange={(event) => setReason(event.target.value)}
                  />
                </Field>
                <Field label="Merge into" className="text-sm">
                  <Select
                    className={`${CONTROL} block w-full`}
                    value={target}
                    onChange={(event) => setTarget(event.target.value)}
                  >
                    <option value="">Choose existing node or request</option>
                    <optgroup label="Nodes">
                      {(targets.data ?? [])
                        .filter((node) => !node.draft)
                        .map((node) => (
                          <option key={node.id} value={mergeText({ kind: "node", id: node.id })}>
                            {node.title}
                          </option>
                        ))}
                    </optgroup>
                    <optgroup label="Requests">
                      {(active?.suggestions ?? [])
                        .filter(
                          (suggestion) =>
                            suggestion.kind === "request" &&
                            !(others.data ?? []).some((row) => row.public_id === suggestion.target),
                        )
                        .map((suggestion) => (
                          <option
                            key={String(suggestion.target)}
                            value={mergeText({ kind: "request", id: String(suggestion.target) })}
                          >
                            {String(suggestion.title ?? suggestion.target)}
                          </option>
                        ))}
                      {(others.data ?? rows)
                        .filter(
                          (row) =>
                            !selected.includes(row.public_id) && among(LIVE_REQUESTS, row.state),
                        )
                        .map((row) => (
                          <option
                            key={row.public_id}
                            value={mergeText({ kind: "request", id: row.public_id })}
                          >
                            {row.title}
                          </option>
                        ))}
                    </optgroup>
                  </Select>
                </Field>
                <Field label="Snooze until" className="text-sm">
                  <TextInput
                    className={`${CONTROL} block w-full`}
                    type="datetime-local"
                    value={until}
                    onChange={(event) => setUntil(event.target.value)}
                  />
                </Field>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    className={PRIMARY}
                    disabled={!may.accept}
                    onClick={() => void decide("accept")}
                  >
                    Accept
                  </button>
                  <button
                    type="button"
                    className={SECONDARY}
                    disabled={!may.merge}
                    onClick={() => void decide("merge")}
                  >
                    Merge
                  </button>
                  <button
                    type="button"
                    className={SECONDARY}
                    disabled={!may.decline}
                    onClick={() => void decide("decline")}
                  >
                    Decline
                  </button>
                  <button
                    type="button"
                    className={SECONDARY}
                    disabled={!may.snooze}
                    onClick={() => void decide("snooze")}
                  >
                    Snooze
                  </button>
                  {state === "snoozed" && (
                    <button
                      type="button"
                      className={SECONDARY}
                      disabled={busy}
                      onClick={() => void decide("resume")}
                    >
                      Return to triage
                    </button>
                  )}
                </div>
                <p className="text-xs text-ink-3">
                  Shortcuts: 1 accept · 2 merge · 3 decline · H snooze. Required fields still apply.
                </p>
                <Field label="Assign region" className="text-sm">
                  <Select
                    className={`${CONTROL} block w-full`}
                    value={region}
                    onChange={(event) => setRegion(event.target.value)}
                  >
                    <option value="">No region</option>
                    {facets.data?.regions.map((item) => (
                      <option key={item.id} value={item.id}>
                        {item.name}
                      </option>
                    ))}
                  </Select>
                </Field>
                <button
                  type="button"
                  className={SECONDARY}
                  disabled={busy}
                  onClick={() => void decide("region")}
                >
                  Assign region
                </button>
              </>
            )}
          </ShortcutScope>
        </aside>
      </div>
    </>
  );
}
