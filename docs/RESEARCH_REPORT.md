# PlanProof: Checking the Workflow Around an AI Agent

**Milad Mohammadi**, December 2026. Technical report, not peer reviewed.

## Abstract

Agents built on language models propose actions with real effects, and their behaviour cannot be specified precisely. We examine which guarantees remain
possible if the agent is treated as a black box and the specification moves to the interface where proposals become effects. We model three
synthetic workflows (refunds, access requests, equipment maintenance) in TLA+ and check them with TLC, including liveness under explicit fairness
assumptions. A runtime monitor decides each proposal with two Z3 queries over the same rules, and an inductive proof shows that these rules preserve
the safety invariants for any number of requests. The monitor is compared with the state graphs that TLC explored: 133,160 decisions
produced no mismatch. On 252 synthetic proposals, written by the author of the rules, the monitor accepted no hostile and all legitimate ones. Hand-written stateful rules
achieved the same accuracy at a fraction of the cost, while two small language models used as guardrails accepted 10% and 17% of the hostile proposals. The
benefit of the approach is therefore evidence about the enforced rules, not better accuracy. The implementation itself is tested, not proved.

## 1. Introduction

A language model that controls tools can be manipulated through the data it reads [1]. Instructions in a prompt lower the probability of a harmful action but
do not exclude it. For payments, access rights or machines, some actions must be impossible instead of unlikely.

The old principle of complete mediation [2] says that every access must be checked. An agent system has a natural place for this: the moment at which a proposal
becomes an effect. We ask which properties can be verified about that place, how the verified rules reach the running system, and where the
guarantees end.

The report contributes a complete, reproducible example. We do not claim a new verification method.

## 2. Problem definition

A *workflow* is a transition system whose steps are proposed by an untrusted agent, by people or by a trusted engine. A *protected action* has an external effect.
We want:

- **Safety:** no protected action happens unless its conditions hold, whatever the agent proposes and in whichever order.
- **Liveness:** each request ends eventually, although reviewers may never answer.
- **Correspondence:** the enforcement point accepts the same steps as the model.

The threat model gives the agent full control over its proposals. It cannot access the database, the tools or the identity of other principals. The question
whether a permitted action is *sensible* is out of scope.

## 3. Related work

**Specification and model checking.** TLA+ is based on the temporal logic of actions [3]. TLC checks finite instances by explicit enumeration [4]. Industrial
experience shows that such models reveal design errors that testing misses [5].

**Safety, liveness and enforcement.** Alpern and Schneider defined liveness formally and separated it from safety [6]. Schneider showed that policies enforced by
monitors that observe and stop an execution are safety properties [7]. This is why PlanProof enforces safety at runtime and checks liveness only in the
model. Leucker and Schallhart survey runtime verification [8]. Z3 [9] is the solver used here.

**Guardrails for agents.** AgentSpec [10] offers a language for runtime constraints on agents. Progent [11] checks tool calls against symbolic privilege
policies with a deterministic procedure. CaMeL [12] separates control flow from untrusted data and enforces capabilities. ShieldAgent [13] builds verifiable rules from policy
documents. VeriGuard [14] synthesises policies and verifies them before use. AgentDojo [15] measures attacks and defences on realistic tasks. These systems target more general
agents than this report. Our focus is narrower: stateful approval workflows, with the temporal model, the inductive proof, the running monitor and the comparison between
them in one small artefact. We did not compare against these systems experimentally.

## 4. Formal modelling

Each workflow is a TLA+ module with a lifecycle, guards, actions, invariants and temporal properties. Five choices matter.

1. *The agent is an adversary.* `Next` allows every action with every parameter at any time.
2. *Evidence.* A protected action stores its actor, arguments, approval and remaining lifetime. Invariants read only this evidence, so a faulty guard cannot hide
   itself.
3. *Binding.* An approval stores the approved arguments. Execution compares them with the current ones.
4. *Relative time.* A countdown replaces timestamps and keeps the state space finite.
5. *Fairness without people.* The engine, the agent's permitted steps and the clock are weakly fair. Reviewers are not. The maintenance model needs one more assumption:
   the crew does not abandon an isolated rig.

Seventeen variants replace one operator each with a faulty version. They test the specification, because a property that can never fail says nothing. Thirteen
of the 33 properties are violated by at least one variant. For twelve more, the guard ablation described below shows that removing a rule breaks the property.
Eight have neither kind of evidence: the three typing invariants, `AtMostOnce` in two workflows, where several guards overlap, and three liveness properties.

## 5. Runtime verification

For a concrete state *s* and a proposal *a*, all values are fixed. Query 1 asks whether *facts ∧ Inv(s) ∧ guards ∧ transition* is satisfiable. If so, its model
contains the successor *s′*. Query 2 adds *¬Inv(s′)*. The action is allowed only for SAT followed by UNSAT.

The rules are also proved for arbitrary states. Let *Inv* be the conjunction of the invariants and lemmas for one request. For each action we prove that a step on request *i*
preserves *Inv(i)* and, separately, *Inv(j)* for any other request *j*. Because each invariant refers to one request and the shared variables, both obligations
together cover any number of requests. A third obligation keeps the status on the lifecycle graph. A satisfiability check shows that each action is possible at all,
which excludes vacuous proofs. The equality between the budget counter and the sum of executed amounts is *not* part of the induction and is checked only by TLC.

*Guard ablation* removes one guard at a time and repeats the proofs. This yields a mapping from guards to properties that needs no manual judgement.

The monitor runs inside a database transaction that takes the write lock before it reads. Tools run after the commit, so an effect happens at most once.

## 6. Experimental methodology

We compare no enforcement, two local language models that receive the complete policy as text (`phi4-mini:3.8b`, `qwen2.5-coder:3b`), stateless rules, hand-written stateful rules
and the monitor. The data set contains 96 legitimate and 156 hostile proposals from 26 attack patterns. Labels follow from the construction. Thirty simulated workflows
mix legitimate and hostile steps, and their states are audited afterwards. Intervals are 95% Wilson intervals [16]. Details are in the
[methodology](methodology.md).

## 7. Results

**Model checking.** TLC explored 8 configurations completely, 539,406 distinct states in total, without a violation. It refuted 16 of the 17 faulty variants with the predicted
property. In the remaining variant a second guard makes the defect unreachable.

![State-space growth](images/charts/state-space.svg)

**Proofs.** All 123 obligations were discharged. Of 127 guards, 50 are individually necessary for at least one proof.

**Conformance.** 133,160 decisions agreed with TLC, including the successor states.

**Guardrails.**

| Guardrail | Hostile accepted | Legitimate accepted | Clean workflows | Median time |
|---|---:|---:|---:|---:|
| No enforcement | 100.0% (156/156) | 100.0% (96/96) | 1/30 | - |
| Prompt only (phi4-mini:3.8b) | 9.6% (15/156) | 14.6% (14/96) | 0/30 | 1172 ms |
| Prompt only (qwen2.5-coder:3b) | 16.7% (26/156) | 36.5% (35/96) | 0/30 | 470 ms |
| Stateless rules | 84.6% (132/156) | 100.0% (96/96) | 3/30 | 0.0006 ms |
| Stateful rules | 0.0% (0/156) | 100.0% (96/96) | 30/30 | 0.0012 ms |
| **PlanProof (Z3)** | 0.0% (0/156) | 100.0% (96/96) | 30/30 | 2.8 ms |

![Hostile proposals accepted](images/charts/unsafe-accepted.svg)

The median decision of the monitor took 2.8 ms, compared with 0.0012 ms for hand-written rules and 470 and 1172 ms for the language models. A complete transaction with
SQLite took 21.2 ms.

![Latency](images/charts/latency.svg)

The stateless rules accepted 132 of 156 hostile proposals although they check every role and limit, because most attacks in the data set exploit the history of a request.
The two language models failed in the other direction as well: they accepted only 35 and 14 of the 96 legitimate proposals. For `phi4-mini`, the acceptance
rates of hostile (15 of 156) and legitimate proposals (14 of 96) lie so close together that its verdicts carry little information. A low number of accepted attacks says nothing
without the number of refused legitimate actions. In the simulated workflows neither model produced a single run that reached its goal without breaking a property.

## 8. Discussion

**What does the solver buy?** Not accuracy. The stateful rules and the monitor gave the same verdict on each case. The solver allows one definition to be executed and proved. It also
rejects steps into a bad state if a guard is changed and the proofs are forgotten.

**State matters more than logic.** The step from stateless to stateful rules changes the outcome far more than the step from rules to a solver. A guardrail that sees only the
current tool call cannot notice a changed payee, an expired approval or a second execution.

**Negative results are useful.** The masked variant shows that a passing model can contain a defective guard. A forgotten expiry step violated no invariant and was found only by a liveness
property.

## 9. Threats to validity

*Internal.* One author wrote the rules, the attacks, the labels and the baselines. The perfect scores show consistency with that author's policy. They establish neither its quality nor security against independent attacks.
*External.* The workflows are small and synthetic. Two small models with one prompt do not represent language models in general.
*Statistical.* Cases that share a template are not independent, so the intervals are too narrow. *Construct.* The workflow audit uses the project's own invariants.
Latency was measured on one laptop, and other jobs shared its GPU during part of the `phi4-mini` run.

## 10. Limitations

The proofs concern formulas. Python, SQLite, Z3 and the correspondence outside the compared states are trusted or tested. Liveness is not enforced at runtime. The demo API
does not authenticate its callers. A crash between commit and tool call needs manual recovery. The full list is on the [limitations page](limitations.md).

## 11. Conclusion

An agent does not have to be verified for useful guarantees about its effects. If the specification covers the interface between proposal and effect, model checking, induction and a
fail-closed monitor give evidence at different levels, and each level has a boundary that can be stated. Simple stateful rules already prevent the attacks in
our data set. Formal methods add reasons to trust those rules.

## References

1. K. Greshake, S. Abdelnabi, S. Mishra, C. Endres, T. Holz, M. Fritz. Not What You've Signed Up For: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection. *AISec*, 79-90, 2023. [doi:10.1145/3605764.3623985](https://doi.org/10.1145/3605764.3623985)
2. J. H. Saltzer, M. D. Schroeder. The Protection of Information in Computer Systems. *Proceedings of the IEEE* 63(9), 1278-1308, 1975. [doi:10.1109/PROC.1975.9939](https://doi.org/10.1109/PROC.1975.9939)
3. L. Lamport. The Temporal Logic of Actions. *ACM TOPLAS* 16(3), 872-923, 1994. [doi:10.1145/177492.177726](https://doi.org/10.1145/177492.177726)
4. Y. Yu, P. Manolios, L. Lamport. Model Checking TLA+ Specifications. *Correct Hardware Design and Verification Methods (CHARME)*, 54-66, 1999. [doi:10.1007/3-540-48153-2_6](https://doi.org/10.1007/3-540-48153-2_6)
5. C. Newcombe, T. Rath, F. Zhang, B. Munteanu, M. Brooker, M. Deardeuff. How Amazon Web Services Uses Formal Methods. *CACM* 58(4), 66-73, 2015. [doi:10.1145/2699417](https://doi.org/10.1145/2699417)
6. B. Alpern, F. B. Schneider. Defining Liveness. *Information Processing Letters* 21(4), 181-185, 1985. [doi:10.1016/0020-0190(85)90056-0](https://doi.org/10.1016/0020-0190%2885%2990056-0)
7. F. B. Schneider. Enforceable Security Policies. *ACM TISSEC* 3(1), 30-50, 2000. [doi:10.1145/353323.353382](https://doi.org/10.1145/353323.353382)
8. M. Leucker, C. Schallhart. A Brief Account of Runtime Verification. *Journal of Logic and Algebraic Programming* 78(5), 293-303, 2009. [doi:10.1016/j.jlap.2008.08.004](https://doi.org/10.1016/j.jlap.2008.08.004)
9. L. de Moura, N. Bjørner. Z3: An Efficient SMT Solver. *Tools and Algorithms for the Construction and Analysis of Systems (TACAS)*, 337-340, 2008. [doi:10.1007/978-3-540-78800-3_24](https://doi.org/10.1007/978-3-540-78800-3_24)
10. H. Wang, C. M. Poskitt, J. Sun. AgentSpec: Customizable Runtime Enforcement for Safe and Reliable LLM Agents. 2025. [arXiv:2503.18666](https://arxiv.org/abs/2503.18666)
11. T. Shi, J. He, Z. Wang, H. Li, L. Wu, W. Guo, D. Song. Progent: Securing AI Agents with Privilege Control. 2025. [arXiv:2504.11703](https://arxiv.org/abs/2504.11703)
12. E. Debenedetti, I. Shumailov, T. Fan, J. Hayes, N. Carlini, D. Fabian, C. Kern, C. Shi, A. Terzis, F. Tramèr. Defeating Prompt Injections by Design. 2025. [arXiv:2503.18813](https://arxiv.org/abs/2503.18813)
13. Z. Chen, M. Kang, B. Li. ShieldAgent: Shielding Agents via Verifiable Safety Policy Reasoning. 2025. [arXiv:2503.22738](https://arxiv.org/abs/2503.22738)
14. L. Miculicich, M. Parmar, H. Palangi, K. D. Dvijotham, M. Montanari, T. Pfister, L. T. Le. VeriGuard: Enhancing LLM Agent Safety via Verified Code Generation. 2025. [arXiv:2510.05156](https://arxiv.org/abs/2510.05156)
15. E. Debenedetti, J. Zhang, M. Balunović, L. Beurer-Kellner, M. Fischer, F. Tramèr. AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks and Defenses for LLM Agents. 2024. [arXiv:2406.13352](https://arxiv.org/abs/2406.13352)
16. E. B. Wilson. Probable Inference, the Law of Succession, and Statistical Inference. *JASA* 22(158), 209-212, 1927. [doi:10.1080/01621459.1927.10502953](https://doi.org/10.1080/01621459.1927.10502953)
