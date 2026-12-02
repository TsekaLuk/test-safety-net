// OpenCode plugin adapter bridging `tool.execute.before` to `guard_test_readonly.py`.
// Place under `.opencode/plugins/test-safety-net.ts` (handled automatically by `scripts/install.sh --platform opencode`).

import { spawnSync } from "node:child_process";
import path from "node:path";

export const TestSafetyNetPlugin = async ({ directory }: { directory: string }) => {
  const guardScript = path.join(
    directory,
    ".opencode",
    "test-safety-net",
    "scripts",
    "guard_test_readonly.py",
  );

  return {
    "tool.execute.before": async (
      input: { tool: string },
      output: { args: Record<string, unknown> },
    ) => {
      const payload = JSON.stringify({
        tool_name: input.tool,
        tool_input: output.args ?? {},
        cwd: directory,
      });
      const res = spawnSync("python3", [guardScript, "--harness", "opencode"], {
        input: payload,
        encoding: "utf-8",
        timeout: 10_000,
      });
      if (res.status !== 0 || !res.stdout) return;
      try {
        const verdict = JSON.parse(res.stdout.trim()) as {
          decision?: string;
          reason?: string;
        };
        if (verdict.decision && verdict.decision !== "allow") {
          throw new Error(
            verdict.reason ??
              `[test-safety-net] Blocked tool '${input.tool}' by guardrail policy.`,
          );
        }
      } catch (err) {
        if (err instanceof Error && err.message.startsWith("[test-safety-net]")) {
          throw err;
        }
      }
    },
  };
};
