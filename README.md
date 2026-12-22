# 此地有故事（This Place Has Stories）

高德空间智能开发者大赛 · 探图者计划。长春城市故事与地点推荐应用：将用户的自然语言偏好解析为可解释的数值条件，按固定公式推荐地点，并展示历史故事、地图和附近精选店铺。

本仓库包含可运行的 FastAPI 服务端、网页、36 处故事地点、17 家店铺候选数据（核实后展示 15 家）、7 张照片及本地 Leaflet 1.9.4。**不包含真实 API 密钥、私人资料或竞赛签字文件。**

## 1. 下载项目

```bash
git clone https://github.com/topolm114514-arch/this-place-has-stories.git
cd this-place-has-stories
```

也可在仓库页面点击 Code → Download ZIP，解压后进入项目目录。

## 2. 本地运行（Python 3.12）

### Windows PowerShell

```powershell
python --version
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -r requirements.txt
./.venv/Scripts/python.exe -m uvicorn deploy_app:app --host 127.0.0.1 --port 8000 --no-access-log --workers 1
```

### Linux / macOS

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn deploy_app:app --host 127.0.0.1 --port 8000 --no-access-log --workers 1
```

启动后打开 [http://127.0.0.1:8000](http://127.0.0.1:8000)。无需 API 密钥即可体验本地数据、地图和规则推荐；地图底图仍需联网。

## 3. 可选：配置在线 API

复制 `.env.example` 为本地 `.env`，或在托管服务器配置以下环境变量。请使用自己合法取得的 API 凭证，不要向公开仓库提交 `.env` 或真实密钥。

| 变量 | 用途 |
| --- | --- |
| `AMAP_WEB_KEY` | 高德 Web 服务步行路线 API |
| `QIANYU_API_KEY` | 高德千舆地址解析；等时圈本公开版仅使用缓存 |
| `LLM_API_KEY` | 大模型服务 API 凭证 |
| `LLM_BASE_URL` | 对应的大模型 API 基础地址 |
| `LLM_MODEL` | 大模型服务的模型名，示例为 `glm-5` |
| `ISO_LIVE` | 公开部署入口固定为 `0`，不实时消耗千舆等时圈积分 |

没有有效的在线 API 配置时，大模型解析退回关键词规则；地理解析失败使用页面原有兜底策略，距离使用估算，店铺附近故事只有成功获取步行路线时才显示真实时间。已有客群画像数据用于说明，不代表游客数量。不要将降级结果描述为实时 AI 或路线结果。

## 4. Docker 运行

```bash
docker build -t this-place-has-stories .
docker run --rm -p 127.0.0.1:8000:8080 this-place-has-stories
```

若要使用自己的在线凭证，可为 `docker run` 增加 `--env-file .env` 参数；镜像及 Git 仓库均不应包含真实 `.env`。Dockerfile 默认端口 8080，也支持托管平台提供的 `PORT` 环境变量。

独立 Python 托管的构建及启动命令：

```bash
pip install -r requirements.txt
uvicorn deploy_app:app --host 0.0.0.0 --port "$PORT" --no-access-log --workers 1
```

公开演示入口对解析、地址解析和步行 API 设有每分钟及每日请求预算（`DEMO_PARSE_PER_MINUTE`、`DEMO_PARSE_PER_DAY`、`DEMO_GEO_PER_MINUTE`、`DEMO_GEO_PER_DAY`、`DEMO_WALK_PER_MINUTE`、`DEMO_WALK_PER_DAY`）。超限时降级，单进程重启会重置内存计数，因此请保持单 worker；这不是完整的生产安全或计费系统。等时圈仅使用已预计算缓存（若有），没有缓存退回估算。

本 GitHub 链接是可下载和本地运行的源码地址，不是已经托管的 FastAPI 在线应用。公开托管需另配 HTTPS 并验证评审实际网络可达性。

## 5. 数据、照片与局限

- `data/places.json`：故事、地点坐标、来源、可进入性和估计分数。
- `data/shops.json`：人工筛选的店铺线索，并非完整商业推荐。
- `static/photos/`：照片来源和授权字段见 `data/places.json`；照片有拍摄年份，非实时现状。
- `static/vendor/leaflet/`：Leaflet 1.9.4 及其许可证，框架已本地化；高德底图仍需联网。
- 大模型只负责偏好解析，不生成地点故事。未核实的地点和估计值按页面提示处理。

作品方案、演示录屏与符合性声明作为独立赛事材料准备。
