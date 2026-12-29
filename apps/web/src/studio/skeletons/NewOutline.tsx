// An outline to import (S18): its source, version and licence, the outline itself, and the
// importer's confirmation that it may be used.
import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import type { SkeletonOut } from "../../api/schema";
import { importSkeleton } from "../../api/skeletons";
import { SKELETON_SOURCES } from "../../api/vocabulary";
import { PRIMARY } from "../../layout/buttons";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { CONTROL } from "../../ui/classes";
import { Field, Select, TextArea, TextInput } from "../../ui/Field";

const FIELD = `w-full ${CONTROL}`;

export function NewOutline({ onMade }: { onMade: (made: SkeletonOut) => Promise<void> | void }) {
  const [kind, setKind] = useState<string>(SKELETON_SOURCES[0]);
  const [url, setUrl] = useState("");
  const [version, setVersion] = useState("");
  const [licence, setLicence] = useState("");
  const [outline, setOutline] = useState("");
  const [rights, setRights] = useState(false);
  const made = useMutation({
    mutationFn: () => importSkeleton({ kind, url, version, licence, outline, rights }),
    onSuccess: onMade,
  });
  return (
    <>
      {made.isError && <ErrorNotice error={made.error} />}
      <form
        className="flex max-w-3xl flex-col gap-3 rounded-panel border border-border bg-surface p-5"
        onSubmit={(e) => {
          e.preventDefault();
          if (!made.isPending) made.mutate();
        }}
      >
        <Field label="Outline source">
          <Select className={FIELD} value={kind} onChange={(e) => setKind(e.target.value)}>
            {SKELETON_SOURCES.map((value) => (
              <option key={value}>{value}</option>
            ))}
          </Select>
        </Field>
        <Field label="Source URL">
          <TextInput
            className={FIELD}
            type="url"
            required
            maxLength={1000}
            value={url}
            onChange={(e) => setUrl(e.target.value)}
          />
        </Field>
        <div className="grid gap-3 md:grid-cols-2">
          <Field label="Source version">
            <TextInput
              className={FIELD}
              required
              maxLength={240}
              value={version}
              onChange={(e) => setVersion(e.target.value)}
            />
          </Field>
          <Field label="Licence">
            <TextInput
              className={FIELD}
              required
              maxLength={240}
              value={licence}
              onChange={(e) => setLicence(e.target.value)}
            />
          </Field>
        </div>
        <Field label="Paste the outline">
          <TextArea
            className={FIELD}
            rows={12}
            required
            maxLength={16000}
            value={outline}
            onChange={(e) => setOutline(e.target.value)}
          />
        </Field>
        <label className="text-sm">
          <input type="checkbox" checked={rights} onChange={(e) => setRights(e.target.checked)} /> I
          confirm this outline may be used for these proposals.
        </label>
        <p className="text-xs text-ink-3">
          Use public or openly licensed outlines from the listed sources. Khan Academy is a human
          reference and linked resource, not an import source.
        </p>
        <button type="submit" className={PRIMARY} disabled={made.isPending || !rights}>
          {made.isPending ? "Importing…" : "Propose stubs"}
        </button>
      </form>
    </>
  );
}
