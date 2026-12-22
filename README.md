# 此地有故事 · 部署包
此包仅包含运行必需的项目代码、地点、店铺和图片。原项目未修改，未含任何API密钥。
## Python 3.12
pip install -r requirements.txt
uvicorn deploy_app:app --host 127.0.0.1 --port 8000 --no-access-log --workers 1
浏览器打开 http://127.0.0.1:8000 。
## 托管
Dockerfile支持服务端PORT环境变量，默认8080。Python托管的命令见上，改为--host 0.0.0.0 --port $PORT。使用HTTPS，通过托管服务Secret/Environment Variables配置密钥，名称见.env.example；不要把.env上传到Git或公开仓库。没有Key时用关键词及原有距离兜底，不代表实时AI结果。
公共演示版默认关闭实时等时圈，保留已有缓存；限制解析、地址解析和步行API每日及每分钟请求数量，具体见.env.example，超额则走原有兜底。内存计数随重启重置，仅供单worker短期演示，不是完整计费或安全系统。确保评审真实可达、地图及接口可用。境外托管不保证大陆用户可达。
图片来源见data/places.json。此包不包括作品方案、签字或录屏。

地图框架 Leaflet 1.9.4 已随包本地化，附源项目许可证；高德底图和在线接口仍需联网。
