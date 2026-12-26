import { test } from "node:test";
import assert from "node:assert/strict";
import { platforms, selectRelease } from "../src/releases.mjs";
const assets = [
  "SHA256SUMS",
  ...platforms.flatMap((p) => [p.server, p.client]).filter(Boolean),
].map((name) => ({ name, state: "uploaded", size: 5 }));
const release = { tag_name: "v0.3.0", assets };
test("only complete releases are offered", () => {
  assert.equal(assets.length, 10);
  for (const change of [
    { draft: true },
    { prerelease: true },
    { tag_name: "edge" },
    { assets: assets.slice(1) },
    { assets: assets.slice(0, -1) },
    { assets: [{ ...assets[0], size: 0 }, ...assets.slice(1)] },
  ]) {
    assert.equal(selectRelease([{ ...release, ...change }]), null);
  }
});
test("highest complete version wins even if the newest build is unfinished", () => {
  assert.equal(
    selectRelease([
      release,
      { ...release, tag_name: "v0.10.0" },
      { ...release, tag_name: "v0.11.0", draft: true },
    ]),
    "v0.10.0",
  );
});
