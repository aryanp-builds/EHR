/**
 * Workaround for this machine (Ubuntu 26.04 / kernel 7.0): the prebuilt native
 * SWC binaries crash with SIGBUS (glibc/kernel too new for the shipped binary).
 * We remove the linux-x64 native packages after install so Next.js falls back to
 * the pure-WASM SWC compiler (@next/swc-wasm-nodejs), which runs fine.
 *
 * Safe no-op on machines where those packages don't exist.
 */
import { rmSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const root = dirname(fileURLToPath(import.meta.url));
const targets = [
  "../node_modules/@next/swc-linux-x64-gnu",
  "../node_modules/@next/swc-linux-x64-musl",
];

for (const t of targets) {
  try {
    rmSync(join(root, t), { recursive: true, force: true });
  } catch {
    /* ignore */
  }
}
console.log("[use-wasm-swc] native linux-x64 SWC removed → using WASM SWC compiler");
