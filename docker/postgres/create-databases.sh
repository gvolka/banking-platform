#!/bin/sh
# Each service gets its own database and its own user, so none can read another's tables.
set -e
for service in core identity payments notifications; do
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" <<SQL
CREATE USER $service WITH PASSWORD '$service';
CREATE DATABASE $service OWNER $service;
REVOKE CONNECT ON DATABASE $service FROM PUBLIC;
SQL
done
