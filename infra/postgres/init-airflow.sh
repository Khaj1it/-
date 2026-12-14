#!/usr/bin/env bash
set -euo pipefail

# The official PostgreSQL image creates support via POSTGRES_DB before this runs.
# This script runs only while initializing a new postgres_data volume.
if ! psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
    --tuples-only --no-align \
    -c "SELECT 1 FROM pg_database WHERE datname = 'airflow'" | grep -qx 1; then
    psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
      -c 'CREATE DATABASE airflow'
fi
