// Learner · Author · Reviewer · Operator (the S14 board), drawn as Code's segmented control.

import { ROLE_LABEL } from "../../api/accounts";
import { useAuthoring } from "../../api/queries";
import type { RoleIn } from "../../api/schema";
import { ROLES } from "../../api/vocabulary";
import { Segmented } from "../../ui/Segmented";

export type Held = RoleIn["role"];

export const heldName = (role: string): string =>
  ROLES.some((known) => known === role) ? ROLE_LABEL[role as (typeof ROLES)[number]] : "Learner";

interface Props {
  label: string;
  value: Held;
  onChange: (role: Held) => void;
  disabled?: boolean;
}

export function RoleSwitch({ label, value, onChange, disabled = false }: Props) {
  // Where lessons are not written an author has nothing to do; one who already is stays one.
  const authoring = useAuthoring();
  const roles = ROLES.filter((role) => authoring || role !== "author" || value === "author");
  return (
    <Segmented<Held>
      label={label}
      value={value}
      onChange={onChange}
      disabled={() => disabled}
      options={(["", ...roles] as const).map((role) => ({ key: role, label: heldName(role) }))}
    />
  );
}
