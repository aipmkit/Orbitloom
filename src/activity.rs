use super::*;
pub fn history(c: &Connection) -> Res<Vec<V>> {
    let mut q=c.prepare("select e.seq,e.ts,json_extract(e.request,'$.source'),json_extract(e.request,'$.action'),json_extract(e.request,'$.message'),i.id,json_extract(i.data,'$.title'),json_extract(e.result,'$.status') from events e join items i on i.id=json_extract(e.result,'$.id') where json_extract(i.data,'$.kind')!='clip' and not coalesce(json_extract(i.data,'$.deleted'),0) order by e.seq desc limit 200")?;
    let r=q.query_map([],|r|Ok(json!({"seq":r.get::<_,i64>(0)?,"time":r.get::<_,String>(1)?,"source":r.get::<_,Option<String>>(2)?.unwrap_or_else(||"秩序".into()),"action":r.get::<_,String>(3)?,"message":r.get::<_,Option<String>>(4)?,"id":r.get::<_,String>(5)?,"title":r.get::<_,String>(6)?,"status":r.get::<_,String>(7)?})))?.collect::<Result<Vec<_>,_>>()?;
    Ok(r)
}
pub fn export(c: &Connection, path: &std::path::Path) -> Res<()> {
    let mut s = String::from("# 秩序任务一览\n\n由秩序自动更新。请在网页或 CLI 修改任务。\n\n");
    let mut q=c.prepare("select data from items where not coalesce(json_extract(data,'$.deleted'),0) and json_extract(data,'$.kind')!='clip' order by rowid desc")?;
    let rows = q
        .query_map([], |r| r.get::<_, String>(0))?
        .collect::<Result<Vec<_>, _>>()?
        .iter()
        .map(|r| serde_json::from_str::<V>(r))
        .collect::<Result<Vec<_>, _>>()?;
    for (name, kind) in [
        ("需求", "req"),
        ("生活项目", "project"),
        ("工作", "work"),
        ("生活", "life"),
        ("购物", "shop"),
        ("历史日程", "legacy"),
    ] {
        s += &format!("## {name}\n\n");
        for v in &rows {
            let group = if v["legacy"] == true {
                "legacy"
            } else if v["kind"] == "task" {
                txt(v, "area")
            } else {
                txt(v, "kind")
            };
            if group != kind
                || (!txt(v, "parent").is_empty() && !rows.iter().any(|p| p["id"] == v["parent"]))
            {
                continue;
            }
            let slots = v["slots"]
                .as_array()
                .into_iter()
                .flatten()
                .map(|a| format!("{}–{}", txt(a, "startTime"), txt(a, "endTime")))
                .collect::<Vec<_>>()
                .join(" ");
            let status = match txt(v, "status") {
                "doing" => "进行中",
                "done" => "已完成",
                _ => "待办",
            };
            s += &format!(
                "- [{}] {} {} {}　{} {} {}",
                if v["status"] == "done" { "x" } else { " " },
                txt(v, "date"),
                slots,
                txt(v, "title").replace('\n', " "),
                status,
                txt(v, "phase"),
                txt(v, "recipient")
            );
            for (k, t) in [
                ("due", "截止"),
                ("started", "开始"),
                ("done", "完成"),
                ("feedback", "进展"),
            ] {
                if !txt(v, k).is_empty() {
                    s += &format!("　{t} {}", txt(v, k))
                }
            }
            if let Some(n) = v["cents"].as_u64() {
                s += &format!("　实付 {}.{:02} 元", n / 100, n % 100)
            }
            s += "\n";
        }
        s += "\n";
    }
    let file = path.join("任务一览.md");
    let tmp = path.join("任务一览.md.tmp");
    fs::write(&tmp, s)?;
    fs::rename(tmp, file)?;
    Ok(())
}
