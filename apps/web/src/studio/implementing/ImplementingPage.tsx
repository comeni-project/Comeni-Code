import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useSearchParams } from "react-router";
import { sendJson } from "../../api/client";
import { useMe, useRegions, useWork, useWorkers, workChanged } from "../../api/queries";
import type { WorkItemOut } from "../../api/schema";
import { LEVELS, LIMITS } from "../../api/vocabulary";
import { PRIMARY, SECONDARY } from "../../layout/buttons";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { Field, Select, TextArea, TextInput } from "../../ui/Field";
import { Segmented } from "../../ui/Segmented";
import { SavedViews } from "../shared/SavedViews";

const FIELD = "rounded-control border border-border-2 bg-bg p-2 text-sm";
const STAGES = ["accepted", "writing", "waiting for review", "approved", "live", "discarded"];
export function ImplementingPage() {
  const client = useQueryClient();
  const [params, setParams] = useSearchParams();
  const view = params.get("view") ?? "all";
  const me = useMe();
  const work = useWork();
  const team = useWorkers();
  const regions = useRegions();
  const [selected, setSelected] = useState<string[]>([]);
  const [assignee, setAssignee] = useState("");
  const [assignRole, setAssignRole] = useState("writer");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const [opening, setOpening] = useState<WorkItemOut | null>(null);
  const [nodeId, setNodeId] = useState("");
  const [claim, setClaim] = useState("");
  const [region, setRegion] = useState("");
  const [level, setLevel] = useState("introductory");
  const [minutes, setMinutes] = useState(10);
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
  async function change(url: string, body: unknown) {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      await sendJson("POST", url, body);
      setOpening(null);
      setSelected([]);
    } catch (caught) {
      setError(caught as Error);
    } finally {
      await workChanged(client);
      setBusy(false);
    }
  }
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
            className={FIELD}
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
            className={FIELD}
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
            className={`${FIELD} w-20`}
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
      {error && <ErrorNotice error={error} />}
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_300px]">
        <section className="flex flex-col gap-4">
          {!work.isPending && !work.isError && rows.length === 0 && (
            <p>No accepted requests in this view.</p>
          )}
          {STAGES.map((stage) => {
            const group = rows.filter((row) => row.stage === stage);
            return group.length === 0 ? null : (
              <details
                key={stage}
                open
                className="rounded-panel border border-border bg-surface p-4"
              >
                <summary className="font-medium">
                  {stage} · {group.length}
                </summary>
                <ul>
                  {group.map((row) => (
                    <li
                      key={row.public_id}
                      className="flex flex-wrap items-center gap-3 border-b border-border py-3 text-sm"
                    >
                      <input
                        type="checkbox"
                        aria-label={`Select ${row.title}`}
                        checked={selected.includes(row.public_id)}
                        disabled={
                          busy || (selected.length >= 50 && !selected.includes(row.public_id))
                        }
                        onChange={(event) =>
                          setSelected((ids) =>
                            event.target.checked
                              ? [...ids, row.public_id]
                              : ids.filter((id) => id !== row.public_id),
                          )
                        }
                      />
                      <span className="min-w-40 flex-1 font-medium">{row.title}</span>
                      <span>
                        {row.asked} asked · {row.routes_blocked ?? 0} routes blocked
                      </span>
                      <span>{row.assignee}</span>
                      <span className="text-xs text-ink-3">
                        Review: {row.reviewer ?? "Unassigned"}
                      </span>
                      {row.stalled && <span className="text-open">Stalled · 14 days</span>}
                      {row.draft_id && row.stage !== "discarded" ? (
                        <Link className="text-sel" to={`/studio/drafts/${row.draft_id}`}>
                          Open draft
                        </Link>
                      ) : (
                        <button
                          type="button"
                          className={SECONDARY}
                          onClick={() => {
                            setOpening(row);
                            setNodeId(row.stub?.id ?? "");
                            setClaim(row.stub?.claim ?? "");
                            setRegion(row.stub?.region ?? "");
                            setLevel(row.stub?.level ?? "introductory");
                          }}
                        >
                          Start writing
                        </button>
                      )}
                    </li>
                  ))}
                </ul>
              </details>
            );
          })}
        </section>
        <aside className="flex flex-col gap-4 rounded-panel border border-border bg-surface p-5">
          <h2 className="font-semibold">Team load</h2>
          {team.isError && <ErrorNotice error={team.error} />}
          <ul>
            {(team.data ?? []).map((person) => (
              <li key={person.public_id} className="py-2 text-sm">
                {person.name}
                <p className="text-xs text-ink-3">
                  {person.writing} writing · {person.reviewing} reviewing
                </p>
              </li>
            ))}
          </ul>
          <Field label="Assignment role" className="text-sm">
            <Select
              className={`${FIELD} block w-full`}
              value={assignRole}
              onChange={(event) => {
                setAssignRole(event.target.value);
                setAssignee("");
              }}
            >
              <option value="writer">Writer</option>
              <option value="reviewer">Reviewer</option>
            </Select>
          </Field>
          <Field label="Assign selected" className="text-sm">
            <Select
              className={`${FIELD} block w-full`}
              value={assignee}
              onChange={(e) => setAssignee(e.target.value)}
            >
              <option value="">Unassigned</option>
              {(team.data ?? [])
                .filter((person) => assignRole === "writer" || person.can_review)
                .map((person) => (
                  <option key={person.public_id} value={person.public_id}>
                    {person.name}
                  </option>
                ))}
            </Select>
          </Field>
          <button
            type="button"
            className={SECONDARY}
            disabled={busy || selected.length === 0}
            onClick={() =>
              void change("/api/studio/implementing/assign", {
                items: (work.data ?? [])
                  .filter((row) => selected.includes(row.public_id))
                  .map((row) => ({ identity: row.public_id, version: row.version })),
                assignee: assignee || null,
                role: assignRole,
              })
            }
          >
            Assign {selected.length} selected
          </button>
        </aside>
      </div>
      {opening && (
        <form
          aria-label="Start writing"
          className="flex max-w-xl flex-col gap-3 rounded-panel border border-border bg-surface p-5"
          onSubmit={(e) => {
            e.preventDefault();
            void change(`/api/studio/implementing/${opening.public_id}/start`, {
              version: opening.version,
              node_id: nodeId,
              claim,
              region,
              level,
              minutes,
            });
          }}
        >
          <h2 className="font-semibold">Start writing · {opening.title}</h2>
          <Field label="Node id">
            <TextInput
              className={`${FIELD} block w-full`}
              required
              pattern="[a-z0-9]+(-[a-z0-9]+)*"
              maxLength={100}
              value={nodeId}
              onChange={(e) => setNodeId(e.target.value)}
            />
          </Field>
          <Field label="Claim">
            <TextArea
              className={`${FIELD} block w-full`}
              required
              maxLength={1000}
              value={claim}
              onChange={(e) => setClaim(e.target.value)}
            />
          </Field>
          <Field label="Region">
            <Select
              className={`${FIELD} block w-full`}
              required
              value={region}
              onChange={(e) => setRegion(e.target.value)}
            >
              <option value="">Choose a region</option>
              {(regions.data ?? []).map((r) => (
                <option key={r.id} value={r.id}>
                  {r.name}
                </option>
              ))}
            </Select>
          </Field>
          {regions.isError && <ErrorNotice error={regions.error} />}
          <Field label="Level">
            <Select
              className={`${FIELD} block w-full`}
              value={level}
              onChange={(e) => setLevel(e.target.value)}
            >
              {LEVELS.map((value) => (
                <option key={value}>{value}</option>
              ))}
            </Select>
          </Field>
          <Field label="Minutes">
            <TextInput
              className={`${FIELD} block w-full`}
              type="number"
              min={1}
              max={LIMITS.minutes}
              value={minutes}
              onChange={(e) => setMinutes(Number(e.target.value))}
            />
          </Field>
          <div className="flex gap-3">
            <button type="submit" className={PRIMARY} disabled={busy}>
              Create draft
            </button>
            <button
              type="button"
              className={SECONDARY}
              disabled={busy}
              onClick={() => setOpening(null)}
            >
              Cancel
            </button>
          </div>
        </form>
      )}
    </>
  );
}
