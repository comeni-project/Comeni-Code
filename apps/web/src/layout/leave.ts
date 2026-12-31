// Leave for `path` with a full page load, dropping everything the page held in memory.
export const leave = (path: string): void => window.location.assign(path);

/** This page again, from the server. */
export const reload = (): void => window.location.reload();
