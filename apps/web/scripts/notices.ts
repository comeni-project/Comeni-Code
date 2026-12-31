// The web app's notices, dist/licenses.txt: every package in the bundle with its licence's text
// (self-hosting part 6, L8). `npm run notices` runs it after a build, as the image does, reading
// Vite's own report. It fails when a licence is not accepted or has no text.
import { existsSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";

export interface Bundled {
  name: string;
  version: string;
  identifier: string | null;
  text: string | null;
}

export interface Rules {
  accepted: string[];
  byHand: {
    web: { package: string; licence: string; text: string }[];
    webStyles: { package: string }[];
  };
}

/** The file's text; throws an Error naming every package that cannot be sent on. `kept` reads a
 * text we keep, `styled` a package the styles bring. */
export function notices(
  bundled: readonly Bundled[],
  rules: Rules,
  kept: (path: string) => string,
  styled: (name: string) => Bundled,
): string {
  const wrong: string[] = [];
  const byHand = new Map(rules.byHand.web.map((each) => [each.package, each]));
  const all = [...bundled, ...rules.byHand.webStyles.map((each) => styled(each.package))];
  const parts = all
    .sort((a, b) => a.name.localeCompare(b.name, "en"))
    .map(({ name, version, identifier, text: own }) => {
      const given = byHand.get(name);
      byHand.delete(name);
      const has = (own ?? "").trim();
      if (identifier === null || !rules.accepted.includes(identifier)) {
        wrong.push(`${name}: its licence is ${identifier}, which nobody accepted`);
      }
      if (has === "" && given === undefined) wrong.push(`${name}: it has no licence text`);
      if (has !== "" && given !== undefined) {
        wrong.push(`${name}: it has a text of its own now; take it out of byHand`);
      }
      const text = given === undefined ? has : kept(given.text).trim();
      return `${name} ${version}: ${identifier}\n\n${text}\n`;
    });
  for (const name of byHand.keys()) wrong.push(`${name}: byHand names it, and it is not here`);
  if (wrong.length > 0) throw new Error(wrong.join("\n"));
  return parts.join(`\n${"-".repeat(72)}\n\n`);
}

const HEAD = `Comeni Code is under the Apache License 2.0: https://github.com/comeni-project/Comeni-Code
Its pages are sent with the software and fonts below, each under its own licence.

${"=".repeat(72)}

`;

const root = join(import.meta.dirname, "..");
const release = join(root, "../../ops/release");
const report = join(root, "dist/licenses.json");

/** An installed package's own statement and text. */
export function installed(name: string): Bundled {
  const home = join(root, "node_modules", name);
  const { version, license } = JSON.parse(readFileSync(join(home, "package.json"), "utf-8"));
  const file = readdirSync(home).find((each) => /^licen[cs]e/i.test(each));
  const text = file === undefined ? null : readFileSync(join(home, file), "utf-8");
  return { name, version, identifier: license ?? null, text };
}

if (import.meta.main) {
  if (!existsSync(report)) throw new Error("npm run build comes first");
  const text = notices(
    JSON.parse(readFileSync(report, "utf-8")),
    JSON.parse(readFileSync(join(release, "licences.json"), "utf-8")),
    (path) => readFileSync(join(release, path), "utf-8"),
    installed,
  );
  writeFileSync(join(root, "dist/licenses.txt"), HEAD + text);
  rmSync(report);
}
