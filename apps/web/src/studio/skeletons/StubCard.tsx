// One proposed stub of an outline (S18): its claim, its needs and their scores, and how a person
// maps it, or a link to the request it became.
import { Link } from "react-router";
import type { LinkTargetOut, SkeletonOut, SkeletonScoreOut, StubMapping } from "../../api/schema";
import { CONTROL } from "../../ui/classes";
import { Field, Select } from "../../ui/Field";
import { scoreText } from "../shared/refs";

const FIELD = `w-full ${CONTROL}`;
type Stub = NonNullable<SkeletonOut["result"]>["stubs"][number];

function ScoreDetails({ score }: { score: SkeletonScoreOut }) {
  return (
    <details className="mt-2">
      <summary className="cursor-pointer text-xs text-ink-3">Score parts · {score.rubric}</summary>
      <ul>
        {Object.entries(score.parts).map(([part, value]) => (
          <li className="text-xs text-ink-2" key={part}>
            {part}: {value.score}/5 · {value.reason}
          </li>
        ))}
      </ul>
    </details>
  );
}

export function StubCard({
  stub,
  made,
  mapping,
  picked,
  targets,
  onPick,
  onMap,
}: {
  stub: Stub;
  made: SkeletonOut;
  mapping: StubMapping;
  picked: boolean;
  targets: readonly LinkTargetOut[];
  onPick: (picked: boolean) => void;
  onMap: (mapping: StubMapping) => void;
}) {
  const score = made.scores.find((s) => s.key === scoreText({ kind: "stub", stub: stub.id }));
  const sent = made.sent[stub.id];
  return (
    <li className="rounded-panel border border-border bg-surface p-5">
      <div className="flex flex-wrap items-start gap-3">
        <input
          type="checkbox"
          aria-label={`Select ${stub.title}`}
          disabled={Boolean(sent)}
          checked={picked}
          onChange={(e) => onPick(e.target.checked)}
        />
        <div className="flex-1">
          <h2 className="font-semibold">{stub.title}</h2>
          <p className="mt-1 text-sm">{stub.claim}</p>
          <p className="mt-1 text-xs text-ink-3">
            {stub.region} · {stub.level}
          </p>
        </div>
        <span className="text-sm">{score ? `${score.score}/5` : "Unscored"}</span>
      </div>
      {score && (
        <>
          <p className="mt-2 text-sm text-ink-2">{score.reason}</p>
          <ScoreDetails score={score} />
        </>
      )}
      <ul className="my-3 flex flex-col gap-2">
        {(stub.needs ?? []).map((need) => {
          const scored = made.scores.find(
            (s) => s.key === scoreText({ kind: "need", stub: stub.id, target: need.target }),
          );
          return (
            <li key={need.target} className="text-sm">
              Needs {need.target} · {scored ? `${scored.score}/5` : "Unscored"}
              <p className="text-ink-2">{need.reason}</p>
              {scored && (
                <>
                  <p className="text-xs text-ink-3">{scored.reason}</p>
                  <ScoreDetails score={scored} />
                </>
              )}
            </li>
          );
        })}
      </ul>
      {sent ? (
        <Link to={`/studio/requests?state=requested&id=${sent}`} className="text-sm text-sel">
          Sent to Requests · awaiting human triage
        </Link>
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          <Field label="Mapping" className="text-sm">
            <Select
              className={FIELD}
              value={mapping.action}
              onChange={(e) =>
                onMap({
                  action: e.target.value as StubMapping["action"],
                  target: mapping.target ?? "",
                })
              }
            >
              <option value="new">New request</option>
              <option value="existing">Matches existing</option>
              <option value="merge">Merge with existing</option>
            </Select>
          </Field>
          {mapping.action !== "new" && (
            <Field label="Existing node" className="text-sm">
              <Select
                className={FIELD}
                value={mapping.target}
                onChange={(e) => onMap({ ...mapping, target: e.target.value })}
              >
                <option value="">Choose a node</option>
                {targets
                  .filter((node) => !node.draft)
                  .map((node) => (
                    <option key={node.id} value={node.id}>
                      {node.title}
                    </option>
                  ))}
              </Select>
            </Field>
          )}
        </div>
      )}
    </li>
  );
}
