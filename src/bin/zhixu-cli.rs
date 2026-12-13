use chrono::{Local, NaiveDate};
use serde_json::{json, Value as V};
use std::{env, error::Error};
fn s<'a>(x: &'a V, k: &str) -> &'a str {
    x[k].as_str().unwrap_or("")
}
#[tokio::main]
async fn main() -> Result<(), Box<dyn Error>> {
    let a: Vec<String> = env::args().collect();
    let at = |n: usize| a.get(n).map(String::as_str).unwrap_or("");
    let cmd = at(1);
    if cmd == "" || cmd == "--help" {
        println!("zhixu-cli today | day YYYY-MM-DD | tasks [关键词] | get ID | activity | sync | sync-status | write 'JSON'\nwrite 使用 action、eventId、id、version 及 item 或 message。默认来源 Codex，MausBot 设置 ZH_SOURCE=MausBot。");
        return Ok(());
    }
    let port = env::var("ZH_PORT")
        .unwrap_or("18862".into())
        .parse::<u16>()?;
    let url = format!("http://127.0.0.1:{port}/api");
    let c = reqwest::Client::builder()
        .no_proxy()
        .redirect(reqwest::redirect::Policy::none())
        .timeout(std::time::Duration::from_secs(50))
        .build()?;
    let out = if matches!(cmd, "sync" | "sync-hourly" | "sync-status") {
        let endpoint = format!("{url}/diary");
        let req = if cmd != "sync-status" {
            c.post(endpoint).header(
                "x-zhixu-sync",
                if cmd == "sync-hourly" { "hourly" } else { "1" },
            )
        } else {
            c.get(endpoint)
        };
        let r = req.send().await?;
        if !r.status().is_success() {
            return Err(r.text().await?.into());
        }
        r.json::<V>().await?
    } else if cmd == "write" {
        let mut u: V = serde_json::from_str(at(2))?;
        if !u.is_object() || s(&u, "eventId").is_empty() || s(&u, "id").is_empty() {
            return Err("缺少任务编号或事件编号".into());
        }
        u["source"] = json!(if env::var("ZH_SOURCE").as_deref() == Ok("MausBot") {
            "MausBot"
        } else {
            "Codex"
        });
        let r = c.post(format!("{url}/items")).json(&u).send().await?;
        if !r.status().is_success() {
            return Err(r.text().await?.into());
        }
        r.json::<V>().await?
    } else if cmd == "activity" {
        c.get(format!("{url}/activity"))
            .send()
            .await?
            .error_for_status()?
            .json()
            .await?
    } else {
        let d: V = c
            .get(format!("{url}/items"))
            .send()
            .await?
            .error_for_status()?
            .json()
            .await?;
        let day = if cmd == "day" {
            at(2).parse::<NaiveDate>()?
        } else {
            Local::now().date_naive()
        }
        .to_string();
        if !matches!(cmd, "today" | "day" | "tasks" | "get") {
            return Err("请查看 --help".into());
        }
        let items = d["items"].as_array().ok_or("数据异常")?;
        let mut rows = vec![];
        for x in items {
            if x["deleted"] == true
                || x["kind"] == "clip"
                || !s(x, "parent").is_empty()
                    && !items
                        .iter()
                        .any(|p| p["id"] == x["parent"] && p["deleted"] != true)
            {
                continue;
            }
            if cmd == "get" {
                if x["id"] != at(2) {
                    continue;
                }
            } else if cmd == "tasks" {
                if at(2).is_empty() && x["legacy"] == true || !s(x, "title").contains(at(2)) {
                    continue;
                }
            } else if x["kind"] != "task"
                || !(x["date"] == day
                    || s(x, "due").starts_with(&day)
                    || s(x, "done").starts_with(&day)
                    || cmd == "today" && x["status"] == "doing")
            {
                continue;
            }
            let mut row = x.clone();
            if cmd != "get" {
                row.as_object_mut().unwrap().retain(|k, _| {
                    matches!(
                        k.as_str(),
                        "id" | "title"
                            | "version"
                            | "kind"
                            | "status"
                            | "area"
                            | "module"
                            | "parent"
                            | "phase"
                            | "recipient"
                            | "cents"
                            | "number"
                            | "date"
                            | "slots"
                            | "due"
                            | "started"
                            | "done"
                            | "feedback"
                    )
                });
            }
            rows.push(row)
        }
        if cmd == "get" && rows.is_empty() {
            return Err("未找到该任务".into());
        }
        let done = rows.iter().filter(|x| x["status"] == "done").count();
        json!({"date":day,"total":rows.len(),"done":done,"items":rows})
    };
    println!("{}", serde_json::to_string_pretty(&out)?);
    Ok(())
}
