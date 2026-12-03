import { useRouteText } from "../api/queries";
import type { RouteTextOut } from "../api/schema";

function Words({ item }: { item: RouteTextOut }) {
  if (!item.text || !["ready", "approved"].includes(item.state)) return null;
  return (
    <div className="rounded-control border border-border bg-surface p-3 text-sm text-ink-2">
      <p className="whitespace-pre-wrap">{item.text}</p>
      {item.state !== "approved" && (
        <p className="mt-1 text-xs text-ink-3">
          {item.origin === "person" ? "Not yet reviewed" : "AI connecting text · not yet reviewed"}
        </p>
      )}
    </div>
  );
}
export function GoalWords({ goals, node }: { goals: string[]; node: string }) {
  const bundle = useRouteText(goals);
  const item = bundle?.texts.find((text) => text.key === `why/${node}`);
  return !item || bundle?.state === "flagged" ? null : (
    <div className="mx-4 my-3 sm:mx-9">
      <Words item={item} />
    </div>
  );
}

/** The bridge keys between consecutive stops of this page's route: the bundle is woven for the
 * goals with nothing known, so a learner's route is a part of it (decisions spec D1). */
const bridges = (stops: string[]) =>
  new Set(stops.slice(1).map((stop, at) => `bridge/${stops[at]}/${stop}`));

export function RouteWords({ goals, stops }: { goals: string[]; stops: string[] }) {
  const bundle = useRouteText(goals);
  if (bundle?.state !== "ready") return null;
  const shown = bridges(stops);
  return (
    <section aria-label="How the route connects" className="flex flex-col gap-3">
      {bundle.texts
        .filter((item) => item.kind === "introduction")
        .map((item) => (
          <Words key={item.key} item={item} />
        ))}
      <details>
        <summary className="cursor-pointer text-sm text-ink-2">Between the stops</summary>
        <ol className="mt-3 flex flex-col gap-3">
          {bundle.texts
            .filter((item) => item.kind === "bridge" && shown.has(item.key))
            .map((item) => (
              <li key={item.key}>
                <p className="mb-1 text-xs text-ink-3">
                  {item.key.slice(7).replaceAll("/", " → ")}
                </p>
                <Words item={item} />
              </li>
            ))}
        </ol>
      </details>
    </section>
  );
}
