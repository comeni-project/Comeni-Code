# M8.9 — Explore (L12)

Part of M8 (#523, this part #532). **Status: proposed, waiting for the operator**, who chose both levels on
one page (2026-12-19). Calls marked *my call* are theirs to overturn.

## Why

Start answers someone who can name what they want. Nothing answers *what can I learn here?*: the Tracks page
lists names, and is empty until a track is reviewed. The old board drew 64 tracks with six filters and a
network view; today there are none, and the fixtures hold 26 topics.

## Goals

- Someone who does not know what to type finds something to learn, at either level: a track or a topic.
- It is worth opening with 26 topics and no track, and still works with a few hundred topics.

*Done when:* the level filter narrows Explore without changing a route.

**Non-goals:** the network view, filters by Labs, goal type and time left, sorting by how much is known.
They wait for dozens of tracks.

## What others do

- **Two levels on one page is usual:** [roadmap.sh](https://roadmap.sh/) has roles, then skills; Codecademy has
  [career and skill paths](https://help.codecademy.com/hc/en-us/articles/220453248) beside single courses, and
  filters them [by level and type](https://www.codecademy.com/catalog/all?level=free).
- **Khan Academy** [browses by subject](https://support.khanacademy.org/hc/en-us/articles/46960475315853-How-do-I-browse-courses-and-content-in-Khan-Academy-Reimagined).
- **A small catalogue needs few filters:** sections do the work of facets
  ([Coveo](https://coveo.com/blog/faceted-search)).

Read from search summaries, except roadmap.sh's list, which was opened; Brilliant's would not load.

## Decisions

### X1. One page, two levels

- **`/explore`: tracks, then every topic by subject.** Tabs for the two were rejected: each would hide the other.
- **Tracks** are left out, heading and all, while there are none. A card has its name, levels, time, how much of
  it is known, and *Start*, or *Continue* when it is already one of the learner's routes.
- **Topics** are rows: known or not, title, level and minutes.
- Six tracks show, and *All tracks* opens the rest (*my call*).

### X2. Narrowing

- **One search and one level filter, for both levels.** A topic matches by title or claim, a track by name or
  goals. A level keeps its own topics, and the tracks that have a topic of that level.
- Each level says how many topics it has. Both are in the URL, and neither touches a route.
- **It all happens in the browser.** Nothing found offers Start with the same words, which asks for a route.

### X3. A topic, picked

- **It opens where it is:** its claim, what it needs and leads to, *Build my route* and *Open page*. A panel at
  the side was drawn and rejected: it took a column, and what was clicked moved.
- One is open at a time. *Needs* and *Leads to* names open those topics.

### X4. Ways in

- **Explore replaces Tracks in the top bar**; `/tracks` leads to it. Start and *+ New route*'s page link to it.
- On Explore the bar has no search of its own, since the page has one.
- **On a phone the bar keeps the mark, a search button, Explore and the account** (#551).

### X5. The API

- **`GET /api/explore`**, no sign-in: every topic (title, claim, level, minutes, subject, needs) and every
  published track (name, goals, its stops). One request; what is known is added in the browser.
- A track whose goal has left the index is left out.
- Around 300 topics is the most this is meant for; past that it needs pages, and a new decision.

## How it is checked

- The API: needs, tracks and their stops, a track with a goal gone, nothing built, a fixed number of queries.
- Narrowing: by words, by level, both, nothing found; the URL after a reload.
- A picked topic: what it needs and leads to, a link to one the filter hides, *Start* against *Continue*.
- In a browser: with and without tracks, light, dark and at 390 px, where the bar no longer overlaps.
