# Project Guide

## Project and sources

Group 10, Topic 07, ET4230. Build original Distance Vector (DV) and Link State (LS) routing simulations that handle link failures, recovery, and cost changes. Compare convergence, update traffic, route cost, and hop count. Demonstrate count-to-infinity and the limits of DV mitigations. Run all four team scenarios and vary at least two parameters.

Use the [assignment guide](docs/Nhom10_D07_Huong_dan.pdf) for project requirements and [plan.md](plan.md) for sprint ownership, handoffs, and progress.

## Ownership

| Role | Responsibility |
|---|---|
| 1 — Simulation core | `src/core.py`, `src/topology.py`, integration tests, topology figures for §3.5, README, and the submission archive. |
| 2 — Distance Vector | `src/dv.py`, DV tests, and the outgoing-vector interface used by Role 4. |
| 3 — Link State | `src/ls.py` and tests for routing, LSA flooding, and LSDB resynchronization. |
| 4 — Count-to-infinity | DV mitigation options, S4 configuration, round logs, demo plots, and the video. |
| 5 — Experiments | `src/truth.py`, `src/runner.py`, JSON configs in `configs/`, CSVs in `results/`, experiment plots, and report assembly. |

Each role owns the tests for its code and the report sections assigned in the plan. Role 1 integrates the two protocols, and Roles 1 and 5 verify the integrated runs before collecting experiment data.

## Simulator contract

Preserve the shared interfaces. A topology is an adjacency mapping from node IDs to neighbor costs. Links are bidirectional and have symmetric positive integer costs. A node exposes its ID through `Node.id` and live neighbor costs through `Node.neighbors`. `Node.table` maps each destination to `(cost, next_hop)`. The team default is `(INF, None)` for an unreachable destination.

```text
Message(src, dst, kind, payload, size)
Node(node_id)
Node.on_start(t)                  -> list[Message]
Node.on_tick(t)                   -> list[Message]
Node.on_message(msg, t)           -> list[Message]
Node.on_link_change(nbr, cost, t) -> list[Message]
Simulator(topology, nodes, *, T=1)
Simulator.schedule_event(t, action, u, v, cost=None)
Simulator.step()
```

- At round 0, call `on_start`. In each later round, apply that round's events in input order, deliver messages sent in the preceding round, and call `on_tick`.
- Schedule events starting at round 1. Each row is `(t, action, u, v, cost)`. Use `None` for a `down` event and a positive integer for an `up` or `cost` event. Update both endpoints before notifying them. Pass `None` to `on_link_change` on failure. Drop in-flight messages on the failed link and deliver all surviving traffic.
- Count one message per send to a neighbor, including a send later dropped. Set `Message.size` to the number of advertised DV entries or advertised links in an LSA. The simulator exposes cumulative `messages` and `entries`.
- Set `kind="LSA"` for LSA messages so the simulator tracks them for convergence. `convergence_rounds` becomes available after `2T` consecutive rounds without table changes and once no LSA remains in flight. It reports the last table change round minus the latest event round. The team defaults use the paired DV run's `T` for LS and record zero if the event causes no table changes.

## Protocol behavior

### Distance Vector

- Use distributed Bellman–Ford. Keep the latest vector from each neighbor and recompute the minimum over current neighbors when a vector arrives or a link changes. Clear the stored vector on link failure.
- Send periodic updates every `T` rounds. With triggered update enabled, also send when the routing table changes.
- Treat costs at or above `INF` as unreachable. Reserve `INF = 16` for the unit-cost demo. On random topologies, choose `INF` above the largest valid path cost. One bound is `n × max_link_cost`.

### Link State

- Originate an LSA at startup and when an adjacent link changes. Include the origin ID, increasing sequence number, neighbors, and link costs.
- Keep the latest LSA for each origin. Forward a newer LSA to neighbors other than the sender. Drop stale and duplicate LSAs.
- Run Dijkstra with `heapq` over links advertised by both endpoints. On link recovery, exchange the full LSDB between the two endpoints.
- Use *link-state advertisement* for LSA, which is a message. OSPF and IS-IS belong to the Link State family. RIP belongs to the Distance Vector family.

### Count-to-infinity

- With split horizon, omit destinations whose next hop is the recipient. With poison reverse, advertise those same destinations to the recipient at `INF`.
- Let the unit-cost A–B–C chain converge, then break B–C. Compare plain DV, split horizon, and poison reverse with triggered update off and on. Run LS on the same case.
- Record the offset periodic send phases. Log and plot A's and B's cost to C by round. Use a topology with a three-node loop to show when each mitigation can still leave a loop.

## Experiments and results

| Scenario | Parameters |
|---|---|
| S1 — Initial convergence | 10, 20, or 50 nodes. Unit costs or random costs in 1–10 or 1–100. |
| S2 — Link down and up | 1, 3, 5, or 10 changes. Wait for convergence between changes. |
| S3 — Update period | DV period `T` of 1, 3, 5, or 10 rounds. |
| S4 — Count-to-infinity | Use Role 4's topology, event schedule, and DV variants. |

These parameter values are the proposed settings. Use an average degree around 3–4 for random topologies. Pair DV and LS runs on the same topology, events, and seed. Use at least five seeds per random configuration. The guide recommends 20. Show the mean and standard deviation, with titles, units, and legends on plots.

Use the CSV header below in the given order.

```csv
scenario,protocol,variant,n,k,T,cost_mode,seed,rounds,messages,entries,correct_ratio,avg_cost,avg_hops
```

- The default JSON keys are `scenario`, `protocol`, `variant`, `n`, `k`, `T`, `cost_mode`, `seeds`, and `events`. Use fixed values per config, an integer list for `seeds`, and event rows in application order.
- The default is one CSV row per config and seed. In S2, sum `rounds`, `messages`, and `entries` across events, then compute route metrics from the final converged tables. Leave fields empty where they do not apply, including `T` for LS.
- Exclude source-to-self pairs from route metrics. Compute `correct_ratio` as the fraction of evaluated pairs that pass the routing checks. Count an unreachable pair as correct when the routing table and Dijkstra agree it is unreachable. Compute `avg_cost` and `avg_hops` over reachable pairs with valid next-hop paths.
- For the baselines in §4.4, compare each protocol with Dijkstra for correctness and route cost. Compare DV mitigations with plain DV for rounds and messages. Compare DV with LS for rounds, messages, and entries.
- Use `runner.py` to generate experiment CSVs. Regenerate results after any fix that changes them.

## Testing and verification

Check converged routing tables against Dijkstra on the current topology. A reachable destination needs the correct cost and a next-hop path to the destination with that same cost. Accept any valid equal-cost path. An unreachable destination must be marked unreachable in both the reference and the routing table.

Cover all eight required cases.

1. Compare DV and LS on the same five-node topology against hand-computed routes.
2. Verify both protocols' converged tables on at least 100 seeded random connected topologies.
3. Verify unreachable pairs in disconnected topologies.
4. Rerun with the same seed and check that results match byte for byte.
5. Test link failure, recovery, and cost changes for both protocols.
6. Break B–C on the unit-cost chain after convergence with `INF = 16`. Verify plain DV counts up, both mitigation modes send the expected advertisements, and LS avoids a routing loop.
7. Use the three-node loop to reproduce the limits of split horizon and poison reverse.
8. Verify LSDB agreement within each connected component, rejection of stale and duplicate LSAs, and resynchronization on link recovery.

Run `python -m pytest` before committing and require passing route checks before collecting report data. Keep tests seeded, offline, and fast. Write test output only in pytest temporary directories. Add a test in the same commit for each new behavior. Keep existing tests enabled and preserve their assertions when fixing code. Correct invalid tests with an explanation in the commit message.

## Coding and Git

- Use Python 3.10 or later. The allowed external dependencies are `pytest`, `networkx`, `matplotlib`, and `pandas`. Restrict `networkx` to `src/truth.py` and tests for verification. Implement the routing algorithms in the protocol modules.
- Use type hints, explicit seeds, and instance or local state. Keep scope limited to the requested change. Keep secrets, API keys, build artifacts, and fabricated results out of the repo.
- Work on individual branches in the team's private repository and use small commits under the contributor's account. Update `main` through reviewed merges. At the end of the day, push the working branch and record each contribution as `date – task – commit`.
- Freeze code at the end of Day 4. After the freeze, limit code changes to bug fixes with regression tests and rerun affected experiments.
- Read the relevant files and assignment sections before editing. Ask before adding dependencies, deleting files, or changing the Node interface or CSV schema. Record unresolved requirements on an `OPEN QUESTION:` line.

## Submission

Submit the report PDF, source, JSON configs, generated CSVs, plotting scripts, README, slides, and a 3–5 minute demo video or equivalent evidence. Include all five names, role assignments, and contribution logs. Cite reused code, figures, and algorithms in the references and Appendix E. Disclose AI assistance, including help with the assignment guide, in Appendix B.

The archive is named `ET4230_HK[ky]_N10_D07.zip`. Submit the soft copy three weeks before the end of the semester. Every member prepares for the individual defense and can explain DV and LS. The grading weights are 30% report, 40% code, and 30% individual defense.
