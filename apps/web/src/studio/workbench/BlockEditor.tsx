// One block, open (M4K.3): edited here, saved when you leave it or press Done. Unchanged, or new
// and left empty, it closes with no request; refused, it stays open with what you typed.
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Field } from "../../account/Field";
import { useDraft } from "../../api/queries";
import { refusalOf } from "../../api/refusal";
import type { TryQuestion } from "../../api/schema";
import { SECONDARY } from "../../layout/buttons";
import { ended, isEmpty } from "../../node/blockText";
import type { Block } from "../../node/body";
import { composerPath, useOpenComposer } from "../composer/open";
import { kindOf } from "./blockKinds";
import { type Edit, editImageRecord, insertBlock, updateBlock } from "./edits";
import { LeaveToSave } from "./LeaveToSave";
import { RefusalNotice } from "./RefusalNotice";
import { TryEditor } from "./TryEditor";
import { reloadDraft, useDraftEdit } from "./useDraftEdit";
import { useLeaveWarning } from "./useLeaveWarning";

export interface BlockEditorProps {
  draftId: string;
  at: number;
  insert: boolean;
  initial: Block;
  question?: TryQuestion | undefined;
  onClose: () => void;
}

/** A new block with nothing in it is not worth a request; a try is its question. */
const empty = (block: Block, question: TryQuestion | undefined): boolean =>
  block.kind === "try" ? question === undefined || question.ask.trim() === "" : isEmpty(block);

/** What is sent: hints and accepted answers without the empty lines a half-typed list has. */
const cleaned = (question: TryQuestion | undefined) =>
  question && {
    ...question,
    hints: question.hints.filter((hint) => hint.trim() !== ""),
    answer:
      question.answer.kind === "sequence"
        ? {
            ...question.answer,
            accept: (question.answer.accept ?? []).filter((form) => form.trim() !== ""),
          }
        : question.answer,
  };

export function BlockEditor({ draftId, at, insert, initial, question, onClose }: BlockEditorProps) {
  const client = useQueryClient();
  const compose = useOpenComposer(draftId);
  const edit = useDraftEdit(draftId);
  const [block, setBlock] = useState<Block>(initial);
  const [asked, setAsked] = useState(question);
  // An image's alt text is its record's, not the block's (M6IM.1).
  const cached = useDraft(draftId).data;
  const record =
    initial.kind === "image"
      ? cached?.node?.images?.find((r) => r.file === initial.file)
      : undefined;
  const [alt, setAlt] = useState(record?.alt ?? "");
  const altChanged = record !== undefined && alt.trim() !== record.alt;
  const changed =
    JSON.stringify(block) !== JSON.stringify(initial) ||
    JSON.stringify(cleaned(asked)) !== JSON.stringify(question) ||
    altChanged;
  useLeaveWarning(changed);

  const commit = () => {
    if (edit.isPending) return;
    if (!changed || (insert && empty(block, asked))) return onClose();
    const sent = ended(block);
    const q = cleaned(asked);
    if (record !== undefined) {
      // Saves in order through the draft's one queue: the caption, then the image's record; the
      // last one closes the editor.
      const saves: Edit[] = [];
      if (JSON.stringify(block) !== JSON.stringify(initial)) saves.push(updateBlock(at, sent));
      if (record !== undefined && altChanged) {
        const { file: _file, ...credit } = record;
        saves.push(editImageRecord(record.file, { ...credit, alt: alt.trim() }));
      }
      saves.forEach((save, n) => {
        edit.mutate(save, n === saves.length - 1 ? { onSuccess: onClose } : {});
      });
      return;
    }
    edit.mutate(insert ? insertBlock(at, sent, q) : updateBlock(at, sent, q), {
      onSuccess: onClose,
    });
  };
  const refusal = refusalOf(edit.error);
  return (
    <LeaveToSave
      onLeave={commit}
      className="flex flex-col gap-2.5 rounded-[10px] border-2 border-sel bg-surface p-3.5 shadow-[0_0_0_4px_var(--sel-soft)]"
    >
      <span className="font-mono text-[11px] text-ink-3">
        {insert ? `new ${block.kind}` : `${block.kind} · block ${at + 1}`}
      </span>
      {block.kind === "image" && <Field label="Alt text" value={alt} onChange={setAlt} />}
      {kindOf(block).fields?.(block, setBlock)}
      {block.kind === "try" && asked !== undefined && (
        <TryEditor
          question={asked}
          onChange={setAsked}
          figures={cached?.node?.figures ?? []}
          onCompose={(stem) => compose(composerPath(draftId, stem), commit)}
          // A figure made for the question answers it (M6FA.7); the question must be saved first,
          // and a figure question with no figure yet is not saved (CS0338): the figure's save sets it.
          {...(insert
            ? {}
            : {
                onNewFigure: () =>
                  compose(composerPath(draftId, null, { question: asked.id }), () => {
                    if (!(asked.answer.kind === "figure" && !asked.figure)) commit();
                  }),
              })}
        />
      )}
      {refusal !== null && (
        <RefusalNotice
          refusal={refusal}
          onReload={() => {
            edit.reset();
            void reloadDraft(client, draftId);
          }}
        />
      )}
      <div className="flex justify-end">
        <button type="button" className={SECONDARY} disabled={edit.isPending} onClick={commit}>
          Done
        </button>
      </div>
    </LeaveToSave>
  );
}
