use std::{collections::HashMap, time::Duration};

use sqlx::{postgres::PgPoolOptions, Pool, Postgres, Transaction};
use uuid::Uuid;
use windmill_common::{
    db::{Authed, UserDB},
    jobs::JobPayload,
    roles::RoleCapabilities,
    runnable_settings::{prefetch_cached_from_handle, DebouncingSettings},
};
use windmill_queue::{
    jobs::{push, PushIsolationLevel},
    PushArgs,
};

const WORKSPACE: &str = "test-workspace";
const PATH: &str = "u/test-user/single_connection_child";
const DEBOUNCE_KEY: &str = "queue-test:single-connection-flow-dependencies";

async fn deploy_child(
    db: &Pool<Postgres>,
    isolated: bool,
    key: &str,
) -> anyhow::Result<(Uuid, Transaction<'static, Postgres>)> {
    let path = format!("u/test-user/bench_{}", Uuid::new_v4().simple());
    let authed = Authed {
        email: "test@windmill.dev".into(),
        username: "test-user".into(),
        is_admin: true,
        is_operator: false,
        groups: vec![],
        folders: vec![],
        scopes: None,
        token_prefix: None,
        mcp_client: None,
        capabilities: Some(RoleCapabilities::FULL),
    };
    let mut tx = UserDB::new(db.clone()).begin(&authed).await?;
    sqlx::query(
        "INSERT INTO flow (workspace_id, path, summary, description, edited_by, value)
         VALUES ($1, $2, 'Single connection child', '', $3, '{\"modules\": []}')",
    )
    .bind(WORKSPACE)
    .bind(&path)
    .bind(&authed.username)
    .execute(&mut *tx)
    .await?;

    let version = sqlx::query_scalar::<_, i64>(
        "INSERT INTO flow_version (workspace_id, path, value, created_by)
         VALUES ($1, $2, '{\"modules\": []}', $3) RETURNING id",
    )
    .bind(WORKSPACE)
    .bind(&path)
    .bind(&authed.username)
    .fetch_one(&mut *tx)
    .await?;
    let isolation = if isolated { tx.commit().await?; PushIsolationLevel::Isolated(UserDB::new(db.clone()), authed.clone()) } else { PushIsolationLevel::Transaction(tx) };
    let args = HashMap::new();
    let (job_id, tx) = push(
        db,
        isolation,
        WORKSPACE,
        JobPayload::FlowDependencies {
            path: path.clone(),
            version,
            dedicated_worker: None,
            // The release's dependency concurrency limit is private-feature gated.
            // Use public, non-default settings to exercise the same write path in OSS.
            debouncing_settings: DebouncingSettings {
                debounce_key: Some(key.into()),
                ..Default::default()
            },
        },
        PushArgs::from(&args),
        &authed.username,
        &authed.email,
        format!("u/{}", authed.username),
        None,  // token_prefix
        None,  // audit_end_user
        None,  // scheduled_for
        None,  // schedule_path
        None,  // parent_job
        None,  // root_job
        None,  // flow_innermost_root_job
        None,  // job_id
        false, // is_flow_step
        false, // same_worker
        None,  // pre_run_error
        true,  // visible_to_owner
        None,  // tag
        None,  // custom_timeout
        None,  // flow_step_id
        None,  // priority_override
        Some(&authed),
        false, // running
        None,  // end_user_email
        None,  // trigger
        None,  // suspended_mode
        None,  // scope_ceiling
    )
    .await?;
    Ok((job_id, tx))
}


#[sqlx::test(migrations = "../migrations", fixtures("base"))]
async fn measure_warm_settings(db: Pool<Postgres>) -> anyhow::Result<()> {
    use std::time::Instant;
    let pool = PgPoolOptions::new().max_connections(16).acquire_timeout(Duration::from_secs(8))
        .connect_with((*db.connect_options()).clone()).await?;
    let (_, tx) = deploy_child(&pool, true, DEBOUNCE_KEY).await?;
    tx.commit().await?;
    for (name, width, mixed) in [("serial",1,false),("parallel",8,false),("mixed",8,true)] {
        sqlx::query(&format!("SELECT 'BENCH_START_{name}'")).execute(&pool).await?;
        let started = Instant::now();
        let mut durations = Vec::new();
        for _ in 0..(80/width) {
            let mut tasks = tokio::task::JoinSet::new();
            for i in 0..width {
                let pool = pool.clone();
                tasks.spawn(async move {
                    let now = Instant::now();
                    let (id, tx) = deploy_child(&pool, mixed && i % 2 == 0, DEBOUNCE_KEY).await?;
                    tx.commit().await?;
                    Ok::<_,anyhow::Error>((id, now.elapsed().as_secs_f64()*1000.0))
                });
            }
            while let Some(done) = tasks.join_next().await { durations.push(done??.1); }
        }
        let total = started.elapsed().as_secs_f64();
        sqlx::query(&format!("SELECT 'BENCH_END_{name}'")).execute(&pool).await?;
        durations.sort_by(f64::total_cmp);
        println!("MEASURE {}",serde_json::json!({"scenario":name,"n":durations.len(),"seconds":total,"ops_per_second":durations.len() as f64/total,"median_ms":durations[durations.len()/2],"p95_ms":durations[(durations.len()*95/100).min(durations.len()-1)]}));
    }
    let (id, tx) = deploy_child(&pool, false, "fresh-rollback-key").await?;
    tx.rollback().await?;
    assert!(!sqlx::query_scalar::<_,bool>("SELECT EXISTS(SELECT 1 FROM v2_job WHERE id=$1)").bind(id).fetch_one(&pool).await?);
    let (_,tx)=deploy_child(&pool,false,"fresh-rollback-key").await?;
    tx.commit().await?;
    for isolated_waiter in [false, true] {
    let key=if isolated_waiter {"fresh-held-isolated"} else {"fresh-held-key"};
    let (_,held)=deploy_child(&pool,false,key).await?;
    let other=pool.clone();
    let start=Instant::now();
    let waiter=tokio::spawn(async move { let (_,tx)=deploy_child(&other,isolated_waiter,key).await?; tx.commit().await?; Ok::<_,anyhow::Error>(()) });
    tokio::time::sleep(Duration::from_millis(100)).await;
    let blocked=!waiter.is_finished();
    held.rollback().await?;
    waiter.await??;
    println!("MEASURE {}",serde_json::json!({"scenario":if isolated_waiter {"held_new_hash_isolated"} else {"held_new_hash"},"blocked_at_100ms":blocked,"completion_ms":start.elapsed().as_secs_f64()*1000.0}));
    }
    let bad: i64=sqlx::query_scalar("SELECT count(*) FROM v2_job j JOIN v2_job_queue q ON q.id=j.id WHERE j.workspace_id=$1 AND (q.tag <> 'dependency' OR j.permissioned_as <> 'u/test-user')").bind(WORKSPACE).fetch_one(&pool).await?;
    assert_eq!(bad,0);
    Ok(())
}
