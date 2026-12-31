// Test helpers for pages that ask the API: a fetch that answers by method and path, and a render
// inside a fresh query client and router. Unlisted questions never answer.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { createMemoryRouter, Route, RouterProvider, Routes, useLocation } from "react-router";
import { vi } from "vitest";
import { QUERIES } from "./api/queries";
import type { MeOut, PageOut } from "./api/schema";

export interface Answer {
  status?: number;
  body?: unknown;
}

export function answering(
  answers: Record<string, Answer | ((init: RequestInit | undefined, url: string) => Answer)>,
) {
  const fake = vi.fn((url: string, init?: RequestInit) => {
    // A pool is listed without its seed, which is drawn anew each time (M8.6).
    // A self-test names its topics in an order the seed decides: its question is listed bare.
    const asked = url.replace(/(\/exam)\?seed=\d+$/, "$1").replace(/^(\/api\/exam)\?.*$/, "$1");
    const key = `${init?.method ?? "GET"} ${asked}`;
    // A dry run is answered only by a key that says so (part 8 spec, K5): `… set-figure dry-run`,
    // or `… dry-run` for any kind; never by the save's.
    const found = isDryRun(init)
      ? (answers[`${key} ${editKind(init)} dry-run`] ?? answers[`${key} dry-run`])
      : (answers[`${key} ${editKind(init)}`] ?? answers[key]);
    if (found === undefined) return new Promise<Response>(() => {});
    const { status = 200, body = {} } = typeof found === "function" ? found(init, url) : found;
    const text = status === 204 ? null : JSON.stringify(body);
    return Promise.resolve(new Response(text, { status }));
  });
  vi.stubGlobal("fetch", fake);
  return fake;
}

/** The kind of edit a request to `…/edits` sends (part 7 spec, E4): one endpoint takes every
 * edit, so a test answers `POST …/edits set-fields` apart from `POST …/edits move-block`. */
function editKind(init: RequestInit | undefined): string {
  if (typeof init?.body !== "string") return "";
  try {
    return String(JSON.parse(init.body)?.edit?.kind ?? "");
  } catch {
    return "";
  }
}

function isDryRun(init: RequestInit | undefined): boolean {
  if (typeof init?.body !== "string") return false;
  try {
    return JSON.parse(init.body)?.dry_run === true;
  } catch {
    return false;
  }
}

/** Holds the first request to `key` until the returned function answers it: for what happens
 * while a save is still in flight. */
export function holding(fake: ReturnType<typeof answering>, key: string) {
  const answer = Promise.withResolvers<Response>();
  const through = fake.getMockImplementation();
  let held = false;
  fake.mockImplementation((url, init) => {
    const asked = `${init?.method ?? "GET"} ${url}`;
    if (held || (asked !== key && `${asked} ${editKind(init)}` !== key)) {
      return through?.(url, init) as never;
    }
    held = true;
    return answer.promise;
  });
  return ({ status = 200, body = {} }: Answer) =>
    answer.resolve(new Response(JSON.stringify(body), { status }));
}

export function Where() {
  const { pathname, search } = useLocation();
  return <span data-testid="where">{`${pathname}${search}`}</span>;
}

/** As the app is mounted (main.tsx): one data router around the page's own routes, so a page may
 * block leaving (useBlocker). */
export const renderAt = (path: string, routes: ReactNode) => {
  const router = createMemoryRouter(
    [
      {
        path: "*",
        element: (
          <Routes>
            {routes}
            <Route path="*" element={<Where />} />
          </Routes>
        ),
      },
    ],
    { initialEntries: [path] },
  );
  const client = new QueryClient({ defaultOptions: { queries: { ...QUERIES, retry: false } } });
  const page = render(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return { ...page, client };
};

/** A site that writes lessons, lets anyone sign up and sends mail. */
const SITE = { authoring: true, sign_up: true, mail: true, run_by: null };

export const SIGNED_OUT: Answer = { body: { user: null, site: SITE } satisfies MeOut };

export const signedInAs = (role: string, name = "Ada"): Answer => ({
  body: {
    user: { public_id: "u-1", email: "ada@example.org", name, role },
    site: SITE,
  } satisfies MeOut,
});

/** The same answer from a site that shows published lessons and offers no writing. */
export const onLearnersSite = (me: Answer): Answer => ({
  ...me,
  body: { ...(me.body as MeOut), site: { ...SITE, authoring: false } },
});

/** The same answer from a site whose operator adds people, and which sends no mail. */
export const onClosedSite = (me: Answer): Answer => ({
  ...me,
  body: {
    ...(me.body as MeOut),
    site: { authoring: false, sign_up: false, mail: false, run_by: null },
  },
});

/** An account that holds no answers, asked for them: signing out asks first. */
export const NO_ANSWERS: Record<string, Answer> = {
  "GET /api/account/evidence?account=u-1&after=0": {
    body: { entries: [], seen: 0, more: false, evidence: "0".repeat(32) } satisfies PageOut,
  },
};

/** What a request sent, as one flat value: to `…/edits`, its revision and its edit's fields, kind
 * included, and an AI proposal when one came with it; any other body as it is. */
export function sentEdit(init: RequestInit | undefined): ReturnType<typeof JSON.parse> {
  const body = JSON.parse(String(init?.body));
  if (typeof body.edit !== "object" || body.edit === null) return body;
  const { edit, proposal, revision } = body;
  return { revision, ...edit, ...(proposal ? { proposal } : {}) };
}
