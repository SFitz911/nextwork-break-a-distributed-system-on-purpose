# Break a Distributed System on Purpose

> 📚 **NextWork learning project.** This is a practice project I built while working through NextWork's [Break a Distributed System on Purpose](https://nextwork.ai/projects/56330f0f-e0c6-474e-bda9-d625ff412ba0) guide. It is part of my **Learning** portfolio and is fully separate from my production projects.

**Category:** Learning › System Design & Kubernetes  
**Status:** ✅ Completed

**Proof:** Official NextWork write-up: [web](https://nextwork.ai/build_a_rag_api_with_fastapi_sfitz9111/docs/56330f0f-e0c6-474e-bda9-d625ff412ba0) · [PDF](proof/break-a-distributed-system-on-purpose.pdf)

## Overview

Partitions aren't hypothetical. Here I cut a node off a Docker network and watch the two choices play out: refuse the write and stay consistent, or accept it and split. Then I heal the split by comparing write times.

## Summary

Three replicas of my own key-value node (standard-library Python) ran in Docker on one bridge network, and the experiment script checked every step. With all nodes connected, a CP write reached all three. With node3 cut off, CP refused the write (503) and no node kept it. After switching to AP, cutting off node3 and then node1 gave split-brain: node1 said 'one' and node3 said 'three'. The secret mission's heal step (each node pulls from its peers and the newest write wins) brought all three to 'three'.

The checks behind this are in [`docs/verification.txt`](docs/verification.txt).

## Skills & tools

CAP theorem, Replication, Network partitions, Docker Compose, Python http.server, Conflict resolution

## What I built

- `node.py`: GET/PUT `/kv/<key>`, GET/POST `/policy` (CP or AP at runtime), `/peer-write`, `/dump` and `/heal`. In CP mode it checks every peer first, so a refused write leaves no copy anywhere. My first version did leave one, and the experiment now checks for that.
- `Dockerfile` (no dependencies) and `docker-compose.yml`: three nodes on `capnet`, ports 5001–5003.
- `experiment.sh`: connected CP write → partitioned CP refusal (checked on two nodes) → AP split-brain from both sides → heal and converge, with an expected value after every step.

## How to run

```bash
./experiment.sh            # builds, runs every step, tears down
# by hand:
docker compose up --build -d
curl -X PUT localhost:5001/kv/fruit -H 'Content-Type: application/json' -d '{"value":"apple"}'
docker network disconnect capnet node3
```

## Verification

I ran the verification command on 2026-12-03. The full output is in [`docs/verification.txt`](docs/verification.txt).

```bash
./experiment.sh
```

## Notes

Rewritten on 3 Dec 2026: the earlier Flask version followed the guide's code. This one is mine end to end, and the API names changed with it.

---

Original project: <https://nextwork.ai/projects/56330f0f-e0c6-474e-bda9-d625ff412ba0> · Part of my NextWork Learning portfolio ([hub](https://github.com/SFitz911/nextwork-portfolio)).
