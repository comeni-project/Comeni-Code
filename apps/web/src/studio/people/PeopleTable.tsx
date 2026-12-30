// The team or the learners (S14): a role switch and a menu per person. Stopping someone asks first,
// in the row; a refusal shows above the table, and the switch keeps showing the stored role.
import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import {
  changeRole,
  deactivate,
  newPasswordLink,
  reactivate,
  removePerson,
} from "../../api/people";
import { usePeopleChange } from "../../api/queries";
import type { PasswordLinkOut, PersonOut, PersonState } from "../../api/schema";
import { SECONDARY } from "../../layout/buttons";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { type MenuItem, MoreMenu } from "../../layout/MoreMenu";
import { type Held, RoleSwitch } from "./RoleSwitch";

const CELL = "px-[18px] py-3 text-left text-[13.5px]";
const HEAD = "px-[18px] py-2 text-left text-[12px] font-medium text-ink-3";

const STATE: Record<PersonState, string> = {
  active: "Active",
  "no-password": "Password not set",
  "not-verified": "Address not verified",
  deactivated: "Deactivated",
};

function StateTag({ state }: { state: PersonState }) {
  const look =
    state === "active"
      ? "bg-line-soft font-semibold text-btn"
      : "border border-border-2 font-medium text-ink-2";
  return (
    <span className={`rounded-pill px-2.5 py-0.5 text-[11.5px] whitespace-nowrap ${look}`}>
      {STATE[state]}
    </span>
  );
}

type Ending = "deactivate" | "remove";
const ENDING: Record<Ending, { act: (id: string) => Promise<unknown>; go: string; says: string }> =
  {
    deactivate: {
      act: deactivate,
      go: "Deactivate",
      says: "They will be signed out everywhere, and cannot sign in until you reactivate the account. Nothing is lost.",
    },
    remove: {
      act: removePerson,
      go: "Remove",
      says: "Their answers and what they know are deleted for good. Work in Studio stays, as a former member’s. The address is free for a new account.",
    },
  };

interface Props {
  people: PersonOut[];
  you: string | undefined;
  onLink: (made: PasswordLinkOut) => void;
  /** An account was changed, which ends its links. */
  onChanged: (id: string) => void;
  onHistory: (person: PersonOut) => void;
}

export function PeopleTable({ people, you, onLink, onChanged, onHistory }: Props) {
  const changed = usePeopleChange();
  const [ending, setEnding] = useState<{ who: string; how: Ending } | null>(null);
  const role = useMutation({
    mutationFn: ({ id, to }: { id: string; to: Held }) => changeRole(id, to),
    onSuccess: (_, { id }) => onChanged(id),
    onSettled: changed,
  });
  const link = useMutation({ mutationFn: newPasswordLink, onSuccess: onLink, onSettled: changed });
  const back = useMutation({ mutationFn: reactivate, onSettled: changed });
  const end = useMutation({
    mutationFn: ({ who, how }: { who: string; how: Ending }) => ENDING[how].act(who),
    onSuccess: (_, { who }) => onChanged(who),
    onSettled: async () => {
      setEnding(null);
      await changed();
    },
  });
  const all = [role, link, back, end];
  // The refusal of the last thing asked, not of one before it.
  const last = all.reduce((a, b) => (b.submittedAt > a.submittedAt ? b : a));

  function menu(person: PersonOut): MenuItem[] {
    const id = person.public_id;
    const stop = (how: Ending) => () => setEnding({ who: id, how });
    const history = { name: "History", onPick: () => onHistory(person) };
    const remove = { name: "Remove…", onPick: stop("remove") };
    if (person.state === "not-verified") return [history, remove];
    if (person.state === "deactivated") {
      return [{ name: "Reactivate", onPick: () => back.mutate(id) }, history, remove];
    }
    return [
      { name: "New password link", onPick: () => link.mutate(id) },
      history,
      { name: "Deactivate…", onPick: stop("deactivate") },
      remove,
    ];
  }

  return (
    <div className="flex flex-col gap-3">
      {last.error !== null && <ErrorNotice error={last.error} />}
      {/* From lg the table fits, and a row's menu may hang below it. */}
      <div className="overflow-x-auto rounded-panel border border-border bg-surface lg:overflow-visible">
        <table className="w-full border-collapse">
          <thead>
            <tr>
              <th className={HEAD}>Name</th>
              <th className={HEAD}>Email</th>
              <th className={HEAD}>Role</th>
              <th className={HEAD}>State</th>
              <th className={HEAD}>
                <span className="sr-only">Actions</span>
              </th>
            </tr>
          </thead>
          {people.map((person) => (
            <tbody key={person.public_id}>
              <tr className="border-t border-border">
                <td className={`${CELL} font-medium`}>{person.name || "—"}</td>
                <td className={`${CELL} break-all text-ink-2`}>{person.email}</td>
                <td className={CELL}>
                  {person.state === "not-verified" ? (
                    <span className="text-ink-3">—</span>
                  ) : (
                    <RoleSwitch
                      label={`Role for ${person.email}`}
                      value={person.role as Held}
                      onChange={(to) => role.mutate({ id: person.public_id, to })}
                      disabled={role.isPending}
                    />
                  )}
                </td>
                <td className={CELL}>
                  {person.public_id === you ? (
                    <span className="text-ink-3">you</span>
                  ) : (
                    <StateTag state={person.state} />
                  )}
                </td>
                <td className={`${CELL} w-px`}>
                  {person.public_id !== you && <MoreMenu items={menu(person)} />}
                </td>
              </tr>
              {ending?.who === person.public_id && (
                <tr>
                  <td colSpan={5} className="px-[18px] pb-4">
                    <div className="flex flex-wrap items-center gap-3 rounded-control bg-bg px-4 py-3">
                      <p className="min-w-60 flex-1 text-[13.5px]">
                        <b className="font-semibold">
                          {ENDING[ending.how].go} {person.name || person.email}?
                        </b>{" "}
                        {ENDING[ending.how].says}
                      </p>
                      <button
                        type="button"
                        className={SECONDARY}
                        disabled={end.isPending}
                        onClick={() => end.mutate(ending)}
                      >
                        {ENDING[ending.how].go}
                      </button>
                      <button type="button" className={SECONDARY} onClick={() => setEnding(null)}>
                        Cancel
                      </button>
                    </div>
                  </td>
                </tr>
              )}
            </tbody>
          ))}
        </table>
      </div>
    </div>
  );
}
