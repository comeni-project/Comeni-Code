import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useSearchParams } from "react-router";
import { useWeaveQueue, useWeaveReview, weaveChanged } from "../../api/queries";
import { publishTrack, refreshTrack, reviewTrackText } from "../../api/tracks";
import { PRIMARY, SECONDARY } from "../../layout/buttons";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { RouteMap } from "../../route/RouteMap";
import { CONTROL } from "../../ui/classes";
import { Field, Select, TextInput } from "../../ui/Field";
import { ShortcutScope } from "../../ui/shortcuts";
import { type Review, TextReview } from "./TextReview";

const FIELD = `w-full ${CONTROL}`;

export function TracksPage() {
  const client = useQueryClient();
  const [params, setParams] = useSearchParams();
  const id = params.get("bundle") ?? "";
  const key = params.get("text") ?? "";
  const bundles = useWeaveQueue();
  const detail = useWeaveReview(id);
  const items = detail.data?.bundle.texts ?? [];
  const item = items.find((text) => text.key === key) ?? items[0];
  const [name, setName] = useState("");
  // Each change is a mutation: its busy state and its error are React Query's (part 6, D6). A
  // refused one may still have changed the bundle, so the lists are asked again either way.
  const settled = { onError: () => weaveChanged(client) };
  const review = useMutation({
    mutationFn: ({
      action,
      text,
      note,
    }: {
      action: Parameters<Review>[0];
      text: string;
      note: string;
    }) =>
      reviewTrackText(id, {
        key: item?.key ?? "",
        version: item?.version ?? 0,
        action,
        text,
        note,
      }),
    onSuccess: (answer) => weaveChanged(client, answer),
    ...settled,
  });
  const refresh = useMutation({
    mutationFn: () => refreshTrack(id),
    onSuccess: async (answer) => {
      if (answer.bundle.public_id !== id) setParams({ bundle: answer.bundle.public_id });
      await weaveChanged(client, answer);
    },
    ...settled,
  });
  const publish = useMutation({
    mutationFn: () => publishTrack(id, name),
    onSuccess: () => weaveChanged(client),
    ...settled,
  });
  const changes = [review, refresh, publish];
  const busy = changes.some((change) => change.isPending);
  const error = changes.find((change) => change.isError)?.error ?? null;
  const reset = () => {
    for (const change of changes) change.reset();
  };
  // J and K move between the texts, while focus is among them (part 6, D4).
  const move = (by: number) => {
    const at = items.findIndex((text) => text.key === item?.key);
    const next = items[Math.max(0, Math.min(items.length - 1, at + by))];
    if (next) setParams({ bundle: id, text: next.key });
  };
  const stale = detail.data?.bundle.state === "flagged";
  const generating = ["queued", "running"].includes(detail.data?.bundle.state ?? "");
  return (
    <>
      <header>
        <h1 className="text-[26px] font-semibold">Tracks · weave review</h1>
        <p className="text-sm text-ink-2">
          Review each explanation against its claims and goal before naming the track.
        </p>
      </header>
      {bundles.isError && <ErrorNotice error={bundles.error} />}
      <Field label="Route" className="text-sm">
        <Select
          className={FIELD}
          value={id}
          onChange={(e) => {
            setParams({ bundle: e.target.value });
            reset();
          }}
        >
          <option value="">Choose a route</option>
          {(bundles.data ?? []).map((bundle) => (
            <option key={bundle.public_id} value={bundle.public_id}>
              {bundle.goals.join(", ")} · {bundle.state} ·{" "}
              {bundle.texts.filter((text) => text.state === "approved").length}/
              {bundle.texts.length} checked
            </option>
          ))}
        </Select>
      </Field>
      {bundles.data?.length === 0 && (
        <p>No woven routes to review yet. Open a learner route to prepare its explanations.</p>
      )}
      {detail.isError && <ErrorNotice error={detail.error} />}
      {error && <ErrorNotice error={error} />}
      {stale && (
        <div role="alert" className="text-open">
          The graph or claims changed. These old texts need fresh generation and review.
          <button
            type="button"
            className={SECONDARY}
            disabled={busy}
            onClick={() => {
              reset();
              refresh.mutate();
            }}
          >
            Prepare current route
          </button>
        </div>
      )}
      {generating && <p>Preparing connecting text…</p>}
      {detail.data?.route && (
        <RouteMap
          route={detail.data.route}
          selected={item?.context.claims?.[0]?.id ?? null}
          onSelect={(node) => {
            const next = items.find((text) => text.key === `why/${node}`);
            if (next) setParams({ bundle: id, text: next.key });
          }}
        />
      )}
      {item && (
        <ShortcutScope
          label="The texts"
          keys={{ j: () => move(1), k: () => move(-1) }}
          className="grid gap-5 outline-none xl:grid-cols-[300px_minmax(0,1fr)_340px]"
        >
          <ol className="flex flex-col gap-2">
            {items.map((entry) => (
              <li key={entry.key}>
                <button
                  type="button"
                  className={`${SECONDARY} w-full justify-start`}
                  // own control: a list of tracks to pick from
                  aria-pressed={entry.key === item.key}
                  onClick={() => setParams({ bundle: id, text: entry.key })}
                >
                  {entry.key} · {entry.state}
                </button>
              </li>
            ))}
          </ol>
          <TextReview
            key={`${id}:${item.key}:${item.version}:${item.text}`}
            item={item}
            count={{
              checked: items.filter((text) => text.state === "approved").length,
              all: items.length,
            }}
            history={detail.data?.history ?? []}
            locked={stale || generating}
            busy={busy}
            onReview={(action, text, note) => {
              reset();
              review.mutate({ action, text, note });
            }}
          />
        </ShortcutScope>
      )}
      {detail.data && (
        <form
          className="flex max-w-xl flex-col gap-3 rounded-panel border border-border bg-surface p-5"
          onSubmit={(e) => {
            e.preventDefault();
            reset();
            publish.mutate();
          }}
        >
          <Field label="Track name">
            <TextInput
              className={FIELD}
              value={name}
              onChange={(e) => setName(e.target.value)}
              maxLength={120}
              required
            />
          </Field>
          <button
            type="submit"
            className={PRIMARY}
            disabled={busy || !detail.data.eligible || !name.trim()}
          >
            Publish as a named track
          </button>
          {!detail.data.eligible && (
            <p className="text-xs text-ink-3">
              Review every text on a current full route before publication.
            </p>
          )}
          {publish.isSuccess && <p role="status">Track published to the catalogue.</p>}
        </form>
      )}
    </>
  );
}
