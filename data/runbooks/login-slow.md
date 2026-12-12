# Login is slow (over 3 seconds)

**Service:** auth-service  ·  **Owner:** identity team

## Symptoms
Login takes more than 3 seconds. Error rate is normal, latency is high.

## Steps
1. Check the cache hit rate on the session cache. Below 80% means the cache was flushed.
2. Check the identity provider status page.
3. Scale auth-service: `kubectl scale deploy/auth-service --replicas=6 -n auth`.
