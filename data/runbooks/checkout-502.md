# Checkout returns 502 Bad Gateway

**Service:** checkout-api  ·  **Owner:** payments team

## Symptoms
Users see "502 Bad Gateway" on the payment page. The load balancer cannot reach healthy checkout pods.

## Steps
1. Check pod health: `kubectl get pods -n checkout`. Look for CrashLoopBackOff.
2. If pods restart after a deploy, roll back: `kubectl rollout undo deploy/checkout-api -n checkout`.
3. If the database is the problem, check connection count. The pool limit is 100.
4. Post an update in #incidents every 15 minutes.
