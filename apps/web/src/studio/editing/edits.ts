// Every change a workbench makes, as a command (M4K.2; part 7 spec, E4): the API's own edit class,
// read by its `kind`, sent to one endpoint. `sendEdit` adds the revision and sends it; nothing else
// writes. Two changes carry more than an edit: an uploaded image's file, and an image from Commons,
// which the server fetches first.
import { sendForm, sendJson } from "../../api/client";
import type {
  AddImage,
  CheckedOut,
  CommonsIn,
  EditIn,
  ExamQuestion,
  FigureAssociationIn,
  ImageRecord,
  Link,
  LinkKind,
  Resource,
  SavedOut,
  SetFields,
  SetImageRecord,
  TryQuestion,
} from "../../api/schema";
import type { Block } from "../../body/body";

/** An edit as the API reads it: one of the content format's edit classes. */
export type Command = EditIn["edit"];

export type Edit =
  /** An edit; an AI figure's proposal is kept with the save that places it (M5). */
  | { edit: Command; proposal?: FigureAssociationIn; upload?: undefined }
  /** A file and the edit that records it (M6IM.4). */
  | { edit: AddImage | SetImageRecord; upload: Blob }
  /** An image fetched from Commons with its credit (M6IM.4). */
  | { commons: Omit<CommonsIn, "revision"> }
  /** An AI proposal kept as it stands, the server making its edit (M5). */
  | { accept: { proposal: string; based_on: number; resolutions: Record<string, unknown> } };

const sent = (edit: Command): Edit => ({ edit });

export const fields = (change: Omit<SetFields, "kind">): Edit =>
  sent({ kind: "set-fields", ...change });

export const links = (kind: LinkKind, list: Link[]): Edit =>
  sent({ kind: "set-links", link_kind: kind, links: list });

export const insertBlock = (at: number, block: Block, question?: TryQuestion): Edit =>
  sent({ kind: "insert-block", at, block, question: question ?? null });

export const updateBlock = (at: number, block: Block, question?: TryQuestion): Edit =>
  sent({ kind: "update-block", at, block, question: question ?? null });

export const moveBlock = (at: number, to: number): Edit => sent({ kind: "move-block", at, to });

export const deleteBlock = (at: number): Edit => sent({ kind: "delete-block", at });

export const resources = (list: Resource[]): Edit =>
  sent({ kind: "set-resources", resources: list });

export const addExam = (question: ExamQuestion): Edit =>
  sent({ kind: "add-exam-question", question });

export const updateExam = (id: string, question: ExamQuestion): Edit =>
  sent({ kind: "update-exam-question", question_id: id, question });

export const deleteExam = (id: string): Edit =>
  sent({ kind: "delete-exam-question", question_id: id });

/** An image from Commons: its file and credit fetched by the API, placed at `at` (M6IM.4). */
export const addImageFromCommons = (
  at: number,
  link: string,
  alt: string,
  caption: string,
): Edit => ({ commons: { at, link, alt, caption } });

/** An uploaded image: its file, its record and its block, one save (M6IM.4). A source is
 * optional (#360): null when there is none. */
export const addImageUpload = (
  at: number,
  upload: Blob,
  record: ImageRecord,
  caption: string,
): Edit => ({ edit: { kind: "add-image", at, record, caption }, upload });

export const editImageRecord = (record: ImageRecord): Edit =>
  sent({ kind: "set-image-record", record });

/** The image whole: its block, its record and its file (M6IM.3). */
export const removeImage = (file: string): Edit => sent({ kind: "remove-image", file });

/** A new figure from the composer (M6CO.2): its file as written, under a free stem after its
 * component, and its block at `at`, in one save. */
export const addFigureFile = (at: number, text: string, caption: string): Edit =>
  sent({ kind: "add-figure", at, text, caption });

/** A new figure made for a question, which it answers: no block on the page (M6FA.7). */
export const addFigureFor = (question: string, text: string): Edit =>
  sent({ kind: "add-figure", question, text });

/** A figure's file replaced by `text`, kept as written; refused unless it validates. */
export const setFigure = (stem: string, text: string): Edit =>
  sent({ kind: "set-figure", stem, text });

/** The figure whole: its file, its blocks, a try question's figure and each stem's (M6FG.5). */
export const removeFigure = (stem: string): Edit => sent({ kind: "remove-figure", stem });

/** problem.yaml whole, kept as written; its block is added at the body's end when missing (M6PR.6). */
export const setProblem = (text: string): Edit => sent({ kind: "set-problem", text });

/** problem.yaml and its block, gone together (M6PR.6). */
export const removeProblem = (): Edit => sent({ kind: "remove-problem" });

/** The same edit, kept with an AI figure's proposal. */
export const withProposal = (edit: Edit, proposal: FigureAssociationIn): Edit =>
  "edit" in edit && edit.upload === undefined ? { ...edit, proposal } : edit;

export function sendEdit(id: string, revision: number, change: Edit): Promise<SavedOut> {
  const draft = `/api/studio/drafts/${id}`;
  if ("accept" in change) {
    const { proposal, ...body } = change.accept;
    return sendJson<SavedOut>("POST", `${draft}/ai/proposals/${proposal}/accept`, body);
  }
  if ("commons" in change) {
    return sendJson<SavedOut>("POST", `${draft}/images/commons`, { ...change.commons, revision });
  }
  if (change.upload !== undefined) {
    const form = new FormData();
    form.append("body", JSON.stringify({ revision, edit: change.edit }));
    form.append("upload", change.upload);
    return sendForm<SavedOut>(`${draft}/images`, form);
  }
  const body: EditIn = { revision, edit: change.edit, proposal: change.proposal ?? null };
  return sendJson<SavedOut>("POST", `${draft}/edits`, body);
}

/** An edit checked as its save would check it, storing nothing (part 8 spec, K5): what the
 * composer and the problem tab ask while an author types. */
export function checkEdit(
  id: string,
  revision: number,
  change: { edit: Command; proposal?: FigureAssociationIn },
): Promise<CheckedOut> {
  const body: EditIn = {
    revision,
    edit: change.edit,
    proposal: change.proposal ?? null,
    dry_run: true,
  };
  return sendJson<CheckedOut>("POST", `/api/studio/drafts/${id}/edits`, body);
}
