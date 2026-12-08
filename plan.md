# Role 1 — Simulation core plan

- [x] **1. Build the simulator and topology.** Implement the shared `Message` and `Node` API and the round loop in `src/core.py`. Add chains, triangles, and seeded connected random graphs in `src/topology.py`. Done when a dummy node receives messages in the next round and the same seed reproduces the graph and costs.
- [x] **2. Handle link events and measure convergence.** Apply link down, up, and cost changes before delivering messages. Notify both endpoints immediately on failure and drop messages in flight on the failed link. Count messages and entries. Done when tests verify event handling, counts, the `2T` rule with no LSA in flight, and convergence rounds, including zero when no table changes.
- [ ] **3. Integrate DV and LS.** Run both through the shared simulator on the same topology, events, and seed. Fix integration bugs and document setup and run commands in `README.md`. Done when the integrated `pytest` suite passes.
- [ ] **4. Finish the report and hand off through Git.** Write Chapters 1 and 3 and §7.2. For §3.5, draw the A–B–C chain, the three-node loop, and a sample random graph with costs and failed links marked. Prepare the cover and assignment table. Done when the README steps work from a clean checkout and your work is pushed to your branch for team review.

Tasks 1 and 2 produce the core for the handoff. Task 3 requires the DV and LS modules.

Follow [AGENT.md](AGENT.md) for the shared interface and testing policy. Include tests in the same commit as each code change and run `pytest` before committing.

After all four tasks are complete, delete `plan.md`.
