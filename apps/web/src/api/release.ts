// Which release this page is, and which one the API last said it is (self-hosting part 6, L2, L7).

let served: number | null = null;

const TRIED = "code-release";
/** The release this page has asked to be loaded again for: asking twice changes nothing. */
let going: number | null = null;

const own = () =>
  Number(document.querySelector<HTMLMetaElement>('meta[name="code-release"]')?.content ?? 0);

/** Every answer of the API passes here. One without the header, from development or a proxy's
 * error page, says nothing. */
export function heard(response: Response): Response {
  const said = Number(response.headers.get("Comeni-Code-Release") ?? 0);
  if (said > 0) served = said;
  return response;
}

/** The release now served, when it is not this page's; else null. */
export const newerRelease = (): number | null =>
  own() > 0 && served !== null && served !== own() ? served : null;

/** Whether this tab may load itself again for `release`: once, and only if it can remember that. */
export function mayTry(release: number): boolean {
  if (going === release) return true;
  try {
    if (sessionStorage.getItem(TRIED) === String(release)) return false;
    sessionStorage.setItem(TRIED, String(release));
  } catch {
    return false;
  }
  going = release;
  return true;
}

/** Between tests. */
export function forgetRelease(): void {
  served = null;
  going = null;
}
