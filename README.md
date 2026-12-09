# 民大蛙友圈

民大蛙友圈是一款面向高校学生的校园社交与活动组队平台，旨在帮助学生根据课程空闲时间和兴趣爱好寻找搭子，参与校园活动，拓展校园社交。

项目采用 HTML、CSS、原生 JavaScript、Python Flask 和 SQLite 实现，前后端通过 REST API 进行数据交互，提供课表管理、智能搭子匹配、活动发布与推荐、活动报名、好友管理及私聊等功能。

## 核心功能

### 用户管理
- 用户注册、登录和退出登录。
- 密码哈希存储与 Session 会话管理。
- 个人资料编辑、头像上传。

### 课表与搭子匹配
- 个人课程的新增、删除和查看。
- 根据课程安排计算每周共同空闲时间。
- 根据兴趣标签计算 Jaccard 相似度。
- 综合时间和兴趣得分，对候选用户进行排序。

### 校园活动
- 活动浏览、发布、报名和取消报名。
- 活动智能推荐及推荐理由展示。
- 活动取消通知、报名通知和参与情况管理。

### 社交功能
- 用户搜索与好友申请。
- 好友列表及好友删除。
- 好友之间的私聊。
- 活动主办者与参与者之间的聊天。

### 数据管理
- 使用 SQLite 保存用户、课程、活动、报名及社交数据。
- 通过 REST API 实现前后端数据交互。

## 环境
建议 Python 3.10+。首次运行会自动建库并写入演示数据。

## Windows 启动
```powershell
cd CampusMate_HTML_Flask_SQLite
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```
浏览器访问 http://127.0.0.1:5000

若 PowerShell 不允许激活脚本，可使用 CMD：
```bat
.venv\Scripts\activate.bat
```

## macOS / Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

## 手动测试
1. 打开首页，确认总览数字正常加载。
2. 进入“我的课表”，新增一门课程，确认列表出现；删除后确认消失。
3. 进入“搭子匹配”，切换最低共同空闲时间，观察候选列表和分数变化。
4. 进入“活动广场”，发布活动，确认卡片出现。
5. 点击“立即报名”，按钮变为“已报名”；再次点击取消报名。
6. 刷新页面，确认课程、活动和报名仍然存在（数据保存在 SQLite）。

## API 测试
| 方法 | 路径 | 用途 |
|---|---|---|
| GET | `/health` | 健康检查 |
| GET | `/api/dashboard` | 统计信息 |
| GET | `/api/courses?user_id=1` | 课程列表 |
| POST | `/api/courses` | 新增课程 |
| DELETE | `/api/courses/<id>` | 删除课程 |
| GET | `/api/matches?user_id=1&min_overlap=60` | 匹配结果 |
| GET | `/api/events` | 活动列表 |
| GET | `/api/events/recommended?user_id=1` | 个性化活动推荐 |
| POST | `/api/events` | 发布活动 |
| POST | `/api/events/<id>/join` | 报名 |
| DELETE | `/api/events/<id>/join` | 取消报名 |
| PATCH | `/api/events/<id>/participants/<user_id>` | 记录已参加或未参加 |
| POST | `/api/auth/login` | 双账号演示登录 |
| POST | `/api/auth/register` | 注册并可上传头像 |
| GET | `/api/auth/me` | 获取当前登录用户 |
| POST | `/api/auth/logout` | 退出登录 |
| PATCH | `/api/users/me` | 修改昵称或头像 |
| POST | `/api/events/<id>/cancel` | 主办者取消整个活动 |
| GET | `/api/notifications` | 当前用户通知列表 |
| GET | `/api/conversations` | 当前用户活动会话 |
| GET/POST | `/api/conversations/<id>/messages` | 读取或发送聊天消息 |
| GET | `/api/users/search` | 搜索可添加的用户 |
| GET/POST | `/api/friend-requests` | 查看或发送好友申请 |
| GET | `/api/friends` | 好友列表 |
| GET/POST | `/api/direct-conversations/<id>/messages` | 读取或发送好友私聊 |

新增课程 POST JSON 示例：
```json
{"user_id":1,"course_name":"数据结构","weekday":3,"start_time":"10:00","end_time":"11:40","location":"教学楼 A201"}
```

## 自动化测试
```bash
pip install -r requirements-dev.txt
pytest -q
```

2号成员的后端优化设计、接口兼容性和对比实验方法见 [`docs/BACKEND_OPTIMIZATION.md`](docs/BACKEND_OPTIMIZATION.md)。

3号前端联调统一使用 [`docs/FRONTEND_ALL_API.md`](docs/FRONTEND_ALL_API.md)，其他前端文档作为详细示例补充。

## 匹配算法
1. 将每天 08:00–22:00 视为可安排时段，减去课程占用区间得到空闲区间。
2. 计算当前用户与候选用户每天空闲区间的交集，并累加每周共同空闲分钟数。
3. 兴趣相似度使用 Jaccard：交集标签数 / 并集标签数。
4. 综合分：`0.7 × 时间分 + 0.3 × 兴趣分`。
5. 时间分按每周 7 天、每天 14 小时（08:00–22:00）的可安排总时长归一化；共同空闲时间低于阈值的候选人不进入结果。

权重是课程项目中的规则设定，不代表经用户研究验证的最优参数。

## 管道-过滤器设计
匹配逻辑已实现为可组合的管道—过滤器：请求校验 → 批量加载 → 候选过滤 → 共同空闲计算/过滤 → 兴趣相似度 → 综合评分 → 稳定排序与输出。各阶段是独立 Filter 类，并通过 `MatchContext` 传递数据。架构优化前后的性能结论应由4号成员使用相同数据、环境和测量方式进行实验，不应把演示界面中的数据当作正式实验结果。

## 目录
```text
CampusMate/
│
├── app/
│   ├── __init__.py
│   ├── db.py
│   ├── routes.py
│   ├── matching.py
│   ├── activity_recommendation.py
│   │
│   ├── templates/
│   │   └── index.html
│   │
│   └── static/
│       ├── css/
│       │   └── style.css
│       │
│       └── js/
│           └── app.js
│
├── docs/
│   ├── BACKEND_OPTIMIZATION.md
│   └── FRONTEND_ALL_API.md
│
├── tests/
│   └── test_app.py
│
├── instance/
│   └── campusmate.sqlite3
│
├── config.py
├── run.py
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

## 当前版本说明与功能边界

本项目为课程设计的完整演示版本，已完成前后端整合。

- 用户系统已实现真实注册、登录、密码哈希验证及 Session 会话管理。
- 支持用户资料编辑、头像上传、好友关系和私聊。
- 支持课表管理、智能搭子匹配、活动发布、推荐和报名等功能。
- 后端采用 Flask + SQLite，前端通过 REST API 与后端交互。
- 匹配算法采用管道—过滤器设计，并完成批量数据库读取优化。

### 测试情况
- 后端自动化测试：32 项通过。
- 前端自动化检查：全部通过。
- 本地完成登录及主要功能验证。

### 项目运行范围
当前版本主要面向课程演示和本地运行，尚未进行正式生产环境部署。实时通信、生产环境安全配置及大规模并发能力仍有进一步完善空间。
