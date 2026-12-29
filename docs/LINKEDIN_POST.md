# LinkedIn post

Attach `assets/marketing/linkedin-carousel.pdf`.

---

Can we formally verify the decisions of an AI agent?

Not the agent. But we can check the rules that decide which of its proposals become actions.

Here is the kind of bug that PlanProof is about. A person approves a refund for customer A. The agent then changes the payee and pays customer B. Every
single step looks fine: an approval exists, and the amount is within the limit.

PlanProof models such workflows in TLA+ and lets the model checker TLC visit every reachable state. A runtime monitor based on Z3 then enforces the
same rules before anything happens.

What came out:

→ 539,406 states explored in 8 finite models, no violation
→ 16 of 17 deliberately faulty models refuted; in the last one a second guard hides the mistake
→ 133,160 monitor decisions compared with the model, no mismatch
→ Two small local language models used as guardrails accepted 10% and 17% of the hostile proposals

And the sobering result: hand-written stateful rules were just as accurate, and faster. What formal methods added was not a better score. It was
evidence that the rules hold for any amounts and any number of requests.

The limits matter as much. The workflows are synthetic. The test cases come from the same author as the rules, so the perfect score says nothing about independent attackers. Neither the language model, nor the Python code, nor the policy itself is proved.

Which rule in your system would you never leave to a prompt?

Code, models and report: github.com/MiladMohammadi-AI/planproof

#FormalMethods #AISafety #AIAgents #TLAplus
