from __future__ import annotations

import gzip
import logging
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from backup_sync_utility.config import DatabaseConfig

log = logging.getLogger("backup_sync_utility.backup")

MAX_RETRIES = 3


def dump_database(
    db_config: DatabaseConfig,
    db_name: str,
    output_dir: Path,
    compress: bool = True,
    dry_run: bool = False,
) -> Path:
    timestamp = datetime.now(tz=timezone.utc).strftime("%Y%m%d_%H%M%S")
    extension = ".sql.gz" if compress else ".sql"
    filename = f"{db_name}_{timestamp}{extension}"
    output_path = output_dir / filename

    if dry_run:
        log.info("[DRY-RUN] Would dump database '%s' to %s", db_name, output_path)
        return output_path

    defaults_content = (
        f"[client]\n"
        f"host={db_config.host}\n"
        f"port={db_config.port}\n"
        f"user={db_config.user}\n"
        f"password={db_config.password}\n"
    )

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".cnf", delete=True,
            ) as defaults_file:
                defaults_file.write(defaults_content)
                defaults_file.flush()

                cmd = [
                    "mysqldump",
                    f"--defaults-extra-file={defaults_file.name}",
                    "--single-transaction",
                    "--routines",
                    "--triggers",
                    "--events",
                    db_name,
                ]

                log.debug("Running: mysqldump --defaults-extra-file=*** ... %s", db_name)
                result = subprocess.run(
                    cmd, capture_output=True, check=True, timeout=600,
                )

            output_dir.mkdir(parents=True, exist_ok=True)

            if compress:
                with gzip.open(output_path, "wb") as gz:
                    gz.write(result.stdout)
            else:
                output_path.write_bytes(result.stdout)

            log.info("Dumped database '%s' to %s", db_name, output_path)
            return output_path

        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as exc:
            log.warning(
                "Dump attempt %d/%d for '%s' failed: %s",
                attempt, MAX_RETRIES, db_name, exc,
            )
            if isinstance(exc, subprocess.CalledProcessError) and exc.stderr:
                log.warning("mysqldump stderr: %s", exc.stderr.decode(errors="replace").strip())
            if attempt < MAX_RETRIES:
                delay = 2 ** attempt
                log.info("Retrying in %ds...", delay)
                time.sleep(delay)
            else:
                raise RuntimeError(
                    f"Failed to dump database '{db_name}' after {MAX_RETRIES} attempts"
                ) from exc

    raise AssertionError("unreachable")
