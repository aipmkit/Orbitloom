mod activity;
mod assistant;
mod books;
mod diary;
use axum::{extract::State, http::StatusCode, routing::get, Json, Router};
use chrono::{Days, Local, Months, NaiveDate};
use rusqlite::{params, Connection, OptionalExtension};
use serde_json::{json, Value as V};
use std::{
    env, fs,
    path::PathBuf,
    sync::{Arc, Mutex},
};
type Db = Arc<Mutex<Connection>>;
type Res<T> = Result<T, Box<dyn std::error::Error>>;
fn now() -> String {
    Local::now().format("%Y-%m-%d %H:%M:%S").to_string()
}
fn txt<'a>(v: &'a V, k: &str) -> &'a str {
    v[k].as_str().unwrap_or("")
}
fn read(c: &Connection, id: &str) -> Res<V> {
    let s: String = c.query_row("select data from items where id=?", [id], |r| r.get(0))?;
    Ok(serde_json::from_str(&s)?)
}
fn put(c: &Connection, v: &mut V) -> Res<()> {
    v["version"] = json!(v["version"].as_u64().unwrap_or(0) + 1);
    c.execute(
        "insert into items(id,data) values(?1,?2) on conflict(id) do update set data=excluded.data",
        params![txt(v, "id"), v.to_string()],
    )?;
    Ok(())
}
fn init(c: &mut Connection) -> Res<()> {
    c.execute_batch("PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL; CREATE TABLE IF NOT EXISTS items(id TEXT PRIMARY KEY,data TEXT NOT NULL);CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY,event TEXT UNIQUE,ts TEXT,request TEXT,result TEXT);CREATE TABLE IF NOT EXISTS calendar(key TEXT PRIMARY KEY,data TEXT);")?;
    if c.query_row("select count(*) from calendar", [], |r| r.get::<_, i64>(0))? == 0 {
        c.execute("insert into calendar values('settings','{}')", [])?;
    }
    Ok(())
}
fn validate(c: &Connection, v: &V) -> Res<()> {
    if txt(v, "title").trim().is_empty() || txt(v, "id").is_empty() {
        return Err("请填写名称和编号".into());
    }
    if !matches!(txt(v, "kind"), "task" | "project" | "req" | "clip") {
        return Err("无效类型".into());
    }
    if v["kind"] != "task" {
        return Ok(());
    }
    if !matches!(txt(v, "area"), "work" | "life" | "shop") {
        return Err("请选择分类".into());
    }
    if v["area"] == "shop" {
        if !matches!(txt(v, "recipient"), "" | "个人" | "对象" | "家人" | "宠物") {
            return Err("购物分类无效".into());
        }
        if v["status"] == "done" && v["cents"].as_u64().unwrap_or(u64::MAX) > 99999999999 {
            return Err("请填写有效的实付金额".into());
        }
    }
    let parent = txt(v, "parent");
    if !parent.is_empty() {
        let p = read(c, parent)?;
        if p["deleted"] == true
            || !(p["kind"] == "req" && v["area"] == "work" && v["module"] == "W1"
                || p["kind"] == "project" && v["area"] == "life")
        {
            return Err("所属项目已变化".into());
        }
    } else if v["area"] == "work" && v["module"] == "W1" {
        return Err("请先选择需求".into());
    }
    if v["area"] == "work"
        && (!matches!(txt(v, "module"), "W1" | "W2" | "W3")
            || v["group"].as_u64().unwrap_or(10) >= if v["module"] == "W3" { 2 } else { 4 })
    {
        return Err("工作分组无效".into());
    }
    if !txt(v, "date").is_empty() {
        txt(v, "date").parse::<NaiveDate>()?;
    }
    if !txt(v, "repeat").is_empty() && txt(v, "date").is_empty() {
        return Err("重复任务需要日期".into());
    }
    for s in v["slots"].as_array().ok_or("缺少时段列表")? {
        let (a, b) = (txt(s, "startTime"), txt(s, "endTime"));
        if txt(v, "date").is_empty()
            || a >= b
            || chrono::NaiveTime::parse_from_str(a, "%H:%M").is_err()
            || b != "24:00" && chrono::NaiveTime::parse_from_str(b, "%H:%M").is_err()
        {
            return Err("请填写日期和有效的起止时间".into());
        }
    }
    Ok(())
}
fn change(c: &mut Connection, u: V) -> Res<V> {
    let event = txt(&u, "eventId");
    if event.is_empty() {
        return Err("需要唯一事件编号".into());
    }
    let tx = c.transaction()?;
    if let Some((req, s)) = tx
        .query_row(
            "select request,result from events where event=?",
            [event],
            |r| Ok((r.get::<_, String>(0)?, r.get::<_, String>(1)?)),
        )
        .optional()?
    {
        if req != u.to_string() {
            return Err("事件编号冲突".into());
        }
        return Ok(serde_json::from_str(&s)?);
    }
    let id = txt(&u, "id");
    let action = txt(&u, "action");
    let ts = now();
    let mut v = if action == "create" {
        if tx.prepare("select 1 from items where id=?")?.exists([id])? {
            return Err("编号已存在".into());
        }
        json!({"id":id,"kind":u["item"]["kind"],"created":ts,"status":"todo","slots":[],"version":0})
    } else {
        let old = read(&tx, id)?;
        if old["version"] != u["version"] {
            return Err("任务已更新，请刷新后重试".into());
        }
        old
    };
    if v["deleted"] == true && action != "restore" {
        return Err("请先恢复任务".into());
    }
    if matches!(action, "start" | "complete" | "undo" | "reset") && v["kind"] != "task" {
        return Err("请选择任务".into());
    }
    match action {
        "report" => {
            if txt(&u, "message").trim().is_empty() || v["kind"] == "clip" {
                return Err("需要任务进展".into());
            }
            v["feedback"] = u["message"].clone();
        }
        "create" | "edit" => {
            if v["kind"] == "task"
                && v["area"] == "shop"
                && u["item"].get("area").is_some()
                && u["item"]["area"] != "shop"
            {
                return Err("购物事项不能移入工作或生活，请在购物清单中调整购买对象".into());
            }
            if action == "create" && u["source"] == "Obsidian" && u["item"]["calendarOnly"] == true
            {
                v["calendarOnly"] = json!(true);
            }
            for k in [
                "title",
                "area",
                "module",
                "group",
                "date",
                "slots",
                "due",
                "parent",
                "notes",
                "repeat",
                "month",
                "phase",
                "number",
                "pinned",
                "order",
                "priority",
                "recipient",
                "cents",
                "goal",
                "subcategory",
                "estimate",
            ] {
                if let Some(x) = u["item"].get(k) {
                    v[k] = x.clone()
                }
            }
            if v["kind"] == "task"
                && action == "create"
                && u["source"] != "Obsidian"
                && v["area"] != "shop"
                && txt(&v, "parent").is_empty()
            {
                let t = txt(&v, "title").trim();
                let business = [
                    "买家",
                    "买方",
                    "买点分析",
                    "买单率",
                    "购买率",
                    "购买流程",
                    "购买转化",
                    "下单流程",
                    "下单转化",
                    "购买意愿",
                    "购买按钮",
                ]
                .iter()
                .any(|s| t.contains(s));
                let shopping = !business
                    && [
                        "买",
                        "购买",
                        "购物：",
                        "购物清单：",
                        "采购：",
                        "给对象买",
                        "给伴侣买",
                        "给家人买",
                        "给宠物买",
                    ]
                    .iter()
                    .any(|s| t.starts_with(s));
                if shopping {
                    let who = if t.contains("宠物") || t.contains("猫") || t.contains("狗") {
                        "宠物"
                    } else if t.contains("对象") || t.contains("伴侣") {
                        "对象"
                    } else if t.contains("家人") || t.contains("爸") || t.contains("妈") {
                        "家人"
                    } else {
                        "个人"
                    };
                    v["area"] = json!("shop");
                    v["recipient"] = json!(who);
                }
            }
            if v["kind"] == "task" && v["area"] == "shop" && txt(&v, "recipient").is_empty() {
                v["recipient"] = json!("个人")
            }
            if u["item"].get("date").is_some() && v["date"] != v["autoDate"] {
                v["autoDate"] = V::Null
            }
            validate(&tx, &v)?;
        }
        "delete" => v["deleted"] = json!(true),
        "restore" => v["deleted"] = json!(false),
        "start" => {
            if v["status"] == "done" {
                return Err("请先撤销完成".into());
            }
            if v["status"] != "doing" {
                v["started"] = json!(ts)
            }
            if txt(&v, "date").is_empty() {
                v["date"] = json!(&ts[..10]);
                v["autoDate"] = v["date"].clone();
            }
            v["status"] = json!("doing")
        }
        "complete" => {
            if v["status"] != "done" {
                v["done"] = json!(ts);
                v["status"] = json!("done");
                if v["area"] == "shop" {
                    books::checkout(&mut v, &u["item"]);
                    v["cents"] = u["item"]["cents"].clone();
                    validate(&tx, &v)?;
                }
                if !txt(&v, "repeat").is_empty() {
                    let mut d = txt(&v, "date").parse::<NaiveDate>()?;
                    loop {
                        d = match txt(&v, "repeat") {
                            "每月" => d.checked_add_months(Months::new(1)),
                            "每周" => d.checked_add_days(Days::new(7)),
                            _ => d.checked_add_days(Days::new(1)),
                        }
                        .ok_or("日期超限")?;
                        if d > Local::now().date_naive() {
                            break;
                        }
                    }
                    let mut n = v.clone();
                    n["date"] = json!(d.to_string());
                    n["status"] = json!("todo");
                    n["done"] = json!("");
                    n["cents"] = V::Null;
                    n["autoDate"] = V::Null;
                    n["started"] = json!("");
                    n["version"] = json!(0);
                    n["id"] = json!(format!("next-{event}"));
                    if tx
                        .prepare("select 1 from items where id=?")?
                        .exists([txt(&n, "id")])?
                    {
                        return Err("重复任务编号冲突".into());
                    }
                    n["created"] = json!(ts);
                    if let Some(s) = txt(&v, "due").get(10..) {
                        n["due"] = json!(format!("{d}{s}"))
                    }
                    v["next"] = n["id"].clone();
                    put(&tx, &mut n)?;
                }
            }
        }
        "undo" | "reset" => {
            if !txt(&v, "next").is_empty() {
                let n = read(&tx, txt(&v, "next"))?;
                if n["version"] != 1 {
                    return Err("下期任务已变更，请先核对".into());
                }
                tx.execute("delete from items where id=?", [txt(&v, "next")])?;
                v["next"] = V::Null;
            }
            v["done"] = json!("");
            v["cents"] = V::Null;
            if action == "reset" {
                if v["autoDate"].is_string()
                    && v["autoDate"] == v["date"]
                    && v["slots"].as_array().is_some_and(Vec::is_empty)
                {
                    v["date"] = json!("");
                }
                v["autoDate"] = V::Null;
                v["started"] = json!("")
            }
            v["status"] = json!(if txt(&v, "started").is_empty() {
                "todo"
            } else {
                "doing"
            })
        }
        _ => return Err("不支持的操作".into()),
    }
    if v["legacy"] == true && matches!(action, "start" | "edit" | "complete" | "undo" | "reset") {
        v["legacy"] = json!(false)
    }
    if action == "edit" && v["area"] == "shop" && v["status"] == "done" {
        let before = read(&tx, id)?;
        if before["cents"] != v["cents"] || before["title"] != v["title"] {
            tx.execute(
                "UPDATE purchases SET state='review' WHERE id=? AND state IN ('checking','booked')",
                [id],
            )?;
        }
    }
    books::queue(&tx, &v, action)?;
    put(&tx, &mut v)?;
    let reply = json!({"id":id,"version":v["version"],"status":v["status"],"startedAt":v["started"],"completedAt":v["done"]});
    tx.execute(
        "insert into events(event,ts,request,result) values(?,?,?,?)",
        params![event, ts, u.to_string(), reply.to_string()],
    )?;
    tx.commit()?;
    Ok(reply)
}
type Reply = Result<Json<V>, (StatusCode, Json<V>)>;
fn err(e: impl ToString) -> (StatusCode, Json<V>) {
    (StatusCode::CONFLICT, Json(json!({"error":e.to_string()})))
}
fn rev(c: &Connection) -> rusqlite::Result<i64> {
    c.query_row("select coalesce(max(seq),0) from events", [], |r| r.get(0))
}
async fn list(State(db): State<Db>) -> Reply {
    let c = db.lock().unwrap();
    let mut s = c
        .prepare("select data from items order by rowid desc")
        .map_err(err)?;
    let mut items = vec![];
    for x in s.query_map([], |r| r.get::<_, String>(0)).map_err(err)? {
        let mut v: V = serde_json::from_str(&x.map_err(err)?).map_err(err)?;
        if let Some(o) = v.as_object_mut() {
            if let Some(orig) = o.remove("original") {
                for k in [
                    "goal",
                    "subcategory",
                    "estimate",
                    "priority",
                    "kind",
                    "code",
                    "actual",
                    "logs",
                ] {
                    if k == "kind" {
                        o.insert("calendarKind".into(), orig[k].clone());
                    } else {
                        o.entry(k).or_insert(orig[k].clone());
                    }
                }
            }
        }
        items.push(v)
    }
    Ok(Json(json!({"rev":rev(&c).map_err(err)?,"items":items})))
}
async fn write(State(db): State<Db>, Json(u): Json<V>) -> Reply {
    let mut c = db.lock().unwrap();
    let purchased = u["action"] == "complete";
    let result = change(&mut c, u).map_err(err)?;
    if purchased {
        books::wake()
    }
    if let Some(dir) = c.path().and_then(|s| std::path::Path::new(s).parent()) {
        if let Err(e) = activity::export(&c, dir) {
            eprintln!("任务一览导出失败 {e}")
        }
    }
    Ok(Json(result))
}
#[tokio::main]
async fn main() -> Res<()> {
    let addr = format!("127.0.0.1:{}", env::var("PORT").unwrap_or("18862".into()));
    let socket = tokio::net::TcpListener::bind(&addr).await?;
    let path = PathBuf::from(env::var("ZH_DB").unwrap_or("data/zhixu.db".into()));
    fs::create_dir_all(path.parent().unwrap())?;
    let mut db = Connection::open(&path)?;
    init(&mut db)?;
    books::init(&db)?;
    activity::export(&db, path.parent().unwrap())?;
    let bak = path.with_extension("backup");
    db.backup(rusqlite::DatabaseName::Main, &bak, None)?;
    let db = Arc::new(Mutex::new(db));
    books::start(db.clone(), path.clone());
    let daily = db.clone();
    let dir = path.parent().unwrap().to_owned();
    std::thread::spawn(move || loop {
        let target = dir.join(format!("{}.sqlite", Local::now().date_naive()));
        if !target.exists() {
            let tmp = target.with_extension("tmp");
            if daily
                .lock()
                .unwrap()
                .backup(rusqlite::DatabaseName::Main, &tmp, None)
                .is_ok()
            {
                let _ = fs::rename(tmp, target);
            }
        }
        std::thread::sleep(std::time::Duration::from_secs(900))
    });
    let poll = db.clone();
    let events = db.clone();
    let app=Router::new().route("/api/books",get(books::status)).route("/api/preferences",get(diary::prefs).post(diary::save)).route("/api/diary",axum::routing::post(diary::sync).get(diary::status)).route("/api/chat",axum::routing::post(assistant::chat)).route("/api/activity",get(move||async move{activity::history(&events.lock().unwrap()).map(Json).map_err(err)})).route("/api/items",get(list).post(write)).route("/api/rev",get(move||async move{Json(rev(&poll.lock().unwrap()).unwrap())}))
.fallback(get(|uri:axum::http::Uri|async move{
let (typ,bytes):(&str,&[u8])=match uri.path(){
"/app.js"=>("text/javascript",include_bytes!("../dist/app.js")),
"/app.css"=>("text/css",include_bytes!("../dist/app.css")),
_=>("text/html",include_bytes!("../dist/index.html"))};
([("Content-Type",typ),("Cache-Control","no-store"),("Content-Security-Policy","default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; frame-src http://127.0.0.1:18724")],bytes)
})).layer(axum::middleware::from_fn(move|req:axum::extract::Request,next:axum::middleware::Next|{let host=addr.clone();async move{
let h=req.headers();if h.get("host").and_then(|x|x.to_str().ok())!=Some(host.as_str())||h.get("origin").is_some_and(|x|x!=format!("http://{host}").as_str()){return Err(StatusCode::FORBIDDEN)}
let mut r=next.run(req).await;r.headers_mut().insert("cache-control","no-store".parse().unwrap());Ok(r)
}})).with_state(db);
    diary::start_clock();
    axum::serve(socket, app).await?;
    Ok(())
}
