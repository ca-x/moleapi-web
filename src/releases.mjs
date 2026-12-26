export const repo = "https://github.com/ca-x/moleapi-web";
export const platforms = [
  ["Windows x64", "x86_64-pc-windows-msvc", "windows-x86_64.zip"],
  ["macOS Apple Silicon", "aarch64-apple-darwin", "macos-arm64.zip"],
  ["macOS Intel", "x86_64-apple-darwin", "macos-x86_64.zip"],
  ["Linux x64", "x86_64-unknown-linux-gnu", "linux-x86_64.tar.gz"],
  ["Linux ARM64", "aarch64-unknown-linux-gnu", null],
].map(([os, target, desktop]) => ({
  os,
  server: `moleapi-server-${target}.tar.gz`,
  client: desktop && `moleapi-client-${desktop}`,
}));

// Only advertise complete stable releases; never link a draft, source archive or missing file.
export function selectRelease(releases) {
  const expected = [
    "SHA256SUMS",
    ...platforms.flatMap((p) => [p.server, p.client]).filter(Boolean),
  ];
  const selected = releases
    .filter(
      (r) => !r.draft && !r.prerelease && /^v\d+\.\d+\.\d+$/.test(r.tag_name),
    )
    .sort((a, b) =>
      b.tag_name.localeCompare(a.tag_name, "en", { numeric: true }),
    )
    .find((r) =>
      expected.every((file) =>
        r.assets.some(
          (a) => a.name === file && a.state === "uploaded" && a.size > 0,
        ),
      ),
    );
  return selected?.tag_name ?? null;
}
