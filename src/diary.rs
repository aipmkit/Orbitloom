use super::*;
use axum::http::HeaderMap;
use tokio::process::Command;
static LOCK: tokio::sync::Mutex<()> = tokio::sync::Mutex::const_new(());
fn storage() -> PathBuf {
    let path = PathBuf::from(env::var("ZH_DB").unwrap_or("data/zhixu.db".into()));
    path.parent().unwrap().join("日记同步")
}
pub async fn status() -> Reply {
    let p = storage().join("最近同步.json");
    if !p.is_file() {
        return Ok(Json(json!({})));
    }
    Ok(Json(
        serde_json::from_slice(&fs::read(p).map_err(err)?).map_err(err)?,
    ))
}
pub async fn sync(headers: HeaderMap) -> Reply {
    if !headers.contains_key("x-zhixu-sync") {
        return Err(err("请从秩序页面或命令行同步"));
    }
    let hourly = headers.get("x-zhixu-sync").is_some_and(|v| v == "hourly");
    run(hourly).await
}
fn settings() -> V {
    let path = storage().join("同步设置.json");
    if !path.exists() {
        return json!({"automatic":false,"minutes":60});
    }
    fs::read(path)
        .ok()
        .and_then(|b| serde_json::from_slice(&b).ok())
        .unwrap_or(json!({"automatic":false,"minutes":60}))
}
pub async fn prefs() -> Reply {
    Ok(Json(settings()))
}
pub async fn save(headers: HeaderMap, Json(v): Json<V>) -> Reply {
    if !headers.contains_key("x-zhixu-sync")
        || !v["automatic"].is_boolean()
        || !matches!(v["minutes"].as_i64(), Some(5 | 15 | 30 | 60 | 120 | 240))
    {
        return Err(err("同步设置无效"));
    }
    let _guard = LOCK.lock().await;
    fs::create_dir_all(storage()).map_err(err)?;
    let mut f = tempfile::NamedTempFile::new_in(storage()).map_err(err)?;
    serde_json::to_writer(&mut f, &v).map_err(err)?;
    f.as_file().sync_all().map_err(err)?;
    f.persist(storage().join("同步设置.json")).map_err(err)?;
    Ok(Json(v))
}
pub fn start_clock() {
    if env::var_os("ORBITLOOM_DIARY").is_none()
        || env::var_os("ZH_DB").is_some()
        || env::var("PORT").unwrap_or("18862".into()) != "18862"
    {
        return;
    }
    tokio::spawn(async {
        loop {
            let delay = 60 - Local::now().timestamp().rem_euclid(60);
            tokio::time::sleep(std::time::Duration::from_secs(delay as u64)).await;
            if let Err((_, Json(e))) = run(true).await {
                eprintln!("同步失败 {}", e)
            }
        }
    });
}
async fn run(hourly: bool) -> Reply {
    let _guard = LOCK.lock().await;
    if hourly {
        let prefs = settings();
        let Json(mut last) = status().await?;
        if prefs["automatic"] != true {
            last["paused"] = json!(true);
            return Ok(Json(last));
        }
        let period = prefs["minutes"].as_i64().unwrap_or(60).max(1) * 60;
        let slot = |ts: i64| (ts + 28800).div_euclid(period);
        if let Ok(at) =
            chrono::NaiveDateTime::parse_from_str(txt(&last, "time"), "%Y-%m-%d %H:%M:%S")
        {
            if slot(at.and_utc().timestamp() - 28800) == slot(Local::now().timestamp()) {
                return Ok(Json(last));
            }
        }
    }
    let port = env::var("PORT").unwrap_or("18862".into());
    let live = port == "18862" && env::var_os("ZH_DB").is_none();
    let mut cmd = Command::new("/usr/bin/python3");
    cmd.args(["-I", "-c", include_str!("diary_sync.py"), &port])
        .arg(storage());
    if live {
        let root = PathBuf::from(
            env::var_os("ORBITLOOM_DIARY")
                .ok_or_else(|| err("请先设置 ORBITLOOM_DIARY 日记目录"))?,
        );
        if !root.is_absolute() || !root.is_dir() {
            return Err(err("日记目录须为已存在的绝对路径"));
        }
        cmd.arg(&root).arg(root.join("台账.md"));
    } else {
        let test = storage().join("测试日记");
        cmd.arg(&test).arg(test.join("台账.md"));
    }
    let output = tokio::time::timeout(
        std::time::Duration::from_secs(42),
        cmd.kill_on_drop(true).output(),
    )
    .await
    .map_err(|_| err("同步超时，请重试"))?
    .map_err(err)?;
    if !output.status.success() {
        let reason = String::from_utf8_lossy(&output.stderr);
        eprintln!("日记同步 {}", reason.lines().last().unwrap_or("失败"));
        return Err(err("同步未完成，请检查日记路径、文件权限或版本变化后重试"));
    }
    Ok(Json(serde_json::from_slice(&output.stdout).map_err(err)?))
}
