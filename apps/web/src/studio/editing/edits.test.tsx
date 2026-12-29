import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { queryKeys } from "../../api/queries";
import { refusalOf } from "../../api/refusal";
import type { DraftOut, ExamQuestion } from "../../api/schema";
import { answering } from "../../test-kit.fixture";
import {
  addExam,
  addImageUpload,
  deleteBlock,
  deleteExam,
  fields,
  insertBlock,
  moveBlock,
  sendEdit,
  updateExam,
} from "./edits";
import { follow, useDraftEdit } from "./useDraftEdit";

afterEach(() => vi.unstubAllGlobals());

const draft = (revision: number) => ({ public_id: "d-1", revision }) as DraftOut;

describe("edit commands", () => {
  it("sends the edit itself, with the revision, to the one endpoint", async () => {
    const fake = answering({
      "POST /api/studio/drafts/d-1/edits set-fields": { body: { draft: draft(4) } },
    });
    await sendEdit("d-1", 3, fields({ title: "k-mers" }));
    expect(fake.mock.calls[0]?.[0]).toBe("/api/studio/drafts/d-1/edits");
    expect(JSON.parse(String(fake.mock.calls[0]?.[1]?.body))).toEqual({
      revision: 3,
      edit: { kind: "set-fields", title: "k-mers" },
      proposal: null,
    });
  });

  it("sends an upload as its file beside the edit, as JSON", async () => {
    const fake = answering({ "POST /api/studio/drafts/d-1/images": { body: { draft: draft(4) } } });
    const record = { file: "a.png", alt: "A.", author: "Ada", source: null, licence: "CC0 1.0" };
    await sendEdit("d-1", 3, addImageUpload(1, new Blob(["png"]), record, "A caption."));
    const form = fake.mock.calls[0]?.[1]?.body as FormData;
    expect(JSON.parse(String(form.get("body")))).toEqual({
      revision: 3,
      edit: { kind: "add-image", at: 1, record, caption: "A caption." },
    });
    expect(form.get("upload")).toBeInstanceOf(Blob);
  });

  it("names an exam question by its id", () => {
    const q = { id: "k-mers-q1" } as ExamQuestion;
    expect(addExam(q)).toEqual({ edit: { kind: "add-exam-question", question: q } });
    expect(updateExam("k-mers-q1", q)).toEqual({
      edit: { kind: "update-exam-question", question_id: "k-mers-q1", question: q },
    });
    expect(deleteExam("k-mers-q1")).toEqual({
      edit: { kind: "delete-exam-question", question_id: "k-mers-q1" },
    });
  });

  it("names a block by its place", () => {
    expect(moveBlock(1, 3)).toEqual({ edit: { kind: "move-block", at: 1, to: 3 } });
    expect(deleteBlock(2)).toEqual({ edit: { kind: "delete-block", at: 2 } });
    expect(insertBlock(0, { kind: "text", markdown: "Hi" })).toEqual({
      edit: {
        kind: "insert-block",
        at: 0,
        block: { kind: "text", markdown: "Hi" },
        question: null,
      },
    });
  });
});

describe("useDraftEdit", () => {
  const wrapper =
    (client: QueryClient) =>
    ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    );

  it("writes the saved draft into the cache, and the next edit carries its revision", async () => {
    const client = new QueryClient();
    client.setQueryData(queryKeys.draft("d-1"), draft(3));
    const fake = answering({
      "POST /api/studio/drafts/d-1/edits set-fields": (init) => ({
        body: { draft: draft(JSON.parse(String(init?.body)).revision + 1), warnings: [] },
      }),
    });
    const { result } = renderHook(() => useDraftEdit("d-1"), { wrapper: wrapper(client) });
    await act(() => result.current.mutateAsync(fields({ title: "a" })));
    await act(() => result.current.mutateAsync(fields({ title: "b" })));
    expect(client.getQueryData<DraftOut>(queryKeys.draft("d-1"))?.revision).toBe(5);
    expect(fake.mock.calls.map(([, init]) => JSON.parse(String(init?.body)).revision)).toEqual([
      3, 4,
    ]);
    expect(fake.mock.calls.every(([url]) => url.endsWith("/edits"))).toBe(true);
  });

  it("runs two saves left at once one after another, the second on the first's revision (#255)", async () => {
    const client = new QueryClient();
    client.setQueryData(queryKeys.draft("d-1"), draft(3));
    const fake = answering({
      "POST /api/studio/drafts/d-1/edits set-fields": (init) => ({
        body: { draft: draft(JSON.parse(String(init?.body)).revision + 1), warnings: [] },
      }),
    });
    const { result } = renderHook(() => [useDraftEdit("d-1"), useDraftEdit("d-1")] as const, {
      wrapper: wrapper(client),
    });
    await act(() =>
      Promise.all([
        result.current[0].mutateAsync(fields({ title: "a" })),
        result.current[1].mutateAsync(fields({ claim: "b" })),
      ]),
    );
    expect(fake.mock.calls.map(([, init]) => JSON.parse(String(init?.body)).revision)).toEqual([
      3, 4,
    ]);
  });

  it("says a stale save is stale, keeping the API's sentence", async () => {
    const client = new QueryClient();
    client.setQueryData(queryKeys.draft("d-1"), draft(3));
    answering({
      "POST /api/studio/drafts/d-1/edits set-fields": {
        status: 409,
        body: { detail: "This draft has moved on.", code: "CA0203" },
      },
    });
    const { result } = renderHook(() => useDraftEdit("d-1"), { wrapper: wrapper(client) });
    act(() => result.current.mutate(fields({ title: "a" })));
    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(refusalOf(result.current.error)).toEqual({
      sentence: "This draft has moved on.",
      code: "CA0203",
      problems: [],
      items: [],
      entry: null,
      stale: true,
    });
  });
});

describe("follow", () => {
  it("follows a block through inserts, moves and deletes as the API makes them", () => {
    const text = { kind: "text", markdown: "x" } as const;
    expect(follow(2, [insertBlock(0, text)])).toBe(3);
    expect(follow(2, [insertBlock(3, text)])).toBe(2);
    expect(follow(2, [moveBlock(0, 4)])).toBe(1);
    expect(follow(2, [moveBlock(4, 0)])).toBe(3);
    expect(follow(2, [moveBlock(2, 0)])).toBe(0);
    expect(follow(2, [deleteBlock(0)])).toBe(1);
    expect(follow(2, [deleteBlock(2)])).toBeNull();
    expect(follow(2, [fields({ title: "a" }), insertBlock(0, text), deleteBlock(1)])).toBe(2);
  });
});
