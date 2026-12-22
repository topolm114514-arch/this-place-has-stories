"""Public-demo-only API quota protection."""
import asyncio, os, time
from collections import defaultdict, deque
from fastapi import Request
from fastapi.responses import JSONResponse
import server
os.environ["ISO_LIVE"]="0"
app=server.app
rules={"/api/parse":("PARSE",10,100),"/api/geo":("GEO",20,150),"/api/walk":("WALK",60,500)}
minute=defaultdict(deque)
day=defaultdict(deque)
lock=asyncio.Lock()
def limit(name,suffix,default):
    try: return max(0,int(os.getenv(f"DEMO_{name}_{suffix}",str(default))))
    except ValueError: return default
async def fallback(request):
    if request.url.path=="/api/parse":
        try: t=str((await request.json()).get("text",""))[:300]
        except Exception: t=""
        return JSONResponse({"by":"rules","intent":server.sanitize(server.keyword_parse(t))})
    if request.url.path=="/api/geo": return JSONResponse({"ok":False})
    return JSONResponse({"minutes":None,"by":"none"})
@app.middleware("http")
async def enforce_budget(request: Request,call_next):
    spec=rules.get(request.url.path)
    if not spec: return await call_next(request)
    name,m,d=spec
    now=time.monotonic()
    async with lock:
        for q,window in ((minute[name],60),(day[name],86400)):
            while q and now-q[0]>=window: q.popleft()
        allowed=len(minute[name])<limit(name,"PER_MINUTE",m) and len(day[name])<limit(name,"PER_DAY",d)
        if allowed: minute[name].append(now); day[name].append(now)
    return await call_next(request) if allowed else await fallback(request)
