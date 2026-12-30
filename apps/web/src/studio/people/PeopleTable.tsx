// The team or the learners (S14): a role switch and a menu per person. A change asks first,
// in the row, so arrow keys pass over roles without saving them; a refusal shows above the table.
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
import { type Held, heldName, RoleSwitch } from "./RoleSwitch";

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

/** What was chosen for a person and waits for a yes. */
type Asked =
  | { who: string; what: "deactivate" | "remove" }
  | { who: string; what: "role"; to: Held };

const act = (asked: Asked): Promise<unknown> => {
  if (asked.what === "role") return changeRole(asked.who, asked.to);
  return asked.what === "remove" ? removePerson(asked.who) : deactivate(asked.who);
};

/** The question: what it asks, what follows, and its button. */
function question(asked: Asked, person: PersonOut, you: boolean) {
  const name = person.name || person.email;
  switch (asked.what) {
    case "role":
      return {
        asks: you
          ? `Make yourself ${heldName(asked.to).toLowerCase()}?`
          : `Make ${name} ${heldName(asked.to).toLowerCase()}?`,
        says: you
          ? "You will no longer run this site, and links you made stop working."
          : "A password link they have not used stops working.",
        go: "Change role",
      };
    case "deactivate":
      return {
        asks: `Deactivate ${name}?`,
        says: "They will be signed out everywhere, and cannot sign in until you reactivate the account. Nothing is lost.",
        go: "Deactivate",
      };
    case "remove":
      return {
        asks: `Remove ${name}?`,
        says: "Their answers and what they know are deleted for good. Work in Studio stays, as a former member’s. The address is free for a new account.",
        go: "Remove",
      };
  }
}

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
  const [asked, setAsked] = useState<Asked | null>(null);
  const link = useMutation({ mutationFn: newPasswordLink, onSuccess: onLink, onSettled: changed });
  const back = useMutation({ mutationFn: reactivate, onSettled: changed });
  const change = useMutation({
    mutationFn: act,
    onSuccess: (_, { who }) => onChanged(who),
    onSettled: async () => {
      await changed(); // the row first, so its switch never shows the old role again
      setAsked(null);
    },
  });
  const all = [link, back, change];
  // The refusal of the last thing asked, not of one before it.
  const last = all.reduce((a, b) => (b.submittedAt > a.submittedAt ? b : a));

  function menu(person: PersonOut): MenuItem[] {
    const id = person.public_id;
    const stop = (what: "deactivate" | "remove") => () => setAsked({ who: id, what });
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

  /** The role its switch shows: the one waiting for a yes, else the stored one. */
  const chosen = (person: PersonOut): Held =>
    asked?.what === "role" && asked.who === person.public_id ? asked.to : (person.role as Held);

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
                      value={chosen(person)}
                      onChange={(to) =>
                        setAsked(
                          to === person.role ? null : { who: person.public_id, what: "role", to },
                        )
                      }
                      disabled={change.isPending}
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
              {asked?.who === person.public_id && (
                <tr>
                  <td colSpan={5} className="px-[18px] pb-4">
                    <Question
                      {...question(asked, person, person.public_id === you)}
                      busy={change.isPending}
                      onYes={() => change.mutate(asked)}
                      onNo={() => setAsked(null)}
                    />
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

interface QuestionProps {
  asks: string;
  says: string;
  go: string;
  busy: boolean;
  onYes: () => void;
  onNo: () => void;
}

function Question({ asks, says, go, busy, onYes, onNo }: QuestionProps) {
  return (
    <div className="flex flex-wrap items-center gap-3 rounded-control bg-bg px-4 py-3">
      <p className="min-w-60 flex-1 text-[13.5px]">
        <b className="font-semibold">{asks}</b> {says}
      </p>
      <button type="button" className={SECONDARY} disabled={busy} onClick={onYes}>
        {go}
      </button>
      <button type="button" className={SECONDARY} disabled={busy} onClick={onNo}>
        Cancel
      </button>
    </div>
  );
}
