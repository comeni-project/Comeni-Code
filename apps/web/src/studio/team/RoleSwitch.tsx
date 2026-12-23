// The Author · Reviewer · Operator switch of the S14 board, drawn as Code's segmented control.

import { ROLE_LABEL } from "../../api/accounts";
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
  return (
    <Segmented
      label={label}
      value={value as Role}
      onChange={onChange}
      disabled={() => disabled}
      options={ROLES.map((role) => ({ key: role, label: ROLE_LABEL[role] }))}
    />
  );
}
