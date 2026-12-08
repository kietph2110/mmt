# AGENT.md

## 1. Project overview

- Group 10, Topic 07, course ET4230.
- Build original simulators for Distance Vector (DV) and Link State (LS), using LSA flooding and Dijkstra for LS.
- Handle link down, link up, and link cost changes in both protocols.
- Compare convergence, update traffic, route cost, and hop count. Demonstrate count-to-infinity and the limits of DV mitigations.
- Use at least three scenarios and vary at least two parameters. Implement all four scenarios in section 6.
- Submit the report PDF, source, JSON configs, CSV results, plotting scripts, README, slides, and a 3–5 minute demo video or equivalent evidence.
- Include the five names, role assignments, and contribution logs. Everyone must be able to explain DV and LS in the individual defense.
- Scoring is 30% report, 40% code, and 30% individual defense. Each student is graded individually.
- Submit the soft copy three weeks before the end of the semester. The guide gives the archive name `ET4230_HK[ky]_N10_D07.zip`.
- Use `Nhom10_D07_Huong_dan.pdf` as the assignment source.

## 2. Repository layout

- `src/` — Simulation core owns integration.
- `src/core.py` — Simulation core.
- `src/topology.py` — Simulation core.
- `src/dv.py` — Distance Vector, with count-to-infinity contributing the mitigation flags.
- `src/ls.py` — Link State.
- `src/truth.py` — Experiments.
- `src/runner.py` — Experiments.
- `configs/` — Experiments owns JSON scenarios, with count-to-infinity supplying S4 topologies and events.
- `results/` — Experiments owns generated CSV output.
- `plots/` — Experiments owns experiment plots, with simulation core supplying topology figures and count-to-infinity supplying demo plots.
- `tests/` — Each role owns tests for its changes. Simulation core owns integration.
- `report/` — Experiments owns assembly and formatting. Each role owns its assigned sections.
- `demo/` — Count-to-infinity owns the video and round logs.
- `README.md` — Simulation core owns setup, run instructions, and version information.

## 3. Locked conventions

- Time is measured in rounds. A message sent in round `t` is received in round `t+1`.
- Links are bidirectional, with symmetric positive-integer costs. Live links have no packet loss. Drop messages in flight on a link that goes down.
- Both endpoints detect a link failure immediately. This simplifies Hello and dead timers.
- DV sends periodically every `T` rounds. Triggered update is an on/off option. LS emits an LSA on a change.
- Convergence requires no routing table to change for `2T` consecutive rounds and no LSA to remain in flight.
- Convergence rounds equal the round of the last table change minus the round of the event.
- Always check converged routing tables against Dijkstra on the current graph. Convergence alone does not establish correctness.
- Use `INF = 16` only for the unit-cost count-to-infinity demo. On random graphs, `INF` must exceed the longest path cost, for example `n × max link cost`.

## 4. Module interface

- Preserve the signatures below from section 5 of the PDF. The PDF shows the callbacks without `self`.
- `Node.id` identifies the node. `Node.neighbors` maps each neighbor to its cost. `Node.table` maps each destination to `(cost, next_hop)`.
- In `on_link_change`, `cost = None` means the link is down.

```text
Message(src, dst, kind, payload, size)

class Node:
    on_start(t)                  -> list[Message]
    on_tick(t)                   -> list[Message]
    on_message(msg, t)           -> list[Message]
    on_link_change(nbr, cost, t) -> list[Message]
```

Proposed default (owner: role 1, change by team vote). Store `(INF, None)` in `Node.table` for each unreachable destination.

## 5. Module responsibilities and done criteria

### Role 1 — Simulation core

- Implement `Message`, `Node`, and `Simulator` in `core.py` using the agreed interface.
- Each round, apply events, deliver messages sent in the preceding round, call `on_tick`, collect new messages, and count messages and entries.
- Detect convergence and report its round count using section 3.
- Generate connected random graphs from `n`, average degree, cost mode, and seed. Support chain and triangle topologies.
- Read events as `(round, down/up/cost change, u, v, cost)`.
- Draw the A–B–C chain, the topology with a three-node loop, and a sample random graph for report §3.5. Label costs and mark failed links.
- Integrate the modules, write the README, and assemble the submission archive.
- Own report chapters 1 and 3, including §3.5, and §7.2, the cover, and the assignment table.
- Done when a dummy node runs through the simulator, the same seed reproduces results, and the integrated test suite passes.

### Role 2 — Distance Vector

- Implement distributed Bellman–Ford in `dv.py`. Store the latest vector from each neighbor.
- On vector receipt or a link change, recompute the minimum over current neighbors. Treat costs at or above `INF` as unreachable.
- Remove the stored vector for a neighbor when its link goes down.
- Send periodically every `T` rounds. With triggered updates enabled, send when the routing table changes.
- Coordinate outgoing vector construction with role 4. Own report §§2.1, 5.1, 6.1, and 6.2 and the DV slides.
- Done when DV handles link events and matches the hand-computed and random-graph expectations in section 10.

### Role 3 — Link State

- Implement LSAs, flooding, the link-state database (LSDB), and Dijkstra in `ls.py`.
- Originate an LSA at startup and when an adjacent link changes. Increment the sequence number. Include the origin ID, sequence number, neighbors, and link costs.
- Store only LSAs with a newer sequence number for their origin. Forward them to all neighbors except the sender.
- Use `heapq` for Dijkstra. Use a link only when both endpoints advertise it.
- On link up, have both endpoints exchange their entire LSDBs so previously separated components can resynchronize.
- Own report §§2.3–2.5, 5.2, and 6.3 and the LS slides.
- Done when LS matches the route expectations in section 10 and passes the LSDB flooding and resynchronization checks.

### Role 4 — Count-to-infinity

- In outgoing vectors, split horizon omits destinations whose next hop is the recipient. Poison reverse advertises those destinations to the recipient at cost `INF`.
- Let the unit-cost chain A–B–C converge, then break B–C. Compare plain DV, split horizon, and poison reverse with triggered updates off and on. Run LS as a comparison.
- Offset the periodic send phases and record the phases used. The schedule affects whether the count-up appears.
- Log A's and B's cost to C each round and plot those costs against the round number.
- Build a topology with a three-node loop to demonstrate the limits of split horizon and poison reverse.
- Own report §§2.2, 5.5, and 7.1 and the demo video.
- Done when the generated logs and plots demonstrate the count-up, compare the mitigations and LS, and document the three-node loop case.

### Role 5 — Experiments

- Use `networkx` in `truth.py` to compute the reference and check routing tables, route costs, and hop counts.
- Run scenario configs through `runner.py`. Emit the CSV in section 6 and plot the results with titles, legends, units, and standard-deviation bars.
- Own report chapter 4, including §4.4, and §§5.3, 5.4, and 6.4. Assemble the report, references, and appendices.
- Done when S1–S4 produce reproducible results, CSVs and plots are complete, and the report uses the generated data.

## 6. Experiment scenarios and metrics

- **S1 — Initial convergence.** Vary `n` over 10, 20, 50 and cost mode over unit cost, 1–10, and 1–100.
- **S2 — Link down and up.** Vary the number of changes `k` over 1, 3, 5, 10. Wait for convergence before introducing the next event.
- **S3 — DV update period.** Vary `T` over 1, 3, 5, 10 rounds.
- **S4 — Count-to-infinity.** Compare plain DV, split horizon, poison reverse, and triggered update using the demo runs in role 4.
- Use fixed average degree around 3–4 for the random experiments. Treat the listed values as proposed settings.
- Run DV and LS on the same topology, events, and seed. Use at least five seeds per random configuration. The guide recommends 20.
- Report mean and standard deviation across seeds. Include timing, traffic, and route metrics from the simulator and routing tables.
- `rounds` is the convergence round count in section 3.
- `messages` counts one send from one node to one neighbor as one message.
- `entries` totals the transmitted DV vector entries or the advertised links in transmitted LSAs.
- `correct_ratio` is the number of source–destination pairs that meet the routing correctness rule in section 10 divided by the total number of pairs evaluated.
- `avg_cost` and `avg_hops` are the mean route cost and hop count when following next hops.
- Report the §4.4 baselines. Compare both protocols with Dijkstra for correctness and cost, the DV mitigations with plain DV for rounds and messages, and LS with DV for rounds, messages, and entries.
- Emit the following CSV header in this exact order.

```csv
scenario,protocol,variant,n,k,T,cost_mode,seed,rounds,messages,entries,correct_ratio,avg_cost,avg_hops
```

Proposed default (owner: role 5, change by team vote). Use JSON keys `scenario`, `protocol`, `variant`, `n`, `k`, `T`, `cost_mode`, `seeds`, and `events`. Set fixed values in each config. Use an integer list for `seeds` and an ordered list of the event tuples from section 5 as JSON arrays for `events`. Apply same-round events in list order.

Proposed default (owner: role 1, change by team vote). Use the paired DV config's `T` for LS convergence. Record `rounds = 0` for an event that changes no routing table.

Proposed default (owner: role 5, change by team vote). In S2, wait for convergence between events. Write one CSV row per `(config, seed)`. Sum `rounds`, `messages`, and `entries` across events and compute route metrics from the final converged tables. Leave inapplicable CSV fields empty, including `T` for LS.

Proposed default (owner: role 5, change by team vote). Exclude self-pairs from `correct_ratio`, `avg_cost`, and `avg_hops`. Count an unreachable pair as correct only when both the Dijkstra reference and the routing table report it as unreachable. Exclude unreachable pairs and invalid next-hop paths from `avg_cost` and `avg_hops`.

## 7. Terminology rules

- Never write “LSA protocol”.
- LSA is a link-state advertisement message (bản tin quảng bá trạng thái liên kết).
- Link State is a routing family. OSPF and IS-IS are Link State protocols.
- RIP is a Distance Vector protocol.

## 8. Coding rules

- Use Python 3.10 or later with pytest, networkx, matplotlib, and pandas as the only external dependencies.
- Add type hints and keep state on instances or pass it explicitly. Use no global state.
- Route all randomness through an explicit seed.
- Restrict `networkx` to `truth.py` and `tests/` for verification. Implement DV, flooding, and Dijkstra in the simulator.
- Keep fabricated data, secrets, API keys, and build artifacts out of the repo.
- Cite reused material, code, figures, and algorithms in the references and Appendix E. Declare AI help, including the assignment guide, in Appendix B.

## 9. Git workflow

- Use the team's private GitHub repository. Work on a separate branch for each person.
- Make small commits under your own account and never push directly to `main`.
- Record each contribution as `date – task – commit`.
- Push your branch and update your contribution log at the end of the day.

## 10. Testing policy

- Run `pytest` before every commit. A commit with failing tests is forbidden.
- Every new function or behavior must ship with a test in the same commit.
- Never weaken, skip, delete, or xfail a test to make it pass. If a test is wrong, fix it and explain why in the commit message.
- For each reachable `(source, dest)` pair, require the routing table cost to equal the Dijkstra cost on the current graph. Following next hops on that graph must reach `dest` over a path of the same cost. Accept any valid equal-cost path.
- For each unreachable pair, require both Dijkstra and the routing table to report it as unreachable.
- Include all eight required suites.

  - **(a)** Check DV and LS against the same hand-computed five-node graph.
  - **(b)** On at least 100 seeded random connected graphs, apply the routing correctness checks above to every converged DV and LS routing table using networkx Dijkstra.
  - **(c)** Test disconnected graphs. Both protocols must report unreachable pairs as unreachable and finish without crashing.
  - **(d)** Run with the same seed and require byte-identical results.
  - **(e)** Test link down, link up, and link cost changes on both protocols.
  - **(f)** Break B–C after convergence on the unit-cost chain A–B–C with `INF = 16`. Assert that plain DV counts up. Assert the specified split horizon and poison reverse advertisements and behavior. Assert that LS does not loop in this scenario.
  - **(g)** Exercise the three-node loop and demonstrate that split horizon and poison reverse can each leave a loop.
  - **(h)** After LS converges, require all nodes in each connected component to agree on the LSAs originated by nodes in that component. Check that stale and duplicate sequence numbers are dropped and that link up resynchronizes the LSDBs.

- Keep tests fast, seeded, and offline. All test writes must stay inside a pytest temporary directory.
- Pass the correctness checks before running experiments for the report. Freeze code at the end of Day 4.
- After the freeze, allow only bug fixes with regression tests. Rerun all affected experiments whenever a fix affects results.
- Use only `runner.py` output for experiment results. Never hand-edit CSV files.

## 11. Agent behavior rules

- Make only the requested changes. Add no extra abstractions or files.
- Read the relevant files and assignment sections before editing.
- Stop and ask before adding a dependency, deleting a file, or changing the Node interface or CSV schema.
- Record unresolved requirements on an `OPEN QUESTION:` line.
