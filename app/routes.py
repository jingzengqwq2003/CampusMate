import re
import os
import uuid
from datetime import date
from sqlite3 import IntegrityError
from flask import Blueprint, jsonify, render_template, request, session, current_app, send_from_directory
from werkzeug.security import check_password_hash, generate_password_hash
from .db import get_db
from .matching import match_users
from .activity_recommendation import recommend_events

TIME_RE = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")
ACCOUNT_RE = re.compile(r"^[a-zA-Z0-9_]{3,20}$")
AVATAR_NAME_RE = re.compile(r"^[0-9a-f]{32}\.(?:png|jpe?g|gif|webp)$")
main_bp = Blueprint("main", __name__)
api_bp = Blueprint("api", __name__)

def error(message, status=400): return jsonify(error=message), status
def clean_text(value, max_length):
    value = str(value or "").strip()
    if not value or len(value) > max_length: raise ValueError()
    return value
def valid_time_range(start, end): return bool(TIME_RE.fullmatch(str(start)) and TIME_RE.fullmatch(str(end)) and start < end)
def user_exists(db, user_id): return db.execute("SELECT 1 FROM users WHERE id=?", (user_id,)).fetchone() is not None
def session_user_id(): return session.get("user_id")
def user_payload(row):
    role = "主办者" if row["account"] == "lin" else "参与者" if row["account"] == "chen" else "校园用户"
    avatar = f"/api/avatars/{row['avatar_filename']}" if row["avatar_filename"] else None
    return {"id": row["id"], "account": row["account"], "name": row["name"], "nickname": row["name"], "avatar_url": avatar, "role": role,
            **{key: row[key] or "" for key in ("school", "college", "major", "grade", "gender", "bio")},
            "interests": [tag.strip() for tag in (row["interests"] or "").split(",") if tag.strip()], "profile_fields_supported": True}
def add_notification(db, user_id, event_id, kind, title, body):
    db.execute("INSERT INTO notifications(user_id,event_id,type,title,body) VALUES(?,?,?,?,?)", (user_id, event_id, kind, title, body))

def registration_data():
    return request.get_json(silent=True) or {} if request.is_json else request.form

def save_avatar(upload):
    if not upload or not upload.filename: return None
    extension = os.path.splitext(upload.filename)[1].lower().lstrip(".")
    if extension == "jpeg": extension = "jpg"
    if extension not in {"png", "jpg", "gif", "webp"}: raise ValueError("头像只支持 PNG、JPEG、GIF 或 WebP")
    data = upload.read(current_app.config["MAX_AVATAR_BYTES"] + 1)
    if not data: raise ValueError("头像文件不能为空")
    if len(data) > current_app.config["MAX_AVATAR_BYTES"]: raise ValueError("头像不能超过2MB")
    signatures = {
        "png": data.startswith(b"\x89PNG\r\n\x1a\n"),
        "jpg": data.startswith(b"\xff\xd8\xff"),
        "gif": data.startswith((b"GIF87a", b"GIF89a")),
        "webp": len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP",
    }
    if not signatures[extension]: raise ValueError("头像文件内容与格式不符")
    os.makedirs(current_app.config["AVATAR_FOLDER"], exist_ok=True)
    filename = f"{uuid.uuid4().hex}.{extension}"
    with open(os.path.join(current_app.config["AVATAR_FOLDER"], filename), "wb") as avatar_file:
        avatar_file.write(data)
    return filename

@api_bp.post("/auth/login")
def login():
    data = request.get_json(silent=True) or {}
    account, password = str(data.get("account", "")).strip(), str(data.get("password", ""))
    user = get_db().execute("SELECT * FROM users WHERE account=?", (account,)).fetchone()
    if not user or not user["password_hash"] or not check_password_hash(user["password_hash"], password): return error("账号或密码错误", 401)
    session.clear(); session["user_id"] = user["id"]
    return jsonify(user=user_payload(user))

@api_bp.post("/auth/register")
def register():
    data = registration_data()
    account = str(data.get("account", "")).strip().lower()
    password = str(data.get("password", ""))
    nickname = str(data.get("nickname", "")).strip()
    if not ACCOUNT_RE.fullmatch(account): return error("账号须为3至20位字母、数字或下划线")
    if not 6 <= len(password) <= 128: return error("密码长度须为6至128位")
    if not 1 <= len(nickname) <= 30: return error("昵称长度须为1至30个字符")
    db = get_db()
    if db.execute("SELECT 1 FROM users WHERE account=?", (account,)).fetchone(): return error("账号已存在", 409)
    try:
        avatar_filename = save_avatar(request.files.get("avatar"))
        cursor = db.execute("INSERT INTO users(name,major,interests,account,password_hash,avatar_filename) VALUES(?,?,?,?,?,?)", (nickname, "", "", account, generate_password_hash(password), avatar_filename))
        db.commit()
    except ValueError as exc:
        db.rollback(); return error(str(exc))
    except IntegrityError:
        db.rollback(); return error("账号已存在", 409)
    session.clear(); session["user_id"] = cursor.lastrowid
    user = db.execute("SELECT * FROM users WHERE id=?", (cursor.lastrowid,)).fetchone()
    return jsonify(user=user_payload(user), message="注册成功"), 201

@api_bp.post("/auth/logout")
def logout():
    session.clear(); return jsonify(message="已退出登录")

@api_bp.get("/auth/me")
def auth_me():
    user_id = session_user_id()
    if not user_id: return error("未登录", 401)
    user = get_db().execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if not user: session.clear(); return error("用户不存在", 401)
    return jsonify(user=user_payload(user))

@api_bp.patch("/users/me")
def update_my_profile():
    user_id = session_user_id()
    if not user_id: return error("请先登录", 401)
    data = registration_data(); nickname = str(data.get("nickname", "")).strip()
    if "nickname" in data and not nickname: return error("昵称不能为空")
    if nickname and len(nickname) > 30: return error("昵称不能超过30个字符")
    updates = {}
    for key, limit in {"school":60, "college":60, "major":60, "grade":20, "gender":10, "bio":200}.items():
        if key not in data: continue
        value = str(data[key] or "").strip()
        if len(value) > limit: return error(f"{key} 不能超过{limit}字")
        updates[key] = value
    if "gender" in updates and updates["gender"] not in {"", "男", "女", "其他", "不公开"}: return error("请选择有效的性别选项")
    if "interests" in data:
        raw = data["interests"]
        if not isinstance(raw, (str, list)): return error("兴趣格式不正确")
        source = raw if isinstance(raw, list) else re.split(r"[,，、\n]", raw)
        interests = list(dict.fromkeys(tag.strip() for tag in source if isinstance(tag, str) and tag.strip()))
        if len(interests) > 10 or any(len(tag) > 20 or re.search(r"[,，、\n]", tag) for tag in interests): return error("兴趣最多10项，每项不超过20字")
        updates["interests"] = ",".join(interests)
    try: avatar_filename = save_avatar(request.files.get("avatar"))
    except ValueError as exc: return error(str(exc))
    if not nickname and not avatar_filename and not updates: return error("请至少修改一项资料")
    db = get_db()
    if nickname: db.execute("UPDATE users SET name=? WHERE id=?", (nickname, user_id))
    if avatar_filename: db.execute("UPDATE users SET avatar_filename=? WHERE id=?", (avatar_filename, user_id))
    for key, value in updates.items(): db.execute(f"UPDATE users SET {key}=? WHERE id=?", (value, user_id))
    db.commit(); user = db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    return jsonify(user=user_payload(user), message="个人资料已更新")

@api_bp.get("/avatars/<filename>")
def avatar_file(filename):
    if not AVATAR_NAME_RE.fullmatch(filename): return error("头像不存在", 404)
    return send_from_directory(current_app.config["AVATAR_FOLDER"], filename, max_age=86400)

@main_bp.get("/")
def home(): return render_template("index.html")

@main_bp.get("/health")
def health(): return {"status": "ok", "app": "CampusMate"}

@api_bp.get("/dashboard")
def dashboard():
    db = get_db()
    counts = db.execute("SELECT (SELECT COUNT(*) FROM users),(SELECT COUNT(*) FROM courses),(SELECT COUNT(*) FROM events),(SELECT COUNT(*) FROM registrations)").fetchone()
    return jsonify(users=counts[0], courses=counts[1], events=counts[2], registrations=counts[3])

@api_bp.get("/courses")
def courses():
    user_id = request.args.get("user_id", 1, type=int)
    if user_id is None or user_id < 1: return error("user_id 必须为正整数")
    rows = get_db().execute("SELECT * FROM courses WHERE user_id=? ORDER BY weekday,start_time", (user_id,))
    return jsonify([dict(row) for row in rows])

@api_bp.post("/courses")
def add_course():
    data = request.get_json(silent=True) or {}
    try:
        user_id, weekday = int(data["user_id"]), int(data["weekday"])
        name = clean_text(data["course_name"], 100)
        start, end = str(data["start_time"]), str(data["end_time"])
        location = str(data.get("location", "")).strip()[:100]
    except (KeyError, TypeError, ValueError): return error("缺少必填字段或字段格式不正确")
    if weekday not in range(1, 8): return error("星期必须为 1 到 7")
    if not valid_time_range(start, end): return error("时间须为 HH:MM，且结束时间必须晚于开始时间")
    db = get_db()
    if not user_exists(db, user_id): return error("用户不存在", 404)
    conflict = db.execute("SELECT 1 FROM courses WHERE user_id=? AND weekday=? AND start_time < ? AND end_time > ?", (user_id, weekday, end, start)).fetchone()
    if conflict: return error("该课程与已有课程时间冲突", 409)
    cursor = db.execute("INSERT INTO courses(user_id,course_name,weekday,start_time,end_time,location) VALUES(?,?,?,?,?,?)", (user_id, name, weekday, start, end, location))
    db.commit(); return jsonify(id=cursor.lastrowid, message="课程添加成功"), 201

@api_bp.delete("/courses/<int:course_id>")
def delete_course(course_id):
    db = get_db(); cursor = db.execute("DELETE FROM courses WHERE id=?", (course_id,)); db.commit()
    return (jsonify(message="课程已删除"), 200) if cursor.rowcount else error("课程不存在", 404)

@api_bp.get("/matches")
def matches():
    user_id = request.args.get("user_id", 1, type=int); threshold = request.args.get("min_overlap", 60, type=int)
    if user_id is None or user_id < 1: return error("user_id 必须为正整数")
    if threshold is None or threshold < 0 or threshold > 7 * 14 * 60: return error("min_overlap 必须在 0 到 5880 之间")
    if not user_exists(get_db(), user_id): return error("用户不存在", 404)
    return jsonify(match_users(user_id, threshold))

@api_bp.get("/events")
def events():
    user_id = request.args.get("user_id", 1, type=int)
    if user_id is None or user_id < 1: return error("user_id 必须为正整数")
    rows = get_db().execute("SELECT e.*,u.name creator_name,(SELECT COUNT(*) FROM registrations r WHERE r.event_id=e.id AND r.status IN ('registered','attended')) joined,(SELECT COUNT(*) FROM registrations r WHERE r.event_id=e.id AND r.user_id=? AND r.status IN ('registered','attended')) joined_by_me FROM events e JOIN users u ON u.id=e.creator_id ORDER BY event_date,start_time", (user_id,))
    return jsonify([dict(row) for row in rows])

@api_bp.get("/events/recommended")
def recommended_events():
    user_id = request.args.get("user_id", 1, type=int)
    include_conflicts = request.args.get("include_conflicts", "0").lower() in {"1", "true", "yes"}
    if user_id is None or user_id < 1: return error("user_id 必须为正整数")
    if not user_exists(get_db(), user_id): return error("用户不存在", 404)
    return jsonify(recommend_events(user_id, include_conflicts))

@api_bp.post("/events")
def add_event():
    data = request.get_json(silent=True) or {}
    try:
        creator_id = session_user_id() or int(data["creator_id"]); title = clean_text(data["title"], 100); category = clean_text(data["category"], 30)
        event_date = date.fromisoformat(str(data["event_date"])).isoformat(); start, end = str(data["start_time"]), str(data["end_time"])
        capacity = int(data.get("capacity", 20)); location = clean_text(data["location"], 100); description = str(data.get("description", "")).strip()[:1000]
    except (KeyError, TypeError, ValueError): return error("缺少必填字段或字段格式不正确")
    if not valid_time_range(start, end): return error("时间须为 HH:MM，且结束时间必须晚于开始时间")
    if not 1 <= capacity <= 1000: return error("人数上限必须在 1 到 1000 之间")
    db = get_db()
    if not user_exists(db, creator_id): return error("创建者不存在", 404)
    cursor = db.execute("INSERT INTO events(creator_id,title,category,event_date,start_time,end_time,location,description,capacity) VALUES(?,?,?,?,?,?,?,?,?)", (creator_id, title, category, event_date, start, end, location, description, capacity))
    db.commit(); return jsonify(id=cursor.lastrowid, message="活动发布成功"), 201

@api_bp.post("/events/<int:event_id>/join")
def join(event_id):
    data = request.get_json(silent=True) or {}
    try: user_id = session_user_id() or int(data.get("user_id", 1))
    except (TypeError, ValueError): return error("user_id 格式不正确")
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        event = db.execute("SELECT capacity,status,creator_id,title FROM events WHERE id=?", (event_id,)).fetchone()
        if not event: db.rollback(); return error("活动不存在", 404)
        if event["status"] != "active": db.rollback(); return error("活动已取消，无法报名", 409)
        if not user_exists(db, user_id): db.rollback(); return error("用户不存在", 404)
        existing = db.execute("SELECT status FROM registrations WHERE event_id=? AND user_id=?", (event_id, user_id)).fetchone()
        if existing and existing["status"] in {"registered", "attended"}: db.rollback(); return error("你已经报名该活动", 409)
        count = db.execute("SELECT COUNT(*) FROM registrations WHERE event_id=? AND status IN ('registered','attended')", (event_id,)).fetchone()[0]
        if count >= event["capacity"]: db.rollback(); return error("活动名额已满", 409)
        if existing:
            db.execute("UPDATE registrations SET status='registered',registered_at=CURRENT_TIMESTAMP,cancelled_at=NULL,attended_at=NULL WHERE event_id=? AND user_id=?", (event_id, user_id))
        else:
            db.execute("INSERT INTO registrations(event_id,user_id,status,registered_at) VALUES(?,?,'registered',CURRENT_TIMESTAMP)", (event_id, user_id))
        if user_id != event["creator_id"]:
            db.execute("INSERT OR IGNORE INTO conversations(event_id,creator_id,participant_id) VALUES(?,?,?)", (event_id, event["creator_id"], user_id))
        add_notification(db, user_id, event_id, "registration_success", "报名成功", f"你已成功报名「{event['title']}」。")
        if user_id != event["creator_id"]:
            participant = db.execute("SELECT name FROM users WHERE id=?", (user_id,)).fetchone()
            add_notification(db, event["creator_id"], event_id, "new_registration", "收到新报名", f"{participant['name']} 报名了「{event['title']}」。")
        db.commit(); return jsonify(message="报名成功", status="registered")
    except IntegrityError: db.rollback(); return error("你已经报名该活动", 409)

@api_bp.delete("/events/<int:event_id>/join")
def cancel(event_id):
    data = request.get_json(silent=True) or {}
    try: user_id = session_user_id() or int(data.get("user_id", 1))
    except (TypeError, ValueError): return error("user_id 格式不正确")
    db = get_db()
    registration = db.execute("SELECT e.title,e.creator_id,u.name participant_name FROM registrations r JOIN events e ON e.id=r.event_id JOIN users u ON u.id=r.user_id WHERE r.event_id=? AND r.user_id=? AND r.status='registered'", (event_id, user_id)).fetchone()
    if not registration: return error("未找到有效报名记录", 404)
    db.execute("UPDATE registrations SET status='cancelled',cancelled_at=CURRENT_TIMESTAMP WHERE event_id=? AND user_id=? AND status='registered'", (event_id, user_id))
    add_notification(db, user_id, event_id, "registration_cancelled", "已取消报名", f"你已取消「{registration['title']}」的报名。")
    if registration["creator_id"] != user_id:
        add_notification(db, registration["creator_id"], event_id, "participant_cancelled", "参与者取消报名", f"{registration['participant_name']} 取消了「{registration['title']}」的报名。")
    db.commit()
    return jsonify(message="已取消报名，通知已发送", status="cancelled")

@api_bp.patch("/events/<int:event_id>/participants/<int:user_id>")
def update_participation(event_id, user_id):
    """Demo/admin endpoint used after an activity to record actual attendance."""
    data = request.get_json(silent=True) or {}
    status = str(data.get("status", "")).strip().lower()
    if status not in {"attended", "absent"}: return error("status 只能是 attended 或 absent")
    db = get_db()
    event = db.execute("SELECT creator_id FROM events WHERE id=?", (event_id,)).fetchone()
    if not event: return error("活动不存在", 404)
    cursor = db.execute("UPDATE registrations SET status=?,attended_at=CASE WHEN ?='attended' THEN CURRENT_TIMESTAMP ELSE NULL END WHERE event_id=? AND user_id=? AND status='registered'", (status, status, event_id, user_id))
    db.commit()
    return (jsonify(message="参与状态已更新", status=status), 200) if cursor.rowcount else error("未找到待确认的报名记录", 404)

@api_bp.post("/events/<int:event_id>/cancel")
def cancel_event(event_id):
    creator_id = session_user_id()
    if not creator_id: return error("请先登录", 401)
    data = request.get_json(silent=True) or {}
    try: reason = clean_text(data.get("reason"), 300)
    except ValueError: return error("取消原因不能为空且不能超过300字")
    db = get_db(); event = db.execute("SELECT * FROM events WHERE id=?", (event_id,)).fetchone()
    if not event: return error("活动不存在", 404)
    if event["creator_id"] != creator_id: return error("只有活动发起人可以取消活动", 403)
    if event["status"] == "cancelled": return error("活动已经取消", 409)
    participants = db.execute("SELECT user_id FROM registrations WHERE event_id=? AND status='registered'", (event_id,)).fetchall()
    db.execute("UPDATE events SET status='cancelled',cancel_reason=?,cancelled_at=CURRENT_TIMESTAMP WHERE id=?", (reason, event_id))
    db.execute("UPDATE registrations SET status='event_cancelled',cancelled_at=CURRENT_TIMESTAMP WHERE event_id=? AND status='registered'", (event_id,))
    for participant in participants:
        add_notification(db, participant["user_id"], event_id, "event_cancelled", "活动已取消", f"「{event['title']}」已取消。原因：{reason}")
    add_notification(db, creator_id, event_id, "event_cancelled", "活动已取消", f"你已取消「{event['title']}」。原因：{reason}")
    db.commit()
    return jsonify(event={"id": event_id, "status": "cancelled", "cancel_reason": reason})

@api_bp.get("/notifications")
def notifications():
    user_id = session_user_id()
    if not user_id: return error("请先登录", 401)
    limit = min(max(request.args.get("limit", 50, type=int) or 50, 1), 100)
    rows = get_db().execute("SELECT id,event_id,type,title,body,created_at,read_at FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT ?", (user_id, limit)).fetchall()
    items = [dict(row) for row in rows]
    return jsonify(notifications=items, unread_count=sum(item["read_at"] is None for item in items))

@api_bp.patch("/notifications/<int:notification_id>/read")
def read_notification(notification_id):
    user_id = session_user_id()
    if not user_id: return error("请先登录", 401)
    db = get_db(); cursor = db.execute("UPDATE notifications SET read_at=COALESCE(read_at,CURRENT_TIMESTAMP) WHERE id=? AND user_id=?", (notification_id, user_id)); db.commit()
    return jsonify(message="已标为已读") if cursor.rowcount else error("通知不存在", 404)

@api_bp.post("/notifications/read-all")
def read_all_notifications():
    user_id = session_user_id()
    if not user_id: return error("请先登录", 401)
    db = get_db(); cursor = db.execute("UPDATE notifications SET read_at=CURRENT_TIMESTAMP WHERE user_id=? AND read_at IS NULL", (user_id,)); db.commit()
    return jsonify(message="全部通知已读", updated=cursor.rowcount)

@api_bp.get("/conversations")
def conversations():
    user_id = session_user_id()
    if not user_id: return error("请先登录", 401)
    rows = get_db().execute("SELECT c.id,c.event_id,e.title event_title,c.creator_id,c.participant_id,u1.name creator_name,u2.name participant_name,(SELECT text FROM messages m WHERE m.conversation_id=c.id ORDER BY m.id DESC LIMIT 1) last_message,(SELECT created_at FROM messages m WHERE m.conversation_id=c.id ORDER BY m.id DESC LIMIT 1) last_message_at FROM conversations c JOIN events e ON e.id=c.event_id JOIN users u1 ON u1.id=c.creator_id JOIN users u2 ON u2.id=c.participant_id WHERE c.creator_id=? OR c.participant_id=? ORDER BY COALESCE(last_message_at,c.created_at) DESC", (user_id, user_id)).fetchall()
    return jsonify([dict(row) for row in rows])

def accessible_conversation(db, conversation_id, user_id):
    return db.execute("SELECT c.*,e.title event_title FROM conversations c JOIN events e ON e.id=c.event_id WHERE c.id=? AND (c.creator_id=? OR c.participant_id=?)", (conversation_id, user_id, user_id)).fetchone()

@api_bp.get("/conversations/<int:conversation_id>/messages")
def conversation_messages(conversation_id):
    user_id = session_user_id()
    if not user_id: return error("请先登录", 401)
    db = get_db(); conversation = accessible_conversation(db, conversation_id, user_id)
    if not conversation: return error("无权查看该会话", 403)
    after_id = max(request.args.get("after_id", 0, type=int) or 0, 0)
    rows = db.execute("SELECT id,conversation_id,sender_id,text,created_at FROM messages WHERE conversation_id=? AND id>? ORDER BY id LIMIT 100", (conversation_id, after_id)).fetchall()
    return jsonify([dict(row) for row in rows])

@api_bp.post("/conversations/<int:conversation_id>/messages")
def send_message(conversation_id):
    sender_id = session_user_id()
    if not sender_id: return error("请先登录", 401)
    data = request.get_json(silent=True) or {}
    try: text = clean_text(data.get("text"), 500)
    except ValueError: return error("消息不能为空且不能超过500字")
    db = get_db(); conversation = accessible_conversation(db, conversation_id, sender_id)
    if not conversation: return error("无权发送到该会话", 403)
    receiver_id = conversation["participant_id"] if sender_id == conversation["creator_id"] else conversation["creator_id"]
    cursor = db.execute("INSERT INTO messages(conversation_id,sender_id,text) VALUES(?,?,?)", (conversation_id, sender_id, text))
    sender = db.execute("SELECT name FROM users WHERE id=?", (sender_id,)).fetchone()
    add_notification(db, receiver_id, conversation["event_id"], "new_message", "收到新消息", f"{sender['name']} 在「{conversation['event_title']}」中发来消息。")
    db.commit()
    message = db.execute("SELECT id,conversation_id,sender_id,text,created_at FROM messages WHERE id=?", (cursor.lastrowid,)).fetchone()
    return jsonify(message=dict(message)), 201
