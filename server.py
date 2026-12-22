"""此地有故事 - 服务端。Key 只在这里读取，不会下发到前端。
运行：py -3.12 -m uvicorn server:app --port 8000
"""
import json
import os
import re
from pathlib import Path

import httpx
from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT = Path(__file__).parent


def load_env():
    f = ROOT / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8-sig").splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


load_env()
app = FastAPI()
HOBBIES = ["铁路工业", "电影文学", "历史事件", "老建筑", "老字号市井"]

# ---------- 数据 ----------
@app.get("/api/places")
def places():
    return json.loads((ROOT / "data" / "places.json").read_text(encoding="utf8"))


@app.get("/api/shops")
def shops():
    """只给前端已用高德核实、有坐标的店；查不到的不展示。净月等城区边缘的店保留，不按距离筛掉。"""
    d = json.loads((ROOT / "data" / "shops.json").read_text(encoding="utf8"))
    return [s for s in d if s.get("amap") and s["amap"].get("loc") and s["status"] in ("主推", "备选")]


# ---------- 千舆：地理编码（用户输入出发地） ----------
@app.get("/api/geo")
async def geo(address: str):
    key = os.getenv("QIANYU_API_KEY")
    if not key:
        return {"ok": False}
    try:
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.post(
                "https://aicloud.amap.com/rest/api/qianyu/lbs/geo",
                headers={"key": key},
                json={"request": {"address": address[:80], "city": "长春"}},
            )
        g = (r.json().get("data") or {}).get("geocodes") or []
        if not g:
            return {"ok": False}
        lng, lat = g[0]["location"].split(",")
        return {"ok": True, "lng": float(lng), "lat": float(lat), "name": g[0].get("formattedAddress"), "level": g[0].get("level")}
    except Exception:
        return {"ok": False}


# ---------- 把一句话转成 JSON（大模型只做这一件事） ----------
class ParseReq(BaseModel):
    text: str


SYSTEM = (
    "你是意图解析器。把用户想去的地方的描述转成 JSON，只输出 JSON，不推荐地点、不写故事、不编造。"
    '格式：{"lively":0-100,"photo":0-100,"story":0-100,'
    '"hobbies":{"铁路工业":0-1,"电影文学":0-1,"历史事件":0-1,"老建筑":0-1,"老字号市井":0-1},'
    '"limits":{"max_minutes":数字或null,"must_enter":true或false,"with":字符串或null}}。'
    "lively：0=安静冷清，100=热闹；photo：0=不在意好不好看，100=很想出片；story：0=随便逛，100=想要有故事。"
    "没提到的维度填 50，没提到的爱好不要列出。"
)


def keyword_parse(t: str) -> dict:
    """兜底规则：大模型超时或失败时使用。"""
    lively, photo, story = 50, 40, 50
    if re.search(r"安静|清静|冷清|人少|不挤|别太挤|一个人|独自", t):
        lively = 20
    if re.search(r"热闹|人多|逛街|烟火", t):
        lively = 80
    if re.search(r"好看|拍照|出片|照片|打卡", t) and not re.search(r"无所谓|不在意|不看重", t):
        photo = 80
    if re.search(r"无所谓|不在意|不看重", t):
        photo = 10
    if re.search(r"故事|历史|来历|典故|有意思", t):
        story = 80
    if re.search(r"随便逛|随便走", t):
        story = 25
    hob = {}
    if re.search(r"铁路|火车|铁道|工业|电车", t):
        hob["铁路工业"] = 1
    if re.search(r"电影|影院|文学|小说|剧|人世间", t):
        hob["电影文学"] = 1
    if re.search(r"历史|事件|伪满|近代", t):
        hob["历史事件"] = 0.6
    if re.search(r"老建筑|建筑|老楼|老房子", t):
        hob["老建筑"] = 1
    if re.search(r"老字号|市井|小吃|点心|老店", t):
        hob["老字号市井"] = 1
    m = re.search(r"(\d+)\s*(分钟|min)", t)
    limits = {
        "max_minutes": int(m.group(1)) if m else None,
        "must_enter": bool(re.search(r"能进去|可以进去|要进去|可入内|能参观", t)),
        "with": "父母" if re.search(r"爸妈|父母|老人", t) else None,
    }
    return {"lively": lively, "photo": photo, "story": story, "hobbies": hob, "limits": limits}


def sanitize(d: dict) -> dict:
    def n(x, lo=0, hi=100, default=50):
        try:
            return max(lo, min(hi, float(x)))
        except (TypeError, ValueError):
            return default

    hob = {k: n(v, 0, 1, 0) for k, v in (d.get("hobbies") or {}).items() if k in HOBBIES and n(v, 0, 1, 0) > 0}
    lim = d.get("limits") or {}
    mm = lim.get("max_minutes")
    return {
        "lively": n(d.get("lively")),
        "photo": n(d.get("photo")),
        "story": n(d.get("story")),
        "hobbies": hob,
        "limits": {
            "max_minutes": int(mm) if isinstance(mm, (int, float)) and mm > 0 else None,
            "must_enter": bool(lim.get("must_enter")),
            "with": lim.get("with") if isinstance(lim.get("with"), str) else None,
        },
    }


@app.post("/api/parse")
async def parse(req: ParseReq):
    text = req.text.strip()[:300]
    key, base, model = os.getenv("LLM_API_KEY"), os.getenv("LLM_BASE_URL"), os.getenv("LLM_MODEL")
    if key and base and model:
        try:
            async with httpx.AsyncClient(timeout=15) as c:
                r = await c.post(
                    base.rstrip("/") + "/chat/completions",
                    headers={"Authorization": f"Bearer {key}"},
                    json={
                        "model": model,
                        "temperature": 0,
                        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}],
                    },
                )
            content = r.json()["choices"][0]["message"]["content"]
            content = re.search(r"\{.*\}", content, re.S).group(0)
            return {"by": "llm", "intent": sanitize(json.loads(content))}
        except Exception:
            pass
    return {"by": "rules", "intent": sanitize(keyword_parse(text))}


# ---------- 步行时间（高德 Web 服务，Key 在服务端） ----------
@app.get("/api/walk")
async def walk(origin: str, destination: str):
    key = os.getenv("AMAP_WEB_KEY")
    if not key:
        return JSONResponse({"minutes": None, "by": "none"})
    try:
        async with httpx.AsyncClient(timeout=6) as c:
            r = await c.get(
                "https://restapi.amap.com/v3/direction/walking",
                params={"key": key, "origin": origin, "destination": destination},
            )
        j = r.json()
        sec = int(j["route"]["paths"][0]["duration"])
        return {"minutes": round(sec / 60), "by": "amap"}
    except Exception:
        return {"minutes": None, "by": "fail"}



# ---------- 千舆：等时圈（异步任务：提交 -> 查状态 -> 取结果） ----------
import asyncio

_ISO_FILE = ROOT / "data" / "iso_cache.json"
try:
    _ISO = {tuple(json.loads(k)): v for k, v in json.loads(_ISO_FILE.read_text(encoding="utf8")).items()}
except Exception:
    _ISO = {}


@app.get("/api/isochrone")
async def isochrone(lng: float, lat: float, minutes: int = 15):
    key = os.getenv("QIANYU_API_KEY")
    minutes = max(1, min(60, minutes))
    ck = (round(lng, 4), round(lat, 4), minutes)
    if ck in _ISO:
        return _ISO[ck]
    # 就近复用：同一时长、起点相差 200 米以内的已算结果（经度 1° 约 80km，纬度 1° 约 111km）
    for (a_, b_, m_), v in _ISO.items():
        if m_ == minutes and ((a_ - lng) * 80000) ** 2 + ((b_ - lat) * 111000) ** 2 <= 200 ** 2:
            return v
    # 每次实时计算要扣 250 积分：默认只读缓存，防止线上被反复触发。设环境变量 ISO_LIVE=1 才实时计算。
    if not key or os.getenv("ISO_LIVE") != "1":
        return {"ok": False}
    base, h = "https://aicloud.amap.com/rest/api/qianyu/task/", {"key": key}
    try:
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.post(base + "submit/isochrone", headers=h,
                             json={"request": {"location": f"{lng:.6f},{lat:.6f}", "travelTimeMinutes": minutes}})
            tid = r.json()["data"]["taskId"]
            for _ in range(12):  # 最多等约 9 秒
                await asyncio.sleep(0.75)
                s = (await c.get(base + "status", headers=h, params={"taskId": tid})).json()["data"]
                if s.get("status") == 2:
                    break
            else:
                return {"ok": False}
            res = (await c.get(base + "result", headers=h, params={"taskId": tid})).json()["data"]["result"]
        pts = [[float(a) for a in p.split(",")][::-1] for p in res["polygon"].split(";") if p]  # [lat,lng]
        out = {"ok": True, "polygon": pts, "minutes": minutes}
        _ISO[ck] = out
        try:
            _ISO_FILE.write_text(json.dumps({json.dumps(list(k)): v for k, v in _ISO.items()}, ensure_ascii=False), encoding="utf8")
        except Exception:
            pass
        return out
    except Exception:
        return {"ok": False}


@app.get("/")
def index():
    return FileResponse(ROOT / "static" / "index.html")


app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
