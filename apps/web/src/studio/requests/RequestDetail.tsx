// One request, open (S7): what was asked, by whom and how often, the model's suggestions to merge
// it with (a person decides), the routes it blocks, and its decision history.
import { useMutation } from "@tanstack/react-query";
import { DECIDING, regroupRequest } from "../../api/requests";
import type { ContentRequestOut } from "../../api/schema";
import { TRIAGED } from "../../api/vocabulary";
import { SECONDARY } from "../../layout/buttons";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { mergeText } from "../shared/refs";
import { among } from "./decision";
import { ProposalDetails } from "./ProposalDetails";

export function RequestDetail({
  active,
  busy,
  onUseTarget,
  onSettled,
}: {
  active: ContentRequestOut | undefined;
  busy: boolean;
  /** A suggestion taken as the decision's merge target, with its reason. */
  onUseTarget: (target: string, reason: string) => void;
  onSettled: () => unknown;
}) {
  const regroup = useMutation({
    mutationKey: DECIDING,
    mutationFn: () => regroupRequest(active?.public_id ?? ""),
    onSettled,
  });
  return (
    <>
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
            <p className="text-xs text-ink-3">Suggestions unavailable. You can triage by hand.</p>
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
                  onClick={() =>
                    onUseTarget(
                      mergeText({
                        kind: suggestion.kind === "node" ? "node" : "request",
                        id: String(suggestion.target),
                      }),
                      String(suggestion.reason),
                    )
                  }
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
              regroup.isPending ||
              ["pending", "running"].includes(active.grouping_state) ||
              !among(TRIAGED, active.state)
            }
            onClick={() => regroup.mutate()}
          >
            Refresh suggestions
          </button>
          {regroup.isError && <ErrorNotice error={regroup.error} />}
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
    </>
  );
}
