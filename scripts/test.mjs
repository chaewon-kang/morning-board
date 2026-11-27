// Runs the Python tests, then the JS tests. Runs both even if the first fails.
import { spawnSync } from "node:child_process";

// "python -m pytest" because pytest.exe can be blocked by Windows application control.
// shell: true lets Windows resolve uv.exe/uv.cmd; the arguments are fixed strings.
const steps = [
  ["pytest", "uv run python -m pytest -q"],
  ["node tests", "node --test \"tests/js/**/*.test.mjs\""],
];

const failed = [];
for (const [name, command] of steps) {
  console.log(`\n== ${name}: ${command}`);
  const result = spawnSync(command, { stdio: "inherit", shell: true });
  if (result.status !== 0) failed.push(name);
}

if (failed.length) {
  console.error(`\nFAILED: ${failed.join(", ")}`);
  process.exit(1);
}
console.log("\nAll test suites passed.");
