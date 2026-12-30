// The Author · Reviewer · Operator switch of the S14 board, drawn as Code's segmented control.

import { ROLE_LABEL } from "../../api/accounts";
import { useAuthoring } from "../../api/queries";
import type { Role } from "../../api/schema";
import { ROLES } from "../../api/vocabulary";
import { Segmented } from "../../ui/Segmented";

interface Props {
  label: string;
  value: string;
  onChange: (role: Role) => void;
  disabled?: boolean;
}

export function RoleSwitch({ label, value, onChange, disabled = false }: Props) {
  // Where lessons are not written an author has nothing to do; one who already is stays one.
  const authoring = useAuthoring();
  const roles = ROLES.filter((role) => authoring || role !== "author" || value === "author");
  return (
    <Segmented
      label={label}
      value={value as Role}
      onChange={onChange}
      disabled={() => disabled}
      options={roles.map((role) => ({ key: role, label: ROLE_LABEL[role] }))}
    />
  );
}
