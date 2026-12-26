// A callout's kind, title and Markdown (M4K.3), the three kinds the body format knows.

import { FormField } from "../../account/FormField";
import type { CalloutBlock } from "../../api/schema";
import { CALLOUT_KINDS } from "../../api/vocabulary";
import { Field, Select } from "../../ui/Field";
import { MarkdownField } from "../editing/MarkdownField";

export function CalloutFields({
  block,
  onChange,
}: {
  block: CalloutBlock;
  onChange: (block: CalloutBlock) => void;
}) {
  return (
    <>
      <div className="grid gap-2.5 sm:grid-cols-[180px_minmax(0,1fr)]">
        <div className="flex flex-col gap-1.5">
          <Field label="Kind" labelClassName="text-[13px] font-medium" className="contents">
            <Select
              value={block.callout}
              onChange={(e) =>
                onChange({ ...block, callout: e.target.value as CalloutBlock["callout"] })
              }
              className="h-10 rounded-control border border-border-2 bg-surface px-2.5 text-[14px]"
            >
              {CALLOUT_KINDS.map((kind) => (
                <option key={kind} value={kind}>
                  {kind.charAt(0).toUpperCase() + kind.slice(1)}
                </option>
              ))}
            </Select>
          </Field>
        </div>
        <FormField
          label="Title"
          value={block.title}
          onChange={(title) => onChange({ ...block, title })}
        />
      </div>
      <MarkdownField
        value={block.markdown}
        onChange={(markdown) => onChange({ ...block, markdown })}
      />
    </>
  );
}
