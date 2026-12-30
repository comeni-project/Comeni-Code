// Add a person (S14): the account is made at once. The address and role are shown back first, since
// a mistyped address would be mailed a way in.
import { useMutation } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { addPerson } from "../../api/people";
import { useAuthoring, usePeopleChange } from "../../api/queries";
import type { PasswordLinkOut } from "../../api/schema";
import { PRIMARY, SECONDARY } from "../../layout/buttons";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { FormField } from "../../ui/FormField";
import { type Held, heldName, RoleSwitch } from "./RoleSwitch";

export function AddPerson({ onAdded }: { onAdded: (made: PasswordLinkOut) => void }) {
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [role, setRole] = useState<Held>("");
  const [checking, setChecking] = useState(false);
  const authoring = useAuthoring();
  // Each step takes the focus the one before it held: the first field, or the button that adds.
  const form = useRef<HTMLFormElement>(null);
  // biome-ignore lint/correctness/useExhaustiveDependencies: moved by the step, not by what it reads
  useEffect(() => {
    form.current?.querySelector<HTMLElement>("input, button")?.focus();
  }, [checking]);
  const changed = usePeopleChange();
  const add = useMutation({
    mutationFn: () => addPerson({ email, name, role }),
    onSuccess: (made) => onAdded(made),
    onError: () => setChecking(false),
    onSettled: changed,
  });
  return (
    <form
      ref={form}
      className="flex flex-col gap-2.5 rounded-panel border border-border bg-surface px-5 py-[18px]"
      onSubmit={(event) => {
        event.preventDefault();
        if (checking) add.mutate();
        else setChecking(true);
      }}
    >
      <h2 className="text-[14.5px] font-semibold">Add a person</h2>
      {checking ? (
        <div className="flex flex-wrap items-center gap-3">
          <p className="text-[14.5px]">
            Add <b className="font-semibold">{email.trim()}</b> as{" "}
            <b className="font-semibold">{heldName(role).toLowerCase()}</b>?
          </p>
          <button type="submit" className={PRIMARY} disabled={add.isPending}>
            Add
          </button>
          <button type="button" className={SECONDARY} onClick={() => setChecking(false)}>
            Change
          </button>
        </div>
      ) : (
        <div className="grid items-end gap-3 xl:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)_auto_auto]">
          <FormField label="Email" type="email" value={email} onChange={setEmail} />
          <FormField label="Name (optional)" value={name} onChange={setName} />
          <div className="flex flex-col gap-1.5">
            <span className="text-[13px] font-medium">Role</span>
            <RoleSwitch label="Role for the new person" value={role} onChange={setRole} />
          </div>
          <button type="submit" className={PRIMARY} disabled={email.trim() === ""}>
            Continue
          </button>
        </div>
      )}
      {add.error !== null && <ErrorNotice error={add.error} />}
      <p className="text-[12.5px] text-ink-3">
        {authoring
          ? "Authors write; reviewers also approve; operators also land and run the site. "
          : "Reviewers approve tracks; operators also run the site. "}
        Only people who are 13 or older. When someone leaves, remove them, so nobody given their
        address later can get in.
      </p>
    </form>
  );
}
