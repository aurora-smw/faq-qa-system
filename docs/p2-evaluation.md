# P2 评估：混合检索、Docker、PWA、审计与 LICENSE

## 1. 混合检索对比

评估口径与页面“效果评估”页一致：95 条 FAQ、377 条展开样本（95 条标准问法 + 282 条别名；2026-12-12 扩库后为 375/1497/1122，本文为扩充前基线），留一法排除当前查询本身，按 FAQ 去重后取 Top-3。

| 方案 | Top-1 | Top-3 | MRR |
| --- | ---: | ---: | ---: |
| 字符计数 + 余弦 | 79.05% | 94.16% | 0.8572 |
| 字符 + IDF（当前） | 81.17% | 94.69% | 0.8714 |
| 字符 + 双字 IDF | 81.43% | 94.96% | 0.8731 |
| 字符 + BM25 | 81.17% | 94.69% | 0.8736 |

结论：

- 字符 + 双字 IDF 相对当前方案 Top-1 提升 **+0.26pp**、Top-3 **+0.27pp**、MRR **+0.17pp**，按 377 条样本折算约多命中 1 条，提升不足以抵消双字索引的复杂度和解释成本。
- 字符 + BM25 的 MRR 略高（+0.22pp），但 Top-1/Top-3 与当前方案相同，且需要维护长度归一化参数，暂不替换生产检索器。
- 当前继续使用“字符 + IDF + 余弦”，保持与页面解释、测试和 PPT 指标一致；当 FAQ 超过 500 条、或别名 Top-1 成为主要瓶颈时，再切换双字/混合方案，并用同一留一法脚本复测。

## 2. Docker

新增：

- `Dockerfile`：Python 3.11 slim，安装 `requirements.txt`，以 `FAQ_HOST=0.0.0.0` 启动 `web_demo.py`，带健康检查。
- `docker-compose.yml`：映射 `7860:7860`，支持 `FAQ_ADMIN_TOKEN` 注入。
- `.dockerignore`：排除 `.env`、缓存、提交包、反馈/审计运行数据。

本机未安装 Docker，未执行真实镜像构建；Dockerfile 只做了静态检查。部署时运行：

```bash
docker compose up --build
```

然后访问 `http://127.0.0.1:7860/`。`.env` 不会进入镜像；如需模型，通过环境变量或 Compose 注入。

## 3. PWA

新增：

- `web_static/manifest.webmanifest`：名称、主题色、standalone 显示、192/512 图标。
- `web_static/sw.js`：应用壳缓存；导航请求网络优先、失败回退缓存；`/api/` 与 `/admin` 不缓存。
- `web_static/icons/`：192、512、180 三种 PNG 图标。
- `web_demo.py` 路由：`/manifest.webmanifest`、`/sw.js`、`/icons/{name}`。
- `app.js` 在页面加载后注册 Service Worker。

用手机/桌面 Chrome 打开后，可通过浏览器“安装应用”把页面作为独立窗口使用。PWA 只缓存静态壳，不缓存问答接口和反馈数据。

## 4. 登录审计

- 管理接口继续使用可选 `FAQ_ADMIN_TOKEN` / `X-Admin-Token`；默认本地演示免鉴权，公网部署必须设置。
- 新增 `data/admin_audit.jsonl`，记录导入、审核、未授权访问的时间、客户端 IP 和操作摘要；不记录 Token。
- `/admin` 增加“操作审计”卡片；`GET /api/admin/audit` 返回最近记录。
- 审计文件被 `.gitignore` 忽略，不进入提交包。

## 5. LICENSE

项目新增 MIT License，允许课程展示、复制和修改；第三方依赖和参考项目仍遵循各自许可证。
