#!/bin/sh
# Release step of every deploy (Railway pre-deploy command), before the new version
# starts: apply the Liquibase changelog as arsis_owner, then make sure the configured
# association and its default catalogues exist. Both are idempotent; any failure
# stops the deploy and the previous version keeps running.
set -eu
cd "$(dirname "$0")/.."
python scripts/liquibase_pg.py update
arsis-provision
