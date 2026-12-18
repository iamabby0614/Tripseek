import { afterEach, expect, it, vi } from "vitest";
import { useDemoNow } from "./demoFallback";
import { apiUrl } from "./apiUrl";
import { searchBudgetTrips, askAssistant } from "./travel";
afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});
it("uses display-only budget searches without any API calls while keeping the assistant live", async () => {
  vi.stubEnv("MODE", "hybrid");
  vi.stubEnv("VITE_API_BASE_URL", "https://backend.example");
  const fetch = vi
    .fn()
    .mockResolvedValue({
      ok: true,
      json: async () => ({ answer: "Model response", demo: false }),
    });
  vi.stubGlobal("fetch", fetch);
  expect(useDemoNow("flights")).toBe(true);
  expect(useDemoNow("assistant")).toBe(false);
  const flights = await searchBudgetTrips({
    origin: "台北 (TPE)",
    country: "日本",
    days: 5,
    budget: 20000,
  });
  expect(flights.demo).toBe(true);
  await searchBudgetTrips({origin:'台北 (TPE)',country:'',days:5,budget:5000});
  await searchBudgetTrips({origin:'台北 (TPE)',country:'日本',days:5,budget:50000});
  expect(fetch).not.toHaveBeenCalled();
  const response = await askAssistant("推薦大阪景點");
  expect(response.demo).toBe(false);
  expect(fetch.mock.calls[0][0]).toBe("https://backend.example/api/chat");
});
it("switches to labeled examples when the backend daily allowance is exhausted", async () => {
  vi.stubEnv("MODE", "hybrid");
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValue({
        ok: false,
        status: 429,
        json: async () => ({ error: "AI 體驗額度已用完" }),
      }),
  );
  const response = await askAssistant("第一次自由行適合去哪裡？");
  expect(response.demo).toBe(true);
  expect(response.answer).toContain("預先準備");
});
it("resolves an API base without duplicating the slash", () => {
  vi.stubEnv("VITE_API_BASE_URL", "https://backend.example/");
  expect(apiUrl("/chat")).toBe("https://backend.example/api/chat");
});
