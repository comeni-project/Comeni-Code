import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { DraftNodeOut } from "../../api/schema";
import {
  type Answer,
  answering,
  holding,
  renderAt,
  sentEdit,
  signedInAs,
} from "../../test-kit.fixture";
import { DRAFT, NODE } from "./draft.fixture";
import { WorkbenchPage } from "./WorkbenchPage";

afterEach(() => vi.unstubAllGlobals());

const saved = (revision: number, blocks: DraftNodeOut["blocks"] = NODE.blocks): Answer => ({
  body: { draft: { ...DRAFT, revision, node: { ...NODE, blocks } }, warnings: [] },
});
const bench = (extra: Record<string, Answer> = {}, blocks = NODE.blocks) => {
  const fake = answering({
    "GET /api/me": signedInAs("author"),
    "GET /api/studio/drafts/d-1": { body: { ...DRAFT, node: { ...NODE, blocks } } },
    ...extra,
  });
  renderAt("/studio/drafts/d-1", <Route path="/studio/drafts/:id" element={<WorkbenchPage />} />);
  return fake;
};
const writes = (fake: ReturnType<typeof answering>) =>
  fake.mock.calls.filter(([, init]) => (init?.method ?? "GET") !== "GET");
const sent = (fake: ReturnType<typeof answering>, n = 0) => sentEdit(writes(fake)[n]?.[1]);

describe("ContentTab", () => {
  it("saves a changed block when you leave it, once", async () => {
    const fake = bench({
      "POST /api/studio/drafts/d-1/edits update-block": saved(4, [
        { kind: "text", markdown: "Slide a window of width k." },
      ]),
    });
    await userEvent.click(await screen.findByRole("button", { name: /Edit block 1/ }));
    const box = screen.getByLabelText("Markdown");
    await userEvent.clear(box);
    await userEvent.type(box, "Slide a window of width k.");
    await userEvent.click(screen.getByRole("heading", { level: 1 })); // focus leaves the block
    await vi.waitFor(() => expect(writes(fake)).toHaveLength(1));
    expect(sent(fake)).toEqual({
      kind: "update-block",
      at: 0,
      block: { kind: "text", markdown: "Slide a window of width k.\n" }, // its last line ended (#256)
      question: null,
      revision: 3,
    });
    expect(await screen.findByText(/saved \d+s ago/)).toBeInTheDocument();
    expect(writes(fake)).toHaveLength(1);
  });

  it("sends nothing when you leave a block unchanged", async () => {
    const fake = bench();
    await userEvent.click(await screen.findByRole("button", { name: /Edit block 1/ }));
    await userEvent.click(screen.getByRole("button", { name: "Done" }));
    expect(screen.queryByLabelText("Markdown")).toBeNull();
    expect(writes(fake)).toHaveLength(0);
  });

  it("adds a text block on leaving it, and sends nothing for one closed empty", async () => {
    const caveat = {
      kind: "callout",
      callout: "caveat",
      title: "Mind k",
      markdown: "Pick k.\n",
    } as const;
    const fake = bench({ "POST /api/studio/drafts/d-1/edits insert-block": saved(4) }, [caveat]);
    const add = () => screen.getAllByRole("button", { name: "Add a text block" })[0] as HTMLElement;
    await screen.findByRole("heading", { level: 1 });
    await userEvent.click(add());
    await userEvent.click(screen.getByRole("button", { name: "Done" }));
    expect(writes(fake)).toHaveLength(0);
    await userEvent.click(add());
    await userEvent.type(screen.getByLabelText("Markdown"), "First words.");
    await userEvent.click(screen.getByRole("button", { name: "Done" }));
    await vi.waitFor(() => expect(writes(fake)).toHaveLength(1));
    expect(sent(fake)).toEqual({
      kind: "insert-block",
      at: 0,
      block: { kind: "text", markdown: "First words.\n" },
      question: null,
      revision: 3,
    });
  });

  it("adds a callout with its kind and title", async () => {
    const fake = bench({ "POST /api/studio/drafts/d-1/edits insert-block": saved(4) });
    await screen.findByRole("heading", { level: 1 });
    await userEvent.click(
      screen.getAllByRole("button", { name: "Add a callout" })[1] as HTMLElement,
    );
    await userEvent.selectOptions(screen.getByLabelText("Kind"), "caveat");
    await userEvent.type(screen.getByLabelText("Title"), "Not every k works");
    await userEvent.type(screen.getByLabelText("Markdown"), "Too small and k-mers repeat.");
    await userEvent.click(screen.getByRole("button", { name: "Done" }));
    await vi.waitFor(() => expect(writes(fake)).toHaveLength(1));
    expect(sent(fake).at).toBe(1);
    expect(sent(fake).block).toEqual({
      kind: "callout",
      callout: "caveat",
      title: "Not every k works",
      markdown: "Too small and k-mers repeat.\n",
    });
  });

  it("adds a math block, drawn as you type it (M6MX.4)", async () => {
    const fake = bench({ "POST /api/studio/drafts/d-1/edits insert-block": saved(4) });
    await screen.findByRole("heading", { level: 1 });
    await userEvent.click(
      screen.getAllByRole("button", { name: "Add a math block" })[1] as HTMLElement,
    );
    await userEvent.click(screen.getByLabelText("TeX"));
    await userEvent.paste("\\frac{a}{b}");
    expect(document.querySelector("[aria-label='Blocks'] .katex")).not.toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Done" }));
    await vi.waitFor(() => expect(writes(fake)).toHaveLength(1));
    expect(sent(fake).block).toEqual({ kind: "math", tex: "\\frac{a}{b}\n" });
  });

  it("adds an example with its title (M6MX.4)", async () => {
    const fake = bench({ "POST /api/studio/drafts/d-1/edits insert-block": saved(4) });
    await screen.findByRole("heading", { level: 1 });
    await userEvent.click(
      screen.getAllByRole("button", { name: "Add an example" })[1] as HTMLElement,
    );
    await userEvent.type(screen.getByLabelText("Title"), "Three reads");
    await userEvent.type(screen.getByLabelText("Markdown"), "Cut them into 3-mers.");
    await userEvent.click(screen.getByRole("button", { name: "Done" }));
    await vi.waitFor(() => expect(writes(fake)).toHaveLength(1));
    expect(sent(fake).block).toEqual({
      kind: "example",
      title: "Three reads",
      markdown: "Cut them into 3-mers.\n",
    });
  });

  it("wraps the selection in $…$ with Math, and says how to write a dollar", async () => {
    bench();
    await screen.findByRole("heading", { level: 1 });
    await userEvent.click(
      screen.getAllByRole("button", { name: "Add an example" })[1] as HTMLElement,
    );
    const box = screen.getByLabelText("Markdown") as HTMLTextAreaElement;
    await userEvent.type(box, "k");
    box.setSelectionRange(0, 1);
    await userEvent.click(screen.getByRole("button", { name: "Math" }));
    expect(box.value).toBe("$k$");
    expect(screen.getByText(/a dollar sign as \\\$/)).toBeInTheDocument();
  });

  it("names math and examples in the outline", async () => {
    bench({}, [
      { kind: "math", tex: "G_k(R) = (V, E)\n" },
      { kind: "example", title: "Three reads", markdown: "Steps.\n" },
    ]);
    const outline = await screen.findByRole("navigation", { name: "Outline" });
    expect(outline).toHaveTextContent("mathG_k(R) = (V, E)");
    expect(outline).toHaveTextContent("exampleThree reads");
  });

  it("adds an image from Commons with the credit Commons gives it (M6IM.4)", async () => {
    const link = "https://commons.wikimedia.org/wiki/File:Kmers.png";
    const fake = bench({
      [`GET /api/studio/drafts/commons?link=${encodeURIComponent(link)}`]: {
        body: {
          file: "kmers.png",
          author: "Jane Doe",
          source: "https://commons.wikimedia.org/wiki/File:Kmers.png",
          licence: "CC BY-SA 4.0",
          thumb_url: "https://upload.wikimedia.org/kmers.png",
        },
      },
      "POST /api/studio/drafts/d-1/images/commons": saved(4),
    });
    await screen.findByRole("heading", { level: 1 });
    await userEvent.click(
      screen.getAllByRole("button", { name: "Add an image" })[1] as HTMLElement,
    );
    await userEvent.type(screen.getByLabelText("Commons file link"), link);
    await userEvent.click(screen.getByRole("button", { name: "Look up" }));
    expect(await screen.findByText(/Jane Doe/)).toBeInTheDocument();
    expect(screen.getByText(/CC BY-SA 4.0/)).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Alt text"), "Reads cut into k-mers.");
    await userEvent.type(screen.getByLabelText("Caption"), "Three reads.");
    await userEvent.click(screen.getByRole("button", { name: "Add the image" }));
    await vi.waitFor(() => expect(writes(fake)).toHaveLength(1));
    expect(sent(fake)).toEqual({
      at: 1,
      link,
      alt: "Reads cut into k-mers.",
      caption: "Three reads.",
      revision: 3,
    });
  });

  it("uploads an image with the author's credit, as one multipart save (M6IM.4)", async () => {
    const fake = bench({ "POST /api/studio/drafts/d-1/images": saved(4) });
    await screen.findByRole("heading", { level: 1 });
    await userEvent.click(
      screen.getAllByRole("button", { name: "Add an image" })[1] as HTMLElement,
    );
    await userEvent.click(screen.getByRole("tab", { name: "Upload" }));
    const png = new File([new Uint8Array([137, 80, 78, 71])], "My Graph.PNG", {
      type: "image/png",
    });
    await userEvent.upload(screen.getByLabelText("Image file"), png);
    await userEvent.type(screen.getByLabelText("Alt text"), "A graph.");
    await userEvent.type(screen.getByLabelText("Caption"), "My drawing.");
    await userEvent.type(screen.getByLabelText("Author"), "Ada");
    await userEvent.selectOptions(screen.getByLabelText("Licence"), "CC BY 4.0");
    // A source is optional (#360): left empty, it is sent as none.
    expect(screen.getByLabelText("Source (optional)")).toHaveValue("");
    await userEvent.click(screen.getByRole("button", { name: "Add the image" }));
    await vi.waitFor(() => expect(writes(fake)).toHaveLength(1));
    const form = writes(fake)[0]?.[1]?.body as FormData;
    expect(form).toBeInstanceOf(FormData);
    expect(JSON.parse(String(form.get("body")))).toEqual({
      revision: 3,
      edit: {
        kind: "add-image",
        at: 1,
        caption: "My drawing.",
        record: {
          file: "my-graph.png",
          alt: "A graph.",
          author: "Ada",
          source: null,
          licence: "CC BY 4.0",
        },
      },
    });
    expect(form.get("upload")).toBeInstanceOf(File);
  });

  it("names an image by its file in the outline, and deletes it whole", async () => {
    const image = { kind: "image", file: "kmers.png", caption: "Three reads.\n" } as const;
    const fake = bench({ "POST /api/studio/drafts/d-1/edits remove-image": saved(4) }, [image]);
    const outline = await screen.findByRole("navigation", { name: "Outline" });
    expect(outline).toHaveTextContent("imagekmers.png");
    await userEvent.click(screen.getByRole("button", { name: "Delete block 1" }));
    expect(screen.getByText("Delete this image, its record and its file?")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Delete" }));
    await vi.waitFor(() => expect(writes(fake)).toHaveLength(1));
  });

  it("edits an image's alt text as its record, its caption as its block (M6IM.4)", async () => {
    const image = { kind: "image", file: "kmers.png", caption: "Three reads.\n" } as const;
    const record = {
      file: "kmers.png",
      alt: "Reads.",
      author: "Jane Doe",
      source: "https://commons.wikimedia.org/wiki/File:Kmers.png",
      licence: "CC BY-SA 4.0",
    };
    const fake = bench(
      {
        "GET /api/studio/drafts/d-1": {
          body: { ...DRAFT, node: { ...NODE, blocks: [image], images: [record] } },
        },
        "POST /api/studio/drafts/d-1/edits set-image-record": saved(4, [image]),
      },
      [image],
    );
    await userEvent.click(await screen.findByRole("button", { name: "Edit block 1" }));
    const alt = screen.getByLabelText("Alt text");
    await userEvent.clear(alt);
    await userEvent.type(alt, "Three reads cut into k-mers.");
    await userEvent.click(screen.getByRole("button", { name: "Done" }));
    await vi.waitFor(() => expect(writes(fake)).toHaveLength(1));
    expect(writes(fake)[0]?.[0]).toBe("/api/studio/drafts/d-1/edits");
    expect(sent(fake)).toEqual({
      kind: "set-image-record",
      record: { ...record, alt: "Three reads cut into k-mers." },
      revision: 3,
    });
  });

  it("opens the block you chose once an insert lands, and saves it in its new place (#255)", async () => {
    const alpha = { kind: "callout", callout: "caveat", title: "Alpha", markdown: "A.\n" } as const;
    const beta = { kind: "text", markdown: "Beta." } as const;
    const added = { kind: "text", markdown: "New." } as const;
    const fake = bench({}, [alpha, beta]);
    const release = holding(fake, "POST /api/studio/drafts/d-1/edits insert-block");
    const [top] = await screen.findAllByRole("button", { name: "Add a text block" });
    await userEvent.click(top as HTMLElement);
    await userEvent.type(screen.getByLabelText("Markdown"), "New.");
    await userEvent.click(screen.getByRole("button", { name: "Edit block 2" })); // Beta, mid-save
    release(saved(4, [added, alpha, beta]));
    await vi.waitFor(() => expect(screen.getByLabelText("Markdown")).toHaveValue("Beta."));
    await userEvent.type(screen.getByLabelText("Markdown"), " More.");
    await userEvent.click(screen.getByRole("heading", { level: 1 }));
    await vi.waitFor(() => expect(writes(fake)).toHaveLength(2));
    expect(sent(fake, 1)).toMatchObject({ kind: "update-block", at: 2 });
  });

  it("stays on a block whose save was refused when you pick another tab (#255)", async () => {
    bench({
      "POST /api/studio/drafts/d-1/edits update-block": {
        status: 409,
        body: { detail: "This draft has moved on to revision 4.", code: "CA0203" },
      },
    });
    await userEvent.click(await screen.findByRole("button", { name: /Edit block 1/ }));
    await userEvent.type(screen.getByLabelText("Markdown"), " More.");
    await userEvent.click(screen.getByRole("tab", { name: "Resources" }));
    expect(await screen.findByText(/Someone else saved this draft/)).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Content" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByLabelText("Markdown")).toHaveValue(
      "The trick is to stop treating reads as units. More.",
    );
  });

  it("goes to the tab you picked once the block's save lands", async () => {
    bench({ "POST /api/studio/drafts/d-1/edits update-block": saved(4) });
    await userEvent.click(await screen.findByRole("button", { name: /Edit block 1/ }));
    await userEvent.type(screen.getByLabelText("Markdown"), " More.");
    await userEvent.click(screen.getByRole("tab", { name: "Resources" }));
    await vi.waitFor(() =>
      expect(screen.getByRole("tab", { name: "Resources" })).toHaveAttribute(
        "aria-selected",
        "true",
      ),
    );
  });

  it("opens the text block beside a + text, not a new block (#258)", async () => {
    const fake = bench();
    const [above] = await screen.findAllByRole("button", { name: "Add text to block 1" });
    await userEvent.click(above as HTMLElement);
    expect(screen.getByLabelText("Markdown")).toHaveValue(
      "The trick is to stop treating reads as units.",
    );
    expect(screen.getByText("text · block 1")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Add a text block" })).toBeNull();
    expect(writes(fake)).toHaveLength(0);
  });

  it("edits a sequence block's letters and saves them on leaving", async () => {
    const fake = bench(
      {
        "POST /api/studio/drafts/d-1/edits update-block": saved(4, [
          { kind: "sequence", letters: "ACGTA\n" },
        ]),
      },
      [{ kind: "sequence", letters: "ACGT\n" }],
    );
    await userEvent.click(await screen.findByRole("button", { name: "Edit block 1" }));
    const letters = screen.getByLabelText("Letters");
    await userEvent.clear(letters);
    await userEvent.type(letters, "ACGTA");
    await userEvent.click(screen.getByRole("heading", { level: 1 }));
    await vi.waitFor(() => expect(writes(fake)).toHaveLength(1));
    expect(sent(fake).block).toEqual({ kind: "sequence", letters: "ACGTA\n" });
  });

  it("keeps the text and offers Reload when someone else saved first", async () => {
    bench({
      "POST /api/studio/drafts/d-1/edits update-block": {
        status: 409,
        body: { detail: "This draft has moved on to revision 4.", code: "CA0203" },
      },
    });
    await userEvent.click(await screen.findByRole("button", { name: /Edit block 1/ }));
    await userEvent.type(screen.getByLabelText("Markdown"), " More.");
    await userEvent.click(screen.getByRole("button", { name: "Done" }));
    expect(await screen.findByText(/Someone else saved this draft/)).toBeInTheDocument();
    expect(screen.getByLabelText("Markdown")).toHaveValue(
      "The trick is to stop treating reads as units. More.",
    );
    expect(screen.getByRole("button", { name: "Reload" })).toBeInTheDocument();
  });

  it("names the problems a refused save would have made", async () => {
    bench({
      "POST /api/studio/drafts/d-1/edits update-block": {
        status: 422,
        body: {
          detail: "The draft would not read.",
          code: "CA0208",
          problems: [
            {
              code: "CS0415",
              field: null,
              file: "body.md",
              line: 1,
              message: "x",
              text: "A fence inside a text block is not allowed.",
            },
          ],
        },
      },
    });
    await userEvent.click(await screen.findByRole("button", { name: /Edit block 1/ }));
    await userEvent.type(screen.getByLabelText("Markdown"), " :::");
    await userEvent.click(screen.getByRole("button", { name: "Done" }));
    expect(
      await screen.findByText("A fence inside a text block is not allowed."),
    ).toBeInTheDocument();
  });

  it("moves a block with one request", async () => {
    const fake = bench({ "POST /api/studio/drafts/d-1/edits move-block": saved(4) }, [
      ...NODE.blocks,
      { kind: "text", markdown: "Second." },
    ]);
    expect(await screen.findByRole("button", { name: "Move block 1 up" })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Move block 2 up" }));
    await vi.waitFor(() => expect(writes(fake)).toHaveLength(1));
    expect(writes(fake).map(([url]) => url)).toEqual(["/api/studio/drafts/d-1/edits"]);
    expect(sent(fake)).toEqual({ kind: "move-block", at: 1, to: 0, revision: 3 });
  });

  it("deletes a block after confirming in place", async () => {
    const fake = bench({ "POST /api/studio/drafts/d-1/edits delete-block": saved(4, []) });
    await userEvent.click(await screen.findByRole("button", { name: "Delete block 1" }));
    expect(screen.getByText("Delete this block?")).toBeInTheDocument();
    expect(writes(fake)).toHaveLength(0);
    await userEvent.click(screen.getByRole("button", { name: "Delete" }));
    await vi.waitFor(() => expect(writes(fake)).toHaveLength(1));
  });

  it("lists the blocks in the outline, and opens one from it", async () => {
    bench();
    const outline = await screen.findByRole("navigation", { name: "Outline" });
    await userEvent.click(
      screen.getByRole("button", { name: /The trick is to stop treating reads/ }),
    );
    expect(outline).toBeInTheDocument();
    expect(screen.getByLabelText("Markdown")).toBeInTheDocument();
  });

  it("offers no editing on a draft that is not open", async () => {
    answering({
      "GET /api/me": signedInAs("author"),
      "GET /api/studio/drafts/d-1": { body: { ...DRAFT, state: "approved" } },
    });
    renderAt("/studio/drafts/d-1", <Route path="/studio/drafts/:id" element={<WorkbenchPage />} />);
    expect(await screen.findByText(/Approved — read only/)).toBeInTheDocument();
    expect(screen.getAllByText(/The trick is to stop/).length).toBeGreaterThan(0);
    for (const name of [/Edit block/, /Move block/, /Delete block/, /Add a/])
      expect(screen.queryByRole("button", { name })).toBeNull();
  });

  it("hides the blank text block between two directives (#372, decided A)", async () => {
    const one = { kind: "figure", file: "one", caption: "One.\n" } as const;
    const two = { kind: "figure", file: "two", caption: "Two.\n" } as const;
    bench({}, [one, { kind: "text", markdown: "\n" }, two]);
    const outline = await screen.findByRole("navigation", { name: "Outline" });
    expect(outline).not.toHaveTextContent("(empty)");
    expect(outline).toHaveTextContent("2 blocks");
    expect(screen.queryByText("(empty)")).toBeNull();
    expect(screen.getByRole("button", { name: "Edit block 1" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Edit block 2" })).toBeNull();
    expect(screen.getByRole("button", { name: "Edit block 3" })).toBeInTheDocument();
  });
});

describe("the problem's block (M6.7 spec, M6PR.6)", () => {
  it("is listed with no editor, and a link to the Problem tab (M6PB.1)", async () => {
    bench({}, [...NODE.blocks, { kind: "problem" }]);
    expect(await screen.findByRole("link", { name: "Open in the Problem tab" })).toHaveAttribute(
      "href",
      "/studio/drafts/d-1?tab=problem",
    );
    const count = NODE.blocks.length + 1;
    expect(screen.queryByRole("button", { name: `Edit block ${count}` })).toBeNull();
    expect(screen.queryByRole("button", { name: `Delete block ${count}` })).toBeNull();
  });
});
