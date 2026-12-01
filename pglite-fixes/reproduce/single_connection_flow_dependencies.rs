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
) -> anyhow::Result<(Uuid, Transaction<'static, Postgres>)> {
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
    .bind(PATH)
    .bind(&authed.username)
    .execute(&mut *tx)
    .await?;

    let version = sqlx::query_scalar::<_, i64>(
        "INSERT INTO flow_version (workspace_id, path, value, created_by)
         VALUES ($1, $2, '{\"modules\": []}', $3) RETURNING id",
    )
    .bind(WORKSPACE)
    .bind(PATH)
    .bind(&authed.username)
    .fetch_one(&mut *tx)
    .await?;
    let args = HashMap::new();
    let (job_id, tx) = push(
        db,
        PushIsolationLevel::Transaction(tx),
        WORKSPACE,
        JobPayload::FlowDependencies {
            path: PATH.into(),
            version,
            dedicated_worker: None,
            // The release's dependency concurrency limit is private-feature gated.
            // Use public, non-default settings to exercise the same write path in OSS.
            debouncing_settings: DebouncingSettings {
                debounce_key: Some(DEBOUNCE_KEY.into()),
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
async fn flow_dependencies_use_the_held_connection(db: Pool<Postgres>) -> anyhow::Result<()> {
    let one = PgPoolOptions::new()
        .max_connections(1)
        .acquire_timeout(Duration::from_secs(3))
        .connect_with((*db.connect_options()).clone())
        .await?;

    let (rolled_back_job, mut tx) = deploy_child(&one).await?;
    let (handle, settings_hash) = sqlx::query_as::<_, (i64, i64)>(
        "SELECT q.runnable_settings_handle, rs.debouncing_settings
         FROM v2_job_queue q
         JOIN runnable_settings rs ON rs.hash = q.runnable_settings_handle
         WHERE q.id = $1",
    )
    .bind(rolled_back_job)
    .fetch_one(&mut *tx)
    .await?;
    tx.rollback().await?;

    assert!(
        !sqlx::query_scalar::<_, bool>(
            "SELECT EXISTS (SELECT 1 FROM v2_job WHERE id = $1)
             OR EXISTS (SELECT 1 FROM runnable_settings WHERE hash = $2)
             OR EXISTS (SELECT 1 FROM debouncing_settings WHERE hash = $3)
             OR EXISTS (SELECT 1 FROM flow WHERE workspace_id = $4 AND path = $5)",
        )
        .bind(rolled_back_job)
        .bind(handle)
        .bind(settings_hash)
        .bind(WORKSPACE)
        .bind(PATH)
        .fetch_one(&one)
        .await?
    );

    assert!(prefetch_cached_from_handle(Some(handle), &one).await.is_err());

    let (job, tx) = deploy_child(&one).await?;
    tx.commit().await?;

    let (kind, tag, path, committed_handle, committed_hash, key) =
        sqlx::query_as::<_, (String, String, String, i64, i64, String)>(
            "SELECT j.kind::text, q.tag, j.runnable_path, q.runnable_settings_handle,
                    rs.debouncing_settings, s.debounce_key
             FROM v2_job j
             JOIN v2_job_queue q ON q.id = j.id
             JOIN runnable_settings rs ON rs.hash = q.runnable_settings_handle
             JOIN debouncing_settings s ON s.hash = rs.debouncing_settings
             WHERE j.id = $1",
        )
        .bind(job)
        .fetch_one(&one)
        .await?;
    assert_eq!(kind, "flowdependencies");
    assert_eq!(tag, "dependency");
    assert_eq!(path, PATH);
    assert_eq!(committed_handle, handle);
    assert_eq!(committed_hash, settings_hash);
    assert_eq!(key, DEBOUNCE_KEY);

    // Read through the same handle lookup that the worker uses, after commit.
    let (debouncing, _) = prefetch_cached_from_handle(Some(handle), &one).await?;
    assert_eq!(debouncing.debounce_key.as_deref(), Some(DEBOUNCE_KEY));

    Ok(())
}
