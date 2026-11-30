# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["prefect==3.9.5", "readlint==0.6.0"]
# ///
"""One operator-approved article review through a local Prefect flow."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import recovery

from readlint import ReadlintError


class RetryRead(Exception):
    """A transport outcome that may retry the saved instruction."""


class StopReview(Exception):
    """A terminal or invalid instruction; never retry automatically."""


def configure(folder: Path) -> None:
    """Use a private local runtime, independent of the operator's Prefect profile."""
    runtime = folder / "prefect"
    runtime.mkdir(mode=0o700, exist_ok=True)
    for name in list(os.environ):
        if name.startswith("PREFECT_"):
            del os.environ[name]
    os.environ["DO_NOT_TRACK"] = "1"
    os.environ.update(
        PREFECT_HOME=str(runtime.resolve()),
        PREFECT_PROFILES_PATH=str(runtime.resolve() / "profiles.toml"),
        PREFECT_SERVER_DATABASE_CONNECTION_URL="sqlite+aiosqlite:///"
        + str(runtime.resolve() / "prefect.db"),
        PREFECT_LOGGING_CONFIG_PATH=str(runtime.resolve() / "logging.yml"),
        PREFECT_LOGGING_LEVEL="INFO",
        PREFECT_SERVER_ALLOW_EPHEMERAL_MODE="true",
        PREFECT_SERVER_ANALYTICS_ENABLED="false",
        PREFECT_TELEMETRY_ENABLE_RESOURCE_METRICS="false",
        PREFECT_CLOUD_ENABLE_ORCHESTRATION_TELEMETRY="false",
        PREFECT_LOGGING_TO_API_ENABLED="false",
        PREFECT_LOGGING_LOG_PRINTS="false",
        PREFECT_RESULTS_PERSIST_BY_DEFAULT="false",
        PREFECT_TASKS_DEFAULT_PERSIST_RESULT="false",
        PREFECT_PLUGINS_ENABLED="false",
    )


def run_review(folder: Path, *, retry_unknown: bool, polls: int) -> int:
    # Import only after configuring the local runtime. No article, key, ID or
    # path is passed as a Prefect parameter, returned as a result or logged.
    from prefect import flow, task
    from prefect.cache_policies import NO_CACHE
    from prefect.context import TaskRunContext

    def may_retry(task, task_run, state) -> bool:
        return isinstance(state.result(raise_on_failure=False), RetryRead)

    @task(
        name="recover-saved-review",
        task_run_name="recover-saved-review",
        retries=2,
        retry_delay_seconds=2,
        retry_condition_fn=may_retry,
        cache_policy=NO_CACHE,
        persist_result=False,
        log_prints=False,
    )
    def read_saved_review() -> int:
        context = TaskRunContext.get()
        attempt = context.task_run.run_count if context else 1
        try:
            # Within this invocation, retries reuse its original authorization.
            # Across invocations an unknown outcome still requires opt-in.
            status = recovery.resume(
                folder, retry_unknown=retry_unknown or attempt > 1, polls=polls
            )
        except ReadlintError as error:
            if error.code in {"network_error", "invalid_response"}:
                raise RetryRead(
                    "Transport interrupted; recover the saved review."
                ) from None
            raise StopReview(
                f"{error.code}: Service refused the request; keep private state."
            ) from None
        except recovery.SafeStateError as error:
            raise StopReview(str(error)) from None
        except (OSError, ValueError, KeyError, TypeError):
            raise StopReview("Invalid or expired state; reconcile privately.") from None
        if status == 1:
            raise StopReview("Evaluation failed; no resubmission.")
        return status

    @flow(
        name="article-review",
        flow_run_name="article-review",
        retries=0,
        persist_result=False,
        log_prints=False,
    )
    def article_review() -> int:
        return read_saved_review()

    return article_review()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    new = commands.add_parser(
        "prepare", help="Save the exact instruction without sending"
    )
    new.add_argument("folder", type=Path)
    new.add_argument("article", type=Path)
    new.add_argument("--title")
    new.add_argument("--description", default="")
    again = commands.add_parser("resume", help="Run one saved instruction locally")
    again.add_argument("folder", type=Path)
    again.add_argument("--retry-unknown", action="store_true")
    again.add_argument("--polls", type=int, choices=range(1, 11), default=5)
    args = parser.parse_args()
    previous_umask = os.umask(0o077)
    try:
        if args.command == "prepare":
            recovery.prepare(args.folder, args.article, args.title, args.description)
            print("Prepared privately. Inspect state.json before authorizing resume.")
            return 0
        # Validate the state directory before starting a local server in it.
        import stat

        info = args.folder.lstat()
        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != 0o700
        ):
            raise StopReview("Use your own real mode-0700 state directory.")
        if not os.environ.get("READLINT_API_KEY"):
            raise StopReview("Set READLINT_API_KEY through your secret manager.")
        configure(args.folder)
        from prefect.settings import get_current_settings

        settings = get_current_settings()
        if settings.api.url or settings.api.key:
            raise StopReview(
                "Remote Prefect configuration found; use a directory without project settings."
            )
        return run_review(
            args.folder, retry_unknown=args.retry_unknown, polls=args.polls
        )
    except (StopReview, RetryRead, recovery.SafeStateError) as error:
        print(f"Stopped: {error}", file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError):
        print(
            "Stopped. Keep private state and reconcile before another instruction.",
            file=sys.stderr,
        )
        return 1
    finally:
        os.umask(previous_umask)


if __name__ == "__main__":
    raise SystemExit(main())
