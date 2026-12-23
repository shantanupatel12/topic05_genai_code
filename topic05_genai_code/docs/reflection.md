The main lesson from this design is that generation is the smallest part of a trustworthy pipeline. A single model call produces text; what makes the text usable is everything around it. I treated the generator as a tool inside a loop and let deterministic checks and a critic decide when to stop.

Schema validation is the cheapest and most reliable gate. Using strict pydantic models means a string such as "yes" is not silently turned into a boolean, and unknown keys are rejected. When validation fails, the exact error is returned to the model, so the retry is targeted rather than blind. The cap of three attempts keeps cost and latency predictable, and a failure is reported instead of hidden.

Grounding needed two separate checks. An id must exist in the corpus, and it must also be among the chunks retrieved for that request; otherwise a model could cite a real document it never saw. Neither check proves that the chunk supports the claim. That is why hallucination is measured claim by claim, on held-out requests, comparing the same notes before and after the critic.

The measurement has limits. An LLM judge can share the blind spots of the generator and the critic, especially when all three use one model, so a sample of rows should be reviewed by hand. Lexical retrieval in offline mode is weaker than real embeddings. The offline simulator injects faults to exercise the control flow, and its numbers say nothing about model quality.

For code generation, the model's own tests are not enough, because it can write tests that agree with its mistakes. Hidden reference assertions and a network-less, read-only container address that. Next I would use a different judge model, add semantic chunking and track cost per accepted note.
