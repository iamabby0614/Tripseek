import {it,expect,vi,afterEach} from "vitest";
import {askAssistant} from "./travel";
afterEach(()=>vi.unstubAllGlobals());
it('uses the preset fallback when an HTTP-200 stream contains a backend failure event', async () => {
  let sent=false;
  const event=new TextEncoder().encode(JSON.stringify({error:'智慧助手暫時無法回覆，請稍後重試。',status:503,code:'assistant_unavailable',done:true})+'\n');
  vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:true,body:{getReader:()=>({read:async()=>sent?{done:true}:(sent=true,{value:event,done:false}),releaseLock:vi.fn()})}}));
  const result=await askAssistant('安排很多大自然的國家',null,[],vi.fn());
  expect(result.demo).toBe(true);
  expect(result.answer).toContain('預先準備');
});
