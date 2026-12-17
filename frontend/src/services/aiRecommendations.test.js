import {beforeEach,afterEach,it,expect,vi} from 'vitest';
const form={origin:'台北 (TPE)',country:'日本',start:'2099-12-01',end:'2099-12-06',days:6,budget:10000};
beforeEach(()=>{vi.resetModules();vi.stubEnv('MODE','hybrid');vi.stubEnv('VITE_DATA_MODE','api');});
afterEach(()=>{vi.unstubAllGlobals();vi.unstubAllEnvs();});
it('uses AI IDs and reasons while retaining application-owned sample prices',async()=>{
 const fetch=vi.fn().mockResolvedValue({ok:true,json:async()=>({recommendation_source:'openrouter',recommendations:[{id:1,reason:'適合城市旅行',price:1}]})});
 vi.stubGlobal('fetch',fetch);
 const {searchBudgetTrips}=await import('./travel');
 const result=await searchBudgetTrips(form);
 expect(result.recommendation_source).toBe('openrouter');
 expect(result.destinations[0]).toMatchObject({id:1,price:9800,is_demo:true,recommendation_reason:'適合城市旅行'});
 expect(fetch.mock.calls[0][0]).toContain('/recommendations/ai');
 await searchBudgetTrips(form);
 expect(fetch).toHaveBeenCalledTimes(1);
});
it('falls back on quota errors and never labels the fallback as live AI',async()=>{
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:false,status:429,json:async()=>({error:'額度不足'})}));
 const {searchBudgetTrips}=await import('./travel');
 const result=await searchBudgetTrips(form);
 expect(result.recommendation_source).toBe('display');
 expect(result.notice).toContain('額度不足');
 expect(result.destinations[0].price).toBe(9800);
});
it('rejects invented model IDs and uses display recommendations',async()=>{
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:true,json:async()=>({recommendation_source:'openrouter',recommendations:[{id:999,reason:'bad'}]})}));
 const {searchBudgetTrips}=await import('./travel');
 const result=await searchBudgetTrips(form);
 expect(result.recommendation_source).toBe('display');
 expect(result.destinations.map(d=>d.id)).toEqual([1]);
});
it('does not spend AI calls for the initial page or when no sample fare fits',async()=>{
 const fetch=vi.fn();vi.stubGlobal('fetch',fetch);
 const {searchBudgetTrips}=await import('./travel');
 await searchBudgetTrips(form,{recommend:false});
 await searchBudgetTrips({...form,budget:1});
 expect(fetch).not.toHaveBeenCalled();
});
