// Which release this page is, and which one the API last said it is (self-hosting part 6, L2, L7).

let served: number | null = null;

const own = () => Number(import.meta.env.VITE_CODE_RELEASE ?? 0);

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

/** Between tests. */
export function forgetRelease(): void {
  served = null;
}
