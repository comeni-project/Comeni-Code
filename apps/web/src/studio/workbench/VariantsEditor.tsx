// How a question varies (M8.6 spec, V6), in the answer's place: the kit that draws it, the params
// it draws within, and the values the stem and the rationale may name.
import { useQuestionKits } from "../../api/queries";
import type { QuestionKitOut, Varied } from "../../api/schema";
import { told } from "../../body/grading";
import type { Schema } from "../../figures/types";
import { ErrorNotice } from "../../layout/ErrorNotice";
import type { Path, Value } from "../../yaml/document";
import { ParamsForm } from "../editing/ParamsForm";

/** `params` with one value changed, or one end of a range. */
function changed(params: Varied["params"], [, name, at]: Path, value: Value) {
  const key = String(name);
  if (at === undefined) return { ...params, [key]: value };
  const range = [...((params[key] as unknown[] | undefined) ?? [])];
  range[Number(at)] = value;
  return { ...params, [key]: range };
}

export function VariantsEditor({
  variants,
  onKit,
  onParams,
}: {
  variants: Varied;
  onKit: (kit: QuestionKitOut) => void;
  onParams: (params: Varied["params"]) => void;
}) {
  const kits = useQuestionKits();
  if (kits.isError) return <ErrorNotice error={kits.error} />;
  if (kits.data === undefined) return null;
  const kit = kits.data.find((one) => one.name === variants.kit);
  const slots = kit ? [...kit.slots, ...(told(kit.kind) ? ["answer"] : [])] : [];
  return (
    <>
      <select
        aria-label="Kit"
        value={kit?.name ?? ""}
        onChange={(event) => {
          const next = kits.data.find((one) => one.name === event.target.value);
          if (next) onKit(next);
        }}
        className="h-9 self-start rounded-control border border-border-2 bg-surface px-2.5 text-[13.5px]"
      >
        {kits.data.map((one) => (
          <option key={one.name} value={one.name}>
            {one.name}
          </option>
        ))}
      </select>
      {kit && (
        <>
          <p className="text-[12.5px] text-ink-2">{kit.about}</p>
          <ParamsForm
            schema={kit.params_schema as Schema}
            root={["params"]}
            value={variants.params}
            onSet={(path, value) => onParams(changed(variants.params, path, value))}
            findings={[]}
          />
          <p className="flex flex-wrap items-center gap-1.5 text-[12.5px] text-ink-2">
            Use in the words:
            {slots.map((slot) => (
              <code key={slot} className="rounded-[5px] bg-bg px-1.5 py-px text-[12px] text-ink">
                {`{{${slot}}}`}
              </code>
            ))}
          </p>
        </>
      )}
    </>
  );
}
