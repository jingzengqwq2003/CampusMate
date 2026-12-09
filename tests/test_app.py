import io,os,shutil,tempfile,pytest
from app import create_app
from app.matching import WEEK_MINUTES, free_intervals, interval_intersections
@pytest.fixture()
def client():
 fd,path=tempfile.mkstemp()
 avatar_dir=tempfile.mkdtemp()
 app=create_app({"TESTING":True,"DATABASE":path,"SECRET_KEY":"test","AVATAR_FOLDER":avatar_dir})
 with app.test_client() as c: yield c
 os.close(fd); os.unlink(path); shutil.rmtree(avatar_dir)
def test_home_health(client):
 assert client.get("/").status_code==200
 assert client.get("/health").json["status"]=="ok"
def test_seeded_dashboard(client):
 d=client.get("/api/dashboard").json
 assert d["users"]>=5 and d["courses"]>=1
def test_course_create_delete(client):
 r=client.post("/api/courses",json={"user_id":1,"course_name":"测试课","weekday":6,"start_time":"09:00","end_time":"10:30"})
 assert r.status_code==201
 assert client.delete("/api/courses/"+str(r.json["id"])).status_code==200
def test_match_api(client):
 result=client.get("/api/matches?min_overlap=30").json
 assert isinstance(result,list) and result
 assert {"common_slots","common_interests","match_reason","total_score"} <= result[0].keys()
 assert 0 <= result[0]["time_score"] <= 1
 assert result == sorted(result,key=lambda x:(-x["total_score"],x["id"]))
def test_event_duplicate_registration(client):
 eid=client.get("/api/events").json[0]["id"]
 assert client.post(f"/api/events/{eid}/join",json={"user_id":1}).status_code==200
 assert client.post(f"/api/events/{eid}/join",json={"user_id":1}).status_code==409

def test_course_rejects_bad_and_conflicting_input(client):
 base={"user_id":1,"course_name":"测试课","weekday":1,"start_time":"10:00","end_time":"11:00"}
 assert client.post("/api/courses",json={**base,"course_name":"   "}).status_code==400
 assert client.post("/api/courses",json={**base,"start_time":"9:00"}).status_code==400
 assert client.post("/api/courses",json={**base,"start_time":"08:30","end_time":"09:00"}).status_code==409

def test_match_validation(client):
 assert client.get("/api/matches?user_id=999").status_code==404
 assert client.get("/api/matches?min_overlap=-1").status_code==400
 assert client.get(f"/api/matches?min_overlap={WEEK_MINUTES+1}").status_code==400

def test_free_intervals_merge_overlapping_courses():
 courses=[
  {"weekday":1,"start_time":"07:00","end_time":"09:00"},
  {"weekday":1,"start_time":"08:30","end_time":"10:00"},
  {"weekday":1,"start_time":"21:00","end_time":"23:00"},
 ]
 assert free_intervals(courses,1)==[(600,1260)]

def test_interval_intersections_returns_real_slots():
 assert interval_intersections([(480,600),(660,720)],[(540,690)])==[(540,600),(660,690)]

def test_event_validation_and_capacity(client):
 invalid={"creator_id":1,"title":"活动","category":"运动","event_date":"not-a-date","start_time":"09:00","end_time":"10:00","location":"体育馆"}
 assert client.post("/api/events",json=invalid).status_code==400
 event={**invalid,"event_date":"2026-12-20","capacity":1}
 created=client.post("/api/events",json=event)
 assert created.status_code==201
 eid=created.json["id"]
 assert client.post(f"/api/events/{eid}/join",json={"user_id":2}).status_code==200
 assert client.post(f"/api/events/{eid}/join",json={"user_id":3}).status_code==409

def test_recommended_events_detect_course_conflict(client):
 event={"creator_id":2,"title":"周一晨间活动","category":"学习","event_date":"2026-12-07","start_time":"08:30","end_time":"09:30","location":"图书馆","capacity":10}
 created=client.post("/api/events",json=event)
 assert created.status_code==201
 eid=created.json["id"]
 default=client.get("/api/events/recommended?user_id=1").json
 assert all(item["id"] != eid for item in default)
 all_events=client.get("/api/events/recommended?user_id=1&include_conflicts=1").json
 conflict=next(item for item in all_events if item["id"]==eid)
 assert conflict["has_time_conflict"] is True
 assert conflict["conflicting_courses"][0]["course_name"]=="数据库系统"
 assert conflict["time_score"]==0

def test_recommendation_uses_attendance_history(client):
 event=client.get("/api/events").json[0]
 eid=event["id"]
 assert client.post(f"/api/events/{eid}/join",json={"user_id":1}).status_code==200
 marked=client.patch(f"/api/events/{eid}/participants/1",json={"status":"attended"})
 assert marked.status_code==200
 recommended=client.get("/api/events/recommended?user_id=1&include_conflicts=1").json
 same_category=[item for item in recommended if item["category"]==event["category"]]
 assert same_category and same_category[0]["same_category_attended"]>=1
 assert same_category[0]["history_score"]==1
 assert "参加过" in same_category[0]["recommendation_reason"]

def test_cancel_keeps_history_and_allows_rejoin(client):
 eid=client.get("/api/events").json[0]["id"]
 assert client.post(f"/api/events/{eid}/join",json={"user_id":2}).status_code==200
 cancelled=client.delete(f"/api/events/{eid}/join",json={"user_id":2})
 assert cancelled.status_code==200 and cancelled.json["status"]=="cancelled"
 assert client.post(f"/api/events/{eid}/join",json={"user_id":2}).status_code==200
 assert client.patch(f"/api/events/{eid}/participants/2",json={"status":"absent"}).status_code==200

def test_cancel_registration_notifies_participant_and_creator(client):
 eid=client.get("/api/events").json[0]["id"]
 assert login_as(client,"chen").status_code==200
 assert client.post(f"/api/events/{eid}/join",json={"user_id":2}).status_code==200
 cancelled=client.delete(f"/api/events/{eid}/join",json={"user_id":2})
 assert cancelled.status_code==200 and "通知" in cancelled.json["message"]
 participant_notices=client.get("/api/notifications").json["notifications"]
 self_notice=next(item for item in participant_notices if item["type"]=="registration_cancelled")
 assert "已取消" in self_notice["body"]
 client.post("/api/auth/logout"); assert login_as(client,"lin").status_code==200
 creator_notices=client.get("/api/notifications").json["notifications"]
 creator_notice=next(item for item in creator_notices if item["type"]=="participant_cancelled")
 assert "陈同学" in creator_notice["body"] and "取消" in creator_notice["body"]

def test_event_requires_location(client):
 event={"creator_id":1,"title":"无地点活动","category":"学习","event_date":"2026-12-20","start_time":"09:00","end_time":"10:00"}
 assert client.post("/api/events",json=event).status_code==400

def login_as(client, account):
 return client.post("/api/auth/login",json={"account":account,"password":"demo123"})

def test_demo_login_logout_and_me(client):
 assert client.get("/api/auth/me").status_code==401
 logged=login_as(client,"lin")
 assert logged.status_code==200 and logged.json["user"]["id"]==1
 assert logged.json["user"]["role"]=="主办者"
 assert client.get("/api/auth/me").json["user"]["account"]=="lin"
 assert client.post("/api/auth/logout").status_code==200
 assert client.get("/api/auth/me").status_code==401
 assert client.post("/api/auth/login",json={"account":"lin","password":"wrong"}).status_code==401

def test_registration_notification_and_activity_chat(client):
 eid=client.get("/api/events").json[0]["id"]
 assert login_as(client,"chen").status_code==200
 assert client.post(f"/api/events/{eid}/join",json={"user_id":2}).status_code==200
 notices=client.get("/api/notifications").json
 assert notices["unread_count"]>=1
 assert any(n["type"]=="registration_success" for n in notices["notifications"])
 conversations=client.get("/api/conversations").json
 assert len(conversations)==1
 cid=conversations[0]["id"]
 sent=client.post(f"/api/conversations/{cid}/messages",json={"text":"你好，我会准时到。"})
 assert sent.status_code==201 and sent.json["message"]["sender_id"]==2
 assert client.post("/api/auth/logout").status_code==200
 assert login_as(client,"lin").status_code==200
 creator_conversations=client.get("/api/conversations").json
 assert creator_conversations[0]["last_message"]=="你好，我会准时到。"
 messages=client.get(f"/api/conversations/{cid}/messages").json
 assert messages[0]["text"]=="你好，我会准时到。"
 reply=client.post(f"/api/conversations/{cid}/messages",json={"text":"好的，活动现场见！"})
 assert reply.status_code==201 and reply.json["message"]["sender_id"]==1

def test_creator_cancels_event_and_participant_is_notified(client):
 eid=client.get("/api/events").json[0]["id"]
 assert login_as(client,"chen").status_code==200
 assert client.post(f"/api/events/{eid}/join",json={"user_id":2}).status_code==200
 client.post("/api/auth/logout")
 assert login_as(client,"lin").status_code==200
 cancelled=client.post(f"/api/events/{eid}/cancel",json={"reason":"场地临时关闭"})
 assert cancelled.status_code==200
 assert cancelled.json["event"]=={"id":eid,"status":"cancelled","cancel_reason":"场地临时关闭"}
 assert client.post(f"/api/events/{eid}/join",json={"user_id":2}).status_code==409
 client.post("/api/auth/logout")
 assert login_as(client,"chen").status_code==200
 notices=client.get("/api/notifications").json
 cancellation=next(n for n in notices["notifications"] if n["type"]=="event_cancelled")
 assert "场地临时关闭" in cancellation["body"]
 assert client.patch(f"/api/notifications/{cancellation['id']}/read").status_code==200
 assert client.post("/api/notifications/read-all").status_code==200
 assert client.get("/api/notifications").json["unread_count"]==0

def test_non_creator_cannot_cancel_event_or_read_chat(client):
 eid=client.get("/api/events").json[0]["id"]
 assert login_as(client,"chen").status_code==200
 assert client.post(f"/api/events/{eid}/cancel",json={"reason":"测试"}).status_code==403
 assert client.get("/api/conversations/999/messages").status_code==403

def test_real_registration_logs_user_in(client):
 registered=client.post("/api/auth/register",json={"account":"new_user","password":"secret123","nickname":"新奶娃"})
 assert registered.status_code==201
 assert registered.json["user"]["account"]=="new_user"
 assert registered.json["user"]["nickname"]=="新奶娃"
 assert registered.json["user"]["avatar_url"] is None
 assert registered.json["user"]["role"]=="校园用户"
 assert client.get("/api/auth/me").json["user"]["nickname"]=="新奶娃"
 assert client.post("/api/auth/register",json={"account":"new_user","password":"secret123","nickname":"重复账号"}).status_code==409

def test_registration_avatar_and_profile_update(client):
 png=b"\x89PNG\r\n\x1a\n"+b"demo-avatar"
 registered=client.post("/api/auth/register",data={"account":"avatar_user","password":"secret123","nickname":"头像奶娃","avatar":(io.BytesIO(png),"avatar.png")},content_type="multipart/form-data")
 assert registered.status_code==201
 avatar_url=registered.json["user"]["avatar_url"]
 assert avatar_url and client.get(avatar_url).status_code==200
 updated=client.patch("/api/users/me",data={"nickname":"改名后的奶娃"},content_type="multipart/form-data")
 assert updated.status_code==200 and updated.json["user"]["nickname"]=="改名后的奶娃"

def test_registration_rejects_invalid_avatar_and_fields(client):
 assert client.post("/api/auth/register",json={"account":"x","password":"123","nickname":""}).status_code==400
 invalid=client.post("/api/auth/register",data={"account":"valid_user","password":"secret123","nickname":"用户","avatar":(io.BytesIO(b"not an image"),"avatar.png")},content_type="multipart/form-data")
 assert invalid.status_code==400

def test_friend_request_accept_and_real_direct_chat(client):
 assert login_as(client,"lin").status_code==200
 search=client.get("/api/users/search?q=chen").json
 assert search[0]["account"]=="chen" and search[0]["relationship"]=="none"
 created=client.post("/api/friend-requests",json={"receiver_id":2})
 assert created.status_code==201
 request_id=created.json["request"]["id"]
 assert client.post("/api/friend-requests",json={"receiver_id":2}).status_code==409
 client.post("/api/auth/logout")
 assert login_as(client,"chen").status_code==200
 requests=client.get("/api/friend-requests").json
 assert requests["incoming"][0]["id"]==request_id
 accepted=client.post(f"/api/friend-requests/{request_id}/accept")
 assert accepted.status_code==200
 conversation_id=accepted.json["friendship"]["conversation_id"]
 friends=client.get("/api/friends").json
 assert friends[0]["account"]=="lin" and friends[0]["conversation_id"]==conversation_id
 sent=client.post(f"/api/direct-conversations/{conversation_id}/messages",json={"text":"你好，我们已经是好友啦！"})
 assert sent.status_code==201 and sent.json["message"]["sender_id"]==2
 client.post("/api/auth/logout")
 assert login_as(client,"lin").status_code==200
 conversations=client.get("/api/direct-conversations").json
 assert conversations[0]["last_message"]=="你好，我们已经是好友啦！"
 messages=client.get(f"/api/direct-conversations/{conversation_id}/messages").json
 assert messages[0]["text"]=="你好，我们已经是好友啦！"
 notices=client.get("/api/notifications").json["notifications"]
 assert any(item["type"]=="direct_message" for item in notices)

def test_reject_request_and_delete_friend_revokes_chat(client):
 assert login_as(client,"lin").status_code==200
 request_id=client.post("/api/friend-requests",json={"receiver_id":2}).json["request"]["id"]
 client.post("/api/auth/logout"); login_as(client,"chen")
 assert client.post(f"/api/friend-requests/{request_id}/reject").status_code==200
 assert client.get("/api/friends").json==[]
 client.post("/api/auth/logout"); login_as(client,"lin")
 second=client.post("/api/friend-requests",json={"receiver_id":2}).json["request"]["id"]
 client.post("/api/auth/logout"); login_as(client,"chen")
 conversation_id=client.post(f"/api/friend-requests/{second}/accept").json["friendship"]["conversation_id"]
 assert client.delete("/api/friends/1").status_code==200
 assert client.get(f"/api/direct-conversations/{conversation_id}/messages").status_code==403

def test_friend_features_require_login(client):
 assert client.get("/api/users/search?q=lin").status_code==401
 assert client.get("/api/friends").status_code==401
 assert client.get("/api/direct-conversations").status_code==401

def test_extended_profile_roundtrip_and_clear(client):
 assert login_as(client,"lin").status_code==200
 values={"school":"中央民族大学","college":"信息工程学院","major":"软件工程","grade":"2024级","gender":"不公开","bio":"一起自习吧","interests":"自习，摄影、自习"}
 updated=client.patch("/api/users/me",data=values)
 assert updated.status_code==200
 assert updated.json["user"]["interests"]==["自习","摄影"]
 assert updated.json["user"]["profile_fields_supported"] is True
 client.post("/api/auth/logout"); login_as(client,"lin")
 saved=client.get("/api/auth/me").json["user"]
 for key in ("school","college","major","grade","gender","bio"): assert saved[key]==values[key]
 cleared=client.patch("/api/users/me",json={"bio":"","interests":[]})
 assert cleared.status_code==200 and cleared.json["user"]["bio"]=="" and cleared.json["user"]["interests"]==[]

@pytest.mark.parametrize("bad",[
 {"nickname":" "},{"bio":"字"*201},{"gender":"未知值"},
 {"interests":[str(i) for i in range(11)]},{"interests":"字"*21},
])
def test_extended_profile_validation_is_atomic(client,bad):
 login_as(client,"lin")
 result=client.patch("/api/users/me",json={"school":"不应保存",**bad})
 assert result.status_code==400
 assert client.get("/api/auth/me").json["user"]["school"]!="不应保存"

def test_private_profile_fields_never_leak_from_matches(client):
 login_as(client,"lin")
 client.patch("/api/users/me",json={"bio":"私人简介","school":"中央民族大学","gender":"不公开"})
 rows=client.get("/api/matches?user_id=2").json
 assert rows
 for row in rows:
  assert {"password_hash","avatar_filename","bio","school","college","grade","gender"}.isdisjoint(row)

def test_profile_interests_feed_matching(client):
 login_as(client,"lin"); client.patch("/api/users/me",json={"interests":["羽毛球"]})
 client.post("/api/auth/logout"); login_as(client,"chen"); client.patch("/api/users/me",json={"interests":"羽毛球"})
 candidate=next(row for row in client.get("/api/matches?user_id=2").json if row["id"]==1)
 assert candidate["interest_score"]==1.0 and candidate["common_interests"]==["羽毛球"]
