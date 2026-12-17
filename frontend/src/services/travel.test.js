import { it, expect, vi, afterEach } from "vitest";
import { askAssistant } from "./travel";
afterEach(() => vi.unstubAllGlobals());
it("delivers assistant text chunks before the final response, including split Unicode", async () => {
  const bytes = new TextEncoder().encode(
    JSON.stringify({ delta: "先回答" }) +
      "\n" +
      JSON.stringify({ type: "ping" }) +
      "\n" +
      JSON.stringify({ delta: "重點" }) +
      "\n" +
      JSON.stringify({ result: { answer: "先回答重點" }, done: true }) +
      "\n",
  );
  let index = 0;
  const onDelta = vi.fn();
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValue({
        ok: true,
        body: {
          getReader: () => ({
            read: async () =>
              index < bytes.length
                ? { value: bytes.slice(index, (index += 7)), done: false }
                : { done: true },
            releaseLock: vi.fn(),
          }),
        },
      }),
  );
  expect((await askAssistant("Hi", null, [], onDelta)).answer).toBe(
    "先回答重點",
  );
  expect(onDelta.mock.calls.map((call) => call[0])).toEqual(["先回答", "重點"]);
});
it("does not treat an interrupted assistant stream as a completed answer", async () => {
  let sent = false;
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValue({
        ok: true,
        body: {
          getReader: () => ({
            read: async () =>
              sent
                ? { done: true }
                : ((sent = true),
                  {
                    value: new TextEncoder().encode('{"delta":"partial"}\n'),
                    done: false,
                  }),
            releaseLock: vi.fn(),
          }),
        },
      }),
  );
  await expect(askAssistant("Hi", null, [], vi.fn())).rejects.toThrow("中斷");
});
