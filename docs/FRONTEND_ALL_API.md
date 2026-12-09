# CampusMate 前端完整接口契约

统一前缀：`/api`。除公开活动、课表、匹配等兼容接口外，账号、通知、好友和聊天接口均使用 Flask HttpOnly Session Cookie。前后端同源时浏览器自动携带 Cookie。

## 1. 登录、注册与个人资料

| 方法 | 路径 | 请求 |
|---|---|---|
| POST | `/auth/login` | JSON：`account,password` |
| POST | `/auth/register` | FormData：`account,password,nickname,avatar?` |
| POST | `/auth/logout` | 无 |
| GET | `/auth/me` | 无 |
| PATCH | `/users/me` | FormData或JSON：个人资料字段 |

注册账号3～20位字母、数字或下划线；密码6～128位；昵称1～30字；头像支持PNG/JPEG/GIF/WebP，最大2MB。注册成功后自动登录。

个人资料支持：`nickname,avatar,school,college,major,grade,gender,interests,bio`。性别可选空、男、女、其他、不公开；兴趣最多10项，每项20字，可用逗号分隔或JSON数组。学校、学院和专业各60字，年级20字，简介200字。

用户对象：

```json
{"id":6,"account":"new_user","name":"新奶娃","nickname":"新奶娃","avatar_url":"/api/avatars/xxx.png","role":"校园用户","school":"中央民族大学","college":"信息工程学院","major":"软件工程","grade":"2024级","gender":"不公开","interests":["自习","摄影"],"bio":"一起自习吧","profile_fields_supported":true}
```

演示账号：`lin / demo123`（主办者）、`chen / demo123`（参与者）。

## 2. 课表

| 方法 | 路径 | 用途 |
|---|---|---|
| GET | `/courses?user_id=1` | 课程列表 |
| POST | `/courses` | 新增课程 |
| DELETE | `/courses/<course_id>` | 删除课程 |

新增课程JSON：

```json
{"user_id":1,"course_name":"数据结构","weekday":3,"start_time":"10:00","end_time":"11:40","location":"教学楼A201"}
```

后端检查星期、时间格式、用户存在性及课程冲突。

## 3. 搭子匹配

```http
GET /api/matches?user_id=1&min_overlap=60
```

核心返回字段：`id,name,major,interests,common_minutes,common_hours,common_slots,common_interests,time_score,interest_score,total_score,match_reason`。

公式：70%共同空闲时间 + 30%兴趣相似度。

## 4. 活动列表、发布、报名与取消

| 方法 | 路径 | 用途 |
|---|---|---|
| GET | `/events?user_id=1` | 活动列表 |
| POST | `/events` | 发布活动 |
| POST | `/events/<event_id>/join` | 报名 |
| DELETE | `/events/<event_id>/join` | 取消自己的报名 |
| POST | `/events/<event_id>/cancel` | 发起人取消整个活动 |
| PATCH | `/events/<event_id>/participants/<user_id>` | 标记attended/absent |

发布活动必须提供：`title,category,event_date,start_time,end_time,location`，可提供 `description,capacity`。登录后发布时后端使用当前用户身份。

取消整个活动JSON：

```json
{"reason":"场地临时关闭"}
```

只有创建者可以取消；取消后活动保留、禁止报名，并向已报名参与者发送通知。

## 5. 活动智能推荐

```http
GET /api/events/recommended?user_id=1
GET /api/events/recommended?user_id=1&include_conflicts=1
```

推荐公式：40%兴趣 + 30%课表空闲 + 30%同类活动实际参加历史。

新增字段：`recommendation_score,recommendation_percent,recommendation_reason,has_time_conflict,conflicting_courses,matched_interests,interest_score,time_score,history_score,same_category_attended`。

## 6. 通知

| 方法 | 路径 | 用途 |
|---|---|---|
| GET | `/notifications?limit=50` | 当前用户通知 |
| PATCH | `/notifications/<id>/read` | 单条已读 |
| POST | `/notifications/read-all` | 全部已读 |

返回结构：

```json
{"unread_count":1,"notifications":[{"id":1,"event_id":1,"type":"event_cancelled","title":"活动已取消","body":"...","created_at":"...","read_at":null}]}
```

通知类型包括：`registration_success,new_registration,registration_cancelled,participant_cancelled,event_cancelled,new_message,friend_request,friend_accepted,direct_message`。参与者取消报名时，本人收到 `registration_cancelled`，活动发起人收到 `participant_cancelled`；发起人取消整个活动时，已报名参与者收到 `event_cancelled`。

## 7. 活动聊天

报名活动后，后端自动创建参与者和活动发起人的会话。

| 方法 | 路径 |
|---|---|
| GET | `/conversations` |
| GET | `/conversations/<id>/messages?after_id=0` |
| POST | `/conversations/<id>/messages` |

发送JSON：`{"text":"你好，我会准时到。"}`。后端根据Cookie确定发送者，消息最多500字。

## 8. 用户搜索与好友申请

| 方法 | 路径 | 用途 |
|---|---|---|
| GET | `/users/search?q=昵称或账号` | 搜索用户 |
| POST | `/friend-requests` | 发送申请，JSON：`receiver_id` |
| GET | `/friend-requests` | 收到和发出的待处理申请 |
| POST | `/friend-requests/<id>/accept` | 接受 |
| POST | `/friend-requests/<id>/reject` | 拒绝 |
| GET | `/friends` | 好友列表 |
| DELETE | `/friends/<friend_id>` | 删除好友 |

搜索结果的 `relationship`：`none,friend,outgoing_pending,incoming_pending`。接受后自动创建好友私聊。

## 9. 好友私聊

| 方法 | 路径 |
|---|---|
| GET | `/direct-conversations` |
| GET | `/direct-conversations/<id>/messages?after_id=0` |
| POST | `/direct-conversations/<id>/messages` |

发送JSON：`{"text":"你好，我们一起参加活动吧！"}`。只有好友双方可以访问；删除好友后权限立即失效。

## 10. 前端轮询建议

- 通知：每10秒或进入通知页时请求一次。
- 活动聊天和好友私聊：每3秒携带最新 `after_id` 拉取新消息。
- 本课程版本使用HTTP短轮询，不使用WebSocket。

## 11. 前端错误处理

- `400`：字段或文件不合法。
- `401`：未登录或密码错误，跳转登录页。
- `403`：没有查看、聊天或取消活动权限。
- `404`：对象不存在。
- `409`：账号重复、重复申请、重复报名或状态冲突。

## 12. 详细文档

总文档足够完成联调；需要具体示例时再查看：

- `docs/FRONTEND_REGISTER_API.md`
- `docs/FRONTEND_ACTIVITY_API.md`
- `docs/FRONTEND_PREVIEW_BACKEND_API.md`
- `docs/FRONTEND_FRIEND_CHAT_API.md`
