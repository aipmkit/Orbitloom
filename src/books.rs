use super::*;
static WAKE: tokio::sync::Notify = tokio::sync::Notify::const_new();
pub fn wake() {
    WAKE.notify_one()
}
pub fn init(c: &Connection) -> Res<()> {
    c.execute_batch("CREATE TABLE IF NOT EXISTS purchases(id TEXT PRIMARY KEY,state TEXT NOT NULL,receipt TEXT NOT NULL DEFAULT '')")?;
    Ok(())
}
pub fn checkout(v: &mut V, input: &V) {
    let name = txt(v, "title");
    let auto = if v["recipient"] == "宠物"
        || ["猫粮", "猫砂", "狗粮", "宠物"]
            .iter()
            .any(|s| name.contains(s))
    {
        "宠物"
    } else if ["面包", "零食", "巧克力", "奶茶", "咖啡"]
        .iter()
        .any(|k| name.contains(k))
    {
        "零食"
    } else if name.contains("水果") {
        "水果"
    } else {
        "日用品"
    };
    let cat = match txt(input, "bookCategory") {
        "" => auto,
        s => s,
    }
    .to_owned();
    v["bookCategory"] = json!(cat);
    v["bookAccount"] = json!(match txt(input, "bookAccount") {
        "" => "现金",
        s => s,
    });
}
pub fn queue(tx: &Connection, v: &V, action: &str) -> Res<()> {
    if v["area"] != "shop" {
        return Ok(());
    }
    let id = txt(v, "id");
    if action == "complete" {
        if env::var_os("ORBITLOOM_BOOKS").is_none()
            || env::var_os("ZH_DB").is_some()
            || env::var("PORT").unwrap_or("18862".into()) != "18862"
        {
            return Ok(());
        }
        tx.execute("INSERT INTO purchases(id,state) VALUES(?1,'pending') ON CONFLICT(id) DO UPDATE SET state='pending' WHERE state IN ('cancelled','free')",[id])?;
    } else if matches!(action, "undo" | "delete" | "reset") {
        tx.execute("UPDATE purchases SET state=CASE WHEN state IN ('pending','free') THEN 'cancelled' ELSE 'review' END WHERE id=?",[id])?;
    }
    Ok(())
}
pub fn start(db: Db, path: PathBuf) {
    if env::var_os("ORBITLOOM_BOOKS").is_none()
        || env::var_os("ZH_DB").is_some()
        || env::var("PORT").unwrap_or("18862".into()) != "18862"
    {
        return;
    }
    tokio::spawn(async move {
        loop {
            let count: i64 = db
                .lock()
                .unwrap()
                .query_row(
                    "SELECT count(*) FROM purchases WHERE state in ('pending','checking')",
                    [],
                    |r| r.get(0),
                )
                .unwrap_or(0);
            if count > 0 {
                let mut cmd = tokio::process::Command::new("/usr/bin/python3");
                cmd.args(["-I", "-c", include_str!("books.py")])
                    .arg(&path)
                    .kill_on_drop(true);
                if !matches!(tokio::time::timeout(std::time::Duration::from_secs(40),cmd.output()).await,Ok(Ok(o)) if o.status.success())
                {
                    eprintln!("账本连接待重试")
                }
            }
            let _ = tokio::time::timeout(std::time::Duration::from_secs(60), WAKE.notified()).await;
        }
    });
}
pub async fn status(State(db): State<Db>) -> Reply {
    let c = db.lock().unwrap();
    let mut s=c.prepare("SELECT p.id,p.state,json_extract(i.data,'$.title') FROM purchases p JOIN items i ON i.id=p.id WHERE p.state!='cancelled' ORDER BY p.rowid DESC").map_err(err)?;
    let list=s.query_map([],|r|Ok(json!({"id":r.get::<_,String>(0)?,"state":r.get::<_,String>(1)?,"title":r.get::<_,String>(2)?}))).map_err(err)?.collect::<rusqlite::Result<Vec<_>>>().map_err(err)?;
    Ok(Json(json!(list)))
}
