// Studio's pages, as data (M4S.4): the rail draws the ones a role can open, and the shell's gate
// checks the same entry, so a page is added here and nowhere else.

import { canActAs } from "../api/accounts";
import type { Role } from "../api/schema";

export interface StudioPage {
  path: string;
  label: string;
  /** The rail icon's path, on the boards' 16×16 grid. */
  icon: string;
  minRole: Role;
  /** The rail's top groups, or its foot (AI, Library, People on the boards). */
  place: "top" | "foot";
  /** Only for writing lessons: a site that shows published ones does not have it (part 4, P9). */
  writing: boolean;
  /** A count drawn beside the label: for Review, the keys still without your verdict. */
  count?: "review";
}

export const STUDIO_PAGES: readonly StudioPage[] = [
  {
    path: "/studio/skeletons",
    label: "Skeletons",
    icon: "M3 3h10M3 7h6M3 11h8M3 14h4",
    minRole: "author",
    place: "top",
    writing: true,
  },
  {
    path: "/studio/tracks",
    label: "Tracks",
    icon: "M2 8h12M4 5v6M8 5v6M12 5v6",
    minRole: "reviewer",
    place: "top",
    writing: false,
  },
  {
    path: "/studio/implementing",
    label: "Implementing",
    icon: "M2 3h12M2 8h8M2 13h5",
    minRole: "author",
    place: "top",
    writing: true,
  },
  {
    path: "/studio/requests",
    label: "Requests",
    icon: "M2 3h12v9H9l-3 2v-2H2z",
    minRole: "author",
    place: "top",
    writing: true,
  },
  {
    path: "/studio/drafts",
    label: "Drafts",
    icon: "M4 1.5h5.5l3 3v10H4zM9.5 1.5v3h3M6 8h5M6 10.5h5M6 13h3",
    minRole: "author",
    place: "top",
    writing: true,
  },
  {
    path: "/studio/assistant",
    label: "Assistant",
    icon: "M2 3.5h12v8H8l-3.5 2v-2H2zM5 6.5h6M5 8.8h4",
    minRole: "author",
    place: "top",
    writing: true,
  },
  {
    path: "/studio/review",
    label: "Review",
    icon: "M8 14.5A6.5 6.5 0 1 0 8 1.5a6.5 6.5 0 0 0 0 13zM5 8l2 2 4-4",
    minRole: "reviewer",
    place: "top",
    writing: true,
    count: "review",
  },
  {
    path: "/studio/land",
    label: "Land",
    icon: "M8 10.5V2M4.5 5.5 8 2l3.5 3.5M2 10v3.5h12V10",
    minRole: "operator",
    place: "top",
    writing: true,
  },
  {
    path: "/studio/ai",
    label: "AI",
    icon: "M2.5 13.5a5.5 5.5 0 0 1 11 0M8 13.5l3-4",
    minRole: "operator",
    place: "foot",
    writing: false,
  },
  {
    path: "/studio/settings",
    label: "Settings",
    icon: "M2 4.5h7M12 4.5h2M9 3v3M2 11.5h2M7 11.5h7M4 10v3",
    minRole: "operator",
    place: "foot",
    writing: false,
  },
  {
    path: "/studio/people",
    label: "People",
    icon: "M6 7a2.3 2.3 0 1 0 0-.01M1.8 13.5c.6-2.3 2.2-3.5 4.2-3.5s3.6 1.2 4.2 3.5M11 6.5a2 2 0 1 0 0-.01M11.5 9.8c1.4.2 2.4 1.3 2.8 3.2",
    minRole: "operator",
    place: "foot",
    writing: false,
  },
];

export const pageAt = (pathname: string): StudioPage | undefined =>
  STUDIO_PAGES.find((page) => pathname === page.path || pathname.startsWith(`${page.path}/`));

export const pagesFor = (role: string, authoring: boolean): StudioPage[] =>
  STUDIO_PAGES.filter((page) => canActAs(role, page.minRole) && (authoring || !page.writing));

/** Where /studio opens: Drafts, whatever the rail's order (issue 490), else the first there is. */
export const homeFor = (role: string, authoring: boolean): StudioPage | undefined => {
  const pages = pagesFor(role, authoring);
  return pages.find((page) => page.path === "/studio/drafts") ?? pages[0];
};
