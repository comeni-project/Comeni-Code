// Skeletons (M7, S18): an outline imported, its stubs proposed, mapped by a person and sent to
// Requests. The page chooses between a new outline and an import's view; each holds its own state
// and its own change (part 6, D6).
import { useQueryClient } from "@tanstack/react-query";
import { useSearchParams } from "react-router";
import { skeletonMoved, useSkeleton, useSkeletons } from "../../api/queries";
import type { SkeletonOut } from "../../api/schema";
import { SECONDARY } from "../../layout/buttons";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { CONTROL } from "../../ui/classes";
import { Field, Select } from "../../ui/Field";
import { ImportView } from "./ImportView";
import { NewOutline } from "./NewOutline";

const FIELD = `w-full ${CONTROL}`;

export function SkeletonsPage() {
  const [params, setParams] = useSearchParams();
  const identity = params.get("import") ?? "";
  const client = useQueryClient();
  const list = useSkeletons();
  const detail = useSkeleton(identity);
  const moved = async (made: SkeletonOut) => {
    setParams({ import: made.public_id });
    await skeletonMoved(client, made);
  };
  return (
    <>
      <header>
        <h1 className="text-[26px] font-semibold">Skeletons</h1>
        <p className="text-sm text-ink-2">
          Outline → proposed stubs and needs → human mapping → Requests.
        </p>
      </header>
      {list.isError && <ErrorNotice error={list.error} />}
      <Field label="Previous outlines" className="text-sm">
        <Select
          className={FIELD}
          value={identity}
          onChange={(e) => setParams(e.target.value ? { import: e.target.value } : {})}
        >
          <option value="">Import an outline</option>
          {(list.data ?? []).map((row) => (
            <option value={row.public_id} key={row.public_id}>
              {row.source_kind} · {row.source_version} · {row.state}
            </option>
          ))}
        </Select>
      </Field>
      {identity === "" ? (
        <NewOutline onMade={moved} />
      ) : (
        <>
          {detail.isPending && <p>Opening outline…</p>}
          {detail.isError && <ErrorNotice error={detail.error} />}
          {detail.data && <ImportView key={identity} made={detail.data} onSent={moved} />}
          <button type="button" className={SECONDARY} onClick={() => setParams({})}>
            Import another outline
          </button>
        </>
      )}
    </>
  );
}
