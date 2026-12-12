# Disk almost full on a database node

**Service:** orders-db  ·  **Owner:** data platform team

## Symptoms
Disk usage alert above 85% on a database node.

## Steps
1. Find large tables and old WAL files.
2. Never delete WAL files by hand. Increase the volume size instead.
3. Open a ticket for the data platform team to review retention.
