import { execFileSync } from "node:child_process";
import { selectRelease, repo } from "./releases.mjs";
const pages = JSON.parse(
  execFileSync(
    "gh",
    [
      "api",
      "--paginate",
      "--slurp",
      "repos/ca-x/moleapi-web/releases?per_page=100",
    ],
    { encoding: "utf8", maxBuffer: 32 * 1024 * 1024 },
  ),
);
export const tag = selectRelease(pages.flat());
export const download = (name) => `${repo}/releases/download/${tag}/${name}`;
