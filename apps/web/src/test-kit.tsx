// Test helpers for pages that ask the API: a fetch that answers by method and path, and a render
// inside a fresh query client and router. Unlisted questions never answer.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { createMemoryRouter, Route, RouterProvider, Routes, useLocation } from "react-router";
import { vi } from "vitest";
import { QUERIES } from "./api/queries";
import type { MeOut } from "./api/schema";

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
    const found = answers[`${init?.method ?? "GET"} ${asked}`];
    if (found === undefined) return new Promise<Response>(() => {});
    const { status = 200, body = {} } = typeof found === "function" ? found(init, url) : found;
    const text = status === 204 ? null : JSON.stringify(body);
    return Promise.resolve(new Response(text, { status }));
  });
  vi.stubGlobal("fetch", fake);
  return fake;
}

/** Holds the first request to `key` until the returned function answers it: for what happens
 * while a save is still in flight. */
export function holding(fake: ReturnType<typeof answering>, key: string) {
  const answer = Promise.withResolvers<Response>();
  const through = fake.getMockImplementation();
  let held = false;
  fake.mockImplementation((url, init) => {
    if (held || `${init?.method ?? "GET"} ${url}` !== key) return through?.(url, init) as never;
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
  return render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { ...QUERIES, retry: false } } })}
    >
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
};

export const SIGNED_OUT: Answer = { body: { user: null } satisfies MeOut };

export const signedInAs = (role: string, name = "Ada"): Answer => ({
  body: {
    user: { public_id: "u-1", email: "ada@example.org", name, role },
  } satisfies MeOut,
});
