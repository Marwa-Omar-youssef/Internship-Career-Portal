#!/bin/sh
# First-start initialization for the ICP MySQL container (docker-compose.yml).
# The official mysql image runs this once, when its data volume is empty, after it
# has created $MYSQL_DATABASE and granted $MYSQL_USER access to it.
#
# 1. Applies deployment/db/schema.sql (the approved 13-table schema). The file
#    is not modified; its database name is rewritten in the stream only when
#    $MYSQL_DATABASE differs from internship_career_portal.
# 2. Always loads the predefined skill list: the first statement of
#    deployment/db/seed.sql. Students and listings can only use skills from this
#    table (FR-03, FR-05, FR-16), and no screen can add skills.
# 3. If ICP_LOAD_DEMO_DATA=true, loads the rest of seed.sql (demo accounts with
#    published passwords, profiles, listings). Keep it off for any real deployment.
set -e

icp_sql() {
    MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql --protocol=socket -uroot "$@"
}

for_this_db() {
    sed "s/internship_career_portal_test/$MYSQL_DATABASE/g" "$1"
}

echo "[icp-init] applying schema to database '$MYSQL_DATABASE'"
sed "s/internship_career_portal/$MYSQL_DATABASE/g" /icp-db/schema.sql | icp_sql

echo "[icp-init] loading the predefined skill list"
for_this_db /icp-db/seed.sql \
    | sed -n "/^INSERT IGNORE INTO $MYSQL_DATABASE.skills/,/;\$/p" \
    | icp_sql "$MYSQL_DATABASE"
skills=$(icp_sql -N "$MYSQL_DATABASE" -e "SELECT COUNT(*) FROM skills")
echo "[icp-init] skills available: $skills"
if [ "$skills" -eq 0 ]; then
    echo "[icp-init] ERROR: no skills loaded; check the first statement of seed.sql" >&2
    exit 1
fi

if [ "${ICP_LOAD_DEMO_DATA:-false}" = "true" ]; then
    echo "[icp-init] loading demo seed data into '$MYSQL_DATABASE'"
    for_this_db /icp-db/seed.sql | icp_sql "$MYSQL_DATABASE"
else
    echo "[icp-init] demo accounts skipped (ICP_LOAD_DEMO_DATA is not true)"
fi
