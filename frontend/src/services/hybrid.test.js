import { afterEach, expect, it, vi } from "vitest";
import { useDemoNow } from "./demoFallback";
import { apiUrl } from "./apiUrl";
import { searchBudgetTrips, askAssistant } from "./travel";
afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});
it("prefers live flight prices and real assistant replies in hybrid mode", async () => {
  vi.stubEnv('MODE','hybrid');
  vi.stubEnv('VITE_API_BASE_URL','https://backend.example');
  const fetch=vi.fn()
    .mockResolvedValueOnce({ok:true,json:async()=>({budget_type:'airfare',demo:false,partial:false,pending_count:0,
      search_status:'complete',destinations:[{id:1,status:'fits',currency:'TWD',price:12000}],comparisons:[]})})
    .mockResolvedValueOnce({ok:true,json:async()=>({answer:'Model response',demo:false})});
  vi.stubGlobal('fetch',fetch);
  expect(useDemoNow('flights')).toBe(false);
  expect(useDemoNow('assistant')).toBe(false);
  const flights=await searchBudgetTrips({origin:'台北 (TPE)',country:'日本',start:'2099-12-01',end:'2099-12-06',days:6,budget:20000});
  expect(flights.demo).toBe(false);
  expect(flights.destinations[0].price).toBe(12000);
  expect(fetch.mock.calls[0][0]).toBe('https://backend.example/api/recommendations/search');
  expect((await askAssistant('推薦大阪景點')).demo).toBe(false);
  expect(fetch.mock.calls[1][0]).toBe('https://backend.example/api/chat');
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
