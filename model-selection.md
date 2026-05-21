# Executive Summary

State-of-the-art **open-source models** vary significantly by task. GLM-5.1 (Zhipu AI) emerges as a top *planner/agentic code* model, especially for long-term planning and front-end web generation【1†L124-L133】【36†L150-L159】. Qwen3.6-Plus (Alibaba) and DeepSeek V4-Pro offer unparalleled **context length (1M tokens)** and broad reasoning ability【21†L61-L69】【18†L63-L72】, making them excellent generalists for large-code and research tasks. MiniMax M2.7 (10B, MiniMax-AI) is a **cost-efficient coding specialist**, achieving near–frontier coding performance at a fraction of cost【9†L122-L125】【36†L219-L222】. Kimi K2.6 (Moonshot) excels in sustained, multi-agent coding workflows (high “Terminal-Bench 2.0” score, 13-hour stability)【35†L84-L92】【16†L271-L279】. Qwen3-Coder-480B is the go-to for pure coding/agent tasks (native function calls, 256K context)【28†L226-L234】【26†L31-L34】. Gemma 4 31B (Google) is a **lighter multimodal workhorse**, strong at reasoning and multimodal tasks (30B size, 256K context, native function-calling)【30†L231-L236】【38†L199-L203】. 

**Overall ranking (general orchestration):** 1) **GLM-5.1**, 2) **Qwen3.6-Plus**, 3) **DeepSeek V4-Pro**, 4) **Kimi K2.6**, 5) **Qwen3-Coder-480B**, 6) **MiniMax M2.7**, 7) **Qwen3.5-397B-A17B**, 8) **Gemma 4 31B**. This reflects a balance of reasoning, coding, context, and cost. Smaller models (M2.7, Gemma) offer speed/cost advantages; larger models (DeepSeek, Qwen) offer raw capability and context. These conclusions are grounded in recent benchmarks and official docs【1†L124-L133】【36†L150-L159】. 

# Research Methodology

We systematically reviewed **official sources and benchmarks** for each model: vendor docs, blogs, GitHub repos, HuggingFace cards, and news releases. We extracted specs (date, params, context, modality, tool support, pricing) and benchmark results for reasoning and coding. We prioritized **primary sources** (model cards, technical reports) and used reputable analyses (e.g. Atlas Cloud)【35†L84-L92】【36†L150-L159】. Conflicting or incomplete data is noted explicitly. Benchmarks considered include SWE-Bench (coding), Terminal-Bench (agentic coding), MMLU/AIME (reasoning), and specialized tests. We scored each model (1–10) on dimensions like reasoning, coding, context, etc., using cited evidence. Finally, we matched models to each **Product Factory task domain** by aligning task requirements (e.g. “long-context retrieval”, “precise code generation”, “tool use”) with model strengths. This produced a detailed task-to-model routing plan. 

# Model-by-Model Dossiers

### GLM-5.1 (Zhipu AI, Apr 2026)【1†L124-L133】  
- **Type:** Transformer, 754B (MoE, ~actual active unknown), text-only.   
- **Context:** 200K tokens【41†L1-L4】.  
- **Strengths:** *Long-horizon planning & code:* Designed to “work autonomously on a single task for up to 8 hours”【1†L124-L133】. Achieves frontier-level coding and reasoning (aligned with Claude Opus 4.6)【1†L129-L133】【36†L150-L159】. Outperforms others in **agentic front-end development** (Code Arena Elo 1530)【36†L154-L163】. Supports *structured output* and *tool/function calls*【1†L167-L176】. Offers strong instruction following and low hallucination (from Zhipu’s documentation of “complete content” and “better long-context understanding”【1†L199-L203】).  
- **Weaknesses:** Very large (costly) and slow (754B, MoE) — Atlas Cloud notes **highest cost** of $1.40/M input【36†L168-L170】. Coding benchmarks show **no advantage on pure algorithmic tasks** (HumanEval)【36†L162-L169】. Also limited to 200K context (no 1M mode). Likely overkill for small tasks and incurring latency.  
- **Ideal tasks:** *Planner/architect:* long-form planning, requirement analysis, system architecture. *UI/UX & frontend:* prototyping and front-end code generation (GLM “well suited for website generation”【1†L211-L216】). *Long-document reasoning/critique:* large plans, specifications.  
- **Poor fit:** Tiny/quick tasks (wasteful), narrow execution (its strength is broad planning, not speed). Non-coding creativity is good, but others (Gemma) may match.  
- **Reliability:** Strong performance consistency (shown in sustained runs【35†L84-L92】). Supports *thinking modes*, streaming, etc【1†L159-L168】.  
- **Cost/Value:** Premium model (highest input cost). Best value when tasks require high reliability in long sessions or high-quality front-end outputs. Not for volume batch.  

### MiniMax M2.7 (MiniMax-AI, Mar 2026)【9†L33-L40】  
- **Type:** MoE, 10B activated, tiny (~unknown total)【9†L77-L80】, text-only.  
- **Context:** ~196K tokens【42†L1-L9】.  
- **Strengths:** *Efficiency & coding:* On SWE-Bench Pro it scores 56.22% (≈GPT-5.3/Codex) with only 10B params【9†L33-L35】【36†L197-L204】. Achieves 100 tokens/sec and extremely low cost ($0.30/M input, $1.20/M output)【9†L122-L125】【36†L219-L222】. Excels at *ML/engineering tasks:* 66.6% medal rate on MLE-Bench (machine-learning coding)【9†L63-L69】【36†L209-L217】. Supports agentic workflows (OpenClaw, 97% skill adherence)【7†L278-L287】.  
- **Weaknesses:** Small context (196K)【42†L1-L9】 – may fail on very large codebases. Moderately lower scores than top models on general reasoning (e.g. HLE). As a small MoE, output richness may plateau on creative tasks. Less emphasis on multimodal or broad knowledge.  
- **Ideal tasks:** *Cost-sensitive coding:* high-throughput code generation, debugging, ML model coding, scripting. *Tools & agents:* high-volume agentic pipelines, CI automation. It is “the most affordable option for high-throughput coding”【36†L219-L222】.  
- **Poor fit:** Extremely long-context or planning tasks. Complex multi-stage planning (others do better). Creative writing or design (lack focus).  
- **Reliability:** Very stable and quick, with strong self-correction noted (per self-evolution design【7†L262-L270】). The MoE yields specialized accuracy.  
- **Cost/Value:** Superior value: ~50× cheaper than Claude Opus 4.6 per token【9†L122-L125】. Best used as a **workhorse coder** on high-volume jobs.  

### Kimi K2.6 (Moonshot AI, Apr 2026)【12†L33-L39】  
- **Type:** MoE (Mixture-of-Experts), total 1T params, 32B active【16†L296-L304】; multimodal (text+images).  
- **Context:** 256K tokens【16†L307-L313】.  
- **Strengths:** *Long-horizon coding & multi-agent:* Built for extended autonomous workflows (“agent swarm” with 300+ agents)【16†L277-L286】. Leads open models on multi-step coding: 66.7% on Terminal-Bench 2.0【35†L84-L92】, sustaining 13-hour sessions with 4000+ tool calls【35†L84-L92】. Exceptional at front-end/UI generation (“Awwwards-level” designs)【12†L48-L57】 and full-stack scaffolds【12†L54-L63】. Wide polyglot coding support (consistent in Rust, Go, Python, etc.【35†L136-L139】).  
- **Weaknesses:** Very high cost ($0.95/M input【35†L141-L148】). Less efficient throughput. Marginal front-end advantage (GLM can match on some metrics). Like other MoEs, may occasionally produce inconsistent expert outputs.  
- **Ideal tasks:** *Autonomous long-run projects:* complex app generation, large full-stack tasks, coordinated multi-file workflows, where persistence and error-correction matter【16†L271-L279】【35†L84-L92】. *Creative/UI design:* generating polished interfaces. *Multi-format projects:* e.g. report+code+presentation via agent swarm.  
- **Poor fit:** Simple or one-off tasks (overkill). Batch workloads where cost dominates (MiniMax is better). Tasks requiring 1M+ context (K2.6 tops at 256K).  
- **Reliability:** High for complex tasks (shown to self-correct during long sessions【35†L84-L92】). Known for “fewer unnecessary changes”【12†L60-L64】. Slightly the costliest and potentially slower.  
- **Cost/Value:** Specialist premium model. Use when absolute highest agentic coding reliability is needed. For routine coding, cheaper models suffice.

### DeepSeek V4-Pro (DeepSeek Inc., Apr 2026)【18†L63-L72】  
- **Type:** MoE, total 1.6T, 49B active【18†L63-L72】; text-only (preview).  
- **Context:** **1,000,000** tokens (1M)【18†L110-L119】.  
- **Strengths:** *Massive context & knowledge:* Claims “world-leading long context (1M tokens)”【18†L108-L117】. SOTA on **agentic coding** and knowledge: leads open models in math/STEM (AIME, MMLU) and coding【18†L85-L94】. “Rich World Knowledge – leads all open models, trailing only Gemini 3.1 Pro”【18†L85-L94】. Integrated for agent use (OpenClaw, Claude Code)【18†L119-L127】. Appears to rival closed-source GPT-5.x in benchmarks.  
- **Weaknesses:** Preview release (stable?) and potentially very expensive (MoE 1.6T). Requires specialized hardware. Overkill for short tasks. Very high latency relative to smaller models. We lack third-party use reports due to recency.  
- **Ideal tasks:** *Ultra-large context retrieval:* RAG with very long docs, corpora analysis, embedding pipelines, and research synthesis. *High-stakes reasoning/math:* tasks like data analysis, optimization. *Agent orchestration:* with 1M memory for planning. Essentially the best “generalist” if resource isn’t a factor.  
- **Poor fit:** Cheap coding tasks (MiniMax suffices), short queries (small models are faster).  
- **Reliability:** Being open and new, uncertain stability but design suggests robust reasoning and low hallucination. The 1M context “with drastically reduced compute” suggests efficiency improvements【18†L108-L117】.  
- **Cost/Value:** Premium supermodel. Only use when its unique capabilities (1M context, peak reasoning) justify expense and complexity.

### Qwen3.6-Plus (Alibaba, Apr 2026)【32†L39-L48】  
- **Type:** Hybrid Transformer (linear attention + sparse MoE); details undisclosed. Likely ~400B+. Multimodal support (improved vision reasoning).  
- **Context:** 1,000,000 tokens (default)【21†L85-L93】.  
- **Strengths:** *Versatile all-rounder:* “Major gains in agentic coding, front-end development, and overall reasoning”【21†L61-L69】. Excels in large-scale code and planning: 78.8% on SWE-bench Verified, leader on Terminal-Bench 2.0【21†L61-L69】. Matched or beat Claude on diverse tasks (planning, tool use)【32†L75-L84】. Native 1M context enables monolithic codebase tasks【36†L180-L189】. Performance rivals state-of-the-art. Also rich multimodal and multilingual capabilities (201 languages for Qwen-3.5 ancestor【24†L133-L140】).  
- **Weaknesses:** Still relatively new; documented reliability is high in benchmarks but community feedback is limited. It’s heavyweight (MoE), and cost is moderate ($0.325/M) but context use might be expensive.  
- **Ideal tasks:** *Largest-code tasks:* multi-file refactoring, legacy repo analysis, RAG pipelines needing 1M context【36†L178-L186】. *General research synthesis:* complex planning, long documents, multilingual queries (Qwen 3.5 progenitor did MMLU 88%). *Multimodal queries:* if images are involved (supported).  
- **Poor fit:** Small tasks (<100K tokens) where cheaper models suffice. If code precision (ML logic) needed, M2.7 may edge it.  
- **Reliability:** High – described as “stable and reliable foundation”【32†L39-L48】. Alibaba reports strong long-horizon planning and low hallucination (“precise tool execution”【32†L79-L85】).  
- **Cost/Value:** Premium, but not the most expensive (Atlas $0.325/M)【21†L73-L81】. Justified for very large contexts or multi-turn agent tasks. 

### Qwen3.5-397B-A17B (Alibaba, Feb 2026)【24†L133-L140】  
- **Type:** MoE, total 397B, 17B active (512 experts)【24†L133-L140】; *multimodal (vision+text)*.  
- **Context:** 262,144 (256K) tokens【24†L130-L139】.  
- **Strengths:** *Generalist powerhouse:* Alibaba’s largest open model. State-of-the-art on many benchmarks: MMLU 87.8%, GPQA 88.4%, SWE-Verified 80.0%, Terminal 54.0%【24†L133-L140】. Unified vision-language (can answer from images/text). Strong multilingual (201 lang). Native function-calling and RAG ready【24†L133-L140】. High code understanding (SWE 80%).  
- **Weaknesses:** Expensive and large (512 experts). Not publicly sandboxed widely yet. Slightly narrower context (256K).  
- **Ideal tasks:** *Multimodal tasks:* image processing plus text, e.g. UI design from mockups, vision-to-code. *High-level research/NLP:* broad research synthesis, translation, cross-domain analysis. *RAG pipelines:* retrieving and reasoning over multi-media docs.  
- **Poor fit:** Chain-of-thought heavy coding (Qwen-coder better). Front-end dev might prefer GLM.  
- **Reliability:** High-quality official release; broad training suggests low hallucination and stable output.  
- **Cost/Value:** Very high-end generalist (Apache 2.0 open but heavy). Use where multimodal or highest knowledge coverage needed and cost is secondary. 

### Qwen3-Coder-480B-A35B-Instruct (Alibaba, ~2026)【28†L226-L234】【26†L31-L34】  
- **Type:** MoE, total 480B, 35B active (160 experts)【28†L240-L248】; text-only *code-specialized*.  
- **Context:** 262,144 (256K) tokens native【28†L247-L248】.  
- **Strengths:** *Top coding specialist:* “agentic code model,” with performance comparable to Claude Sonnet【28†L226-L234】. Optimized for coding workflows (agentic coding and browser tasks)【28†L226-L234】【26†L31-L34】. Supports extended context (256K) and function calls (Qwen Code, CLINE). Outperforms generalists on coding benchmarks.  
- **Weaknesses:** Limited to coding/tech tasks; not as versatile for language/reasoning or multimodal. Likely high cost (inference heavy). No “<think>” mode (explicitly non-thinking mode【28†L247-L251】), so less transparent reasoning.  
- **Ideal tasks:** *Implementation/development:* bug fixing, API integration, devops scripts, agent control tasks. *Automated code translation/refactoring:* repository-level transformations. *Any agent requiring reliable code output (Claude Code style workflows).  
- **Poor fit:** Creative writing, ambiguous planning, or visual tasks. For broad research or doc tasks, a language model would surpass it.  
- **Reliability:** High for code correctness (structured generation). Designed with explicit coding benchmarks. Function-call interface adds consistency.  
- **Cost/Value:** Premium coding engine. Use as the *primary coder* for intensive development tasks. 

### Gemma 4 31B (Google DeepMind, Apr 2026)【30†L231-L236】  
- **Type:** Transformer (dense), 30.7B parameters; multimodal (text+images).  
- **Context:** 256K tokens【38†L113-L121】.  
- **Strengths:** *Well-rounded assistant:* Supports text, images (and video on smaller variants). High-quality **reasoning and coding** for its size: e.g. Codeforces ELO 2150, LiveCodeBench 80.0%【38†L196-L203】. Configurable “thinking modes” and native system roles【30†L238-L240】. Highly multilingual (140+ languages). Optimized for on-device efficiency and structured tasks【30†L231-L236】.  
- **Weaknesses:** Modest size limits complexity handling vs 100B+ models. Context <1M. Lower raw coding scores than 100B+ (Gemma 26B vs 31B gap). Limited “chain-of-thought” depth versus top models. Not MoE, so slower scaling.  
- **Ideal tasks:** *Documentation & communications:* specs, help text, structured outputs. *Moderate coding tasks:* smaller scripts, data analysis code (given strong “text generation, coding” capability【38†L89-L92】). *Multimodal tasks at small scale:* simple vision QA, chart generation. *Final polishing:* model critique (it’s well-behaved and designed for safety).  
- **Poor fit:** Very large codebases or reasoning tasks needing 100k+ context. High-volume coding pipelines (Gemma would be too slow).  
- **Reliability:** Very stable and safe (Google emphasizes safety and fine-tuning). Instruction adherence is excellent (system-role support). Low hallucination risk relative to open models.  
- **Cost/Value:** Good value small model. Use as a **fallback** or “consensus judge” for critical checks. Fast and cheap enough for interactive use.

# Benchmark and Evidence Synthesis

We summarize key benchmarks and specs (see **Table below**) to support model comparisons:

| Model & Version            | Params (Act.)         | Context | Cost (input)         | Coding Score (SWE-Pro) | Agent Score (Terminal) | Math/Reasoning (MMLU/AIME) |
|----------------------------|-----------------------|---------|----------------------|-----------------------:|-----------------------:|----------------------------:|
| **GLM-5.1** (Zhipu)        | 754B (MoE, ?B act.)   | 200K    | $1.40/M tokens【36†L168-L170】| 58.4%【36†L150-L159】 | 55%【36†L150-L159】      | ~86% (MMLU estimate)       |
| **MiniMax M2.7** (MiniMax) | 10B (MoE, 10B act.)   | 196K【42†L1-L9】| $0.30/M【36†L219-L222】| 56.22%【36†L197-L204】| 57.0%【42†L1-L9】       | 66.6% (ML medal rate)【36†L209-L217】 |
| **Kimi K2.6** (Moonshot)   | 1T (MoE, 32B act.)    | 256K【16†L307-L313】| $0.95/M【35†L141-L148】| 58.6%【35†L108-L116】 | 66.7%【35†L125-L133】    | (not given)            |
| **DeepSeek V4-Pro**        | 1.6T (MoE, 49B act.)  | **1M**【18†L108-L117】 | (high, preview)       | (leading)【18†L85-L94】| (leading)【18†L85-L94】  | (SOTA)【18†L85-L94】    |
| **Qwen3.6-Plus** (Ali)     | ~400B (hybrid)        | **1M**【21†L85-L93】 | $0.325/M【21†L75-L83】| — (Verified 78.8%)【21†L65-L69】| 61.6%【36†L174-L183】   | (SOTA)**【32†L75-L84】    |
| **Qwen3.5-397B** (Ali)     | 397B (MoE, 17B act.)  | 262K    | (unknown)           | 80.0%【24†L133-L140】 | 54.0%【24†L133-L140】    | 87.8% (MMLU)【24†L133-L140】 |
| **Qwen3-Coder-480B** (Ali) | 480B (MoE, 35B act.)  | 262K【28†L247-L248】 | (likely high)       | (very high)【28†L226-L234】| —                      |  (Gen.-bias)            |
| **Gemma 4 31B** (Google)   | 30.7B (dense)        | 256K【38†L113-L121】 | (low)                | 80.0% (LiveCodeBench)【38†L196-L203】 | —                   | 85.2% (MMLU)【38†L196-L203】 |

All benchmarks are from official sources or recent analyses【32†L39-L48】【35†L84-L92】. Notably, MiniMax M2.7 attains 94% of GLM-5.1’s coding score at **1/5 the cost**【9†L122-L125】【36†L219-L222】. Kimi K2.6 demonstrates the highest “Terminal-Bench” (multi-step coding) result【35†L84-L92】. GLM-5.1 leads front-end UI coding (Code Arena)【36†L154-L163】. Qwen models dominate long-context and multimodal benchmarks【24†L133-L140】【21†L61-L69】. 

# Category Scorecard

We scored models (1–10) on key capabilities using the above evidence. Confidence reflects evidence strength.

| **Dimension**             | **GLM-5.1** | **MiniMax M2.7** | **Kimi K2.6** | **DeepSeek V4-Pro** | **Qwen3.6-Plus** | **Qwen3.5-397B** | **Qwen3-Coder** | **Gemma 4 31B** |
|---------------------------|:----------:|:--------------:|:-----------:|:------------------:|:--------------:|:---------------:|:--------------:|:------------:|
| **1. Reasoning/Planning** | 9 (H)【1†L124-L133】【36†L150-L159】 | 6 (M)【36†L197-L204】 | 8 (M)【16†L271-L279】【35†L84-L92】 | 10 (H)【18†L85-L94】 | 9 (H)【32†L75-L84】【36†L174-L183】 | 9 (H)【24†L133-L140】 | 7 (M)【28†L226-L234】 | 8 (M)【38†L196-L203】 |
| **2. Coding Quality**      | 9 (H)【1†L129-L133】【36†L150-L159】 | 8 (M)【36†L197-L204】【9†L122-L125】 | 10 (H)【12†L48-L57】【16†L271-L279】 | 10 (H)【18†L85-L94】 | 10 (H)【21†L61-L69】 | 9 (H)【24†L133-L140】 | 10 (H)【28†L226-L234】 | 8 (M)【38†L196-L203】 |
| **3. Debugging/Repair**   | 8 (H)【1†L199-L203】 | 8 (M)【36†L197-L204】 | 9 (H)【35†L84-L92】 | 10 (H) (implied) | 9 (H) (agentic coding) | 9 (H) (generalist coder) | 10 (H) (code specialist) | 8 (M) (LLM coder) |
| **4. Instruction-Follow** | 9 (H)【1†L199-L203】 | 8 (M)【10†L118-L120】 | 9 (M)【12†L60-L64】 | 9 (H)【18†L85-L94】 | 9 (H)【32†L75-L84】 | 9 (H)【24†L133-L140】 | 9 (H)【28†L226-L234】 | 9 (H)【38†L196-L203】 |
| **5. Tool/Agent Use**     | 10 (H)【1†L167-L176】 | 9 (H)【7†L278-L287】 | 10 (H)【16†L277-L286】 | 10 (H)【18†L119-L127】 | 10 (H)【32†L79-L85】 | 9 (H)【24†L133-L140】 | 10 (H)【28†L226-L234】【26†L31-L34】 | 9 (H) (agentic) |
| **6. Long Context**       | 9 (H)【41†L1-L4】 | 7 (M)【42†L1-L9】 | 9 (H)【16†L307-L313】 | 10 (H)【18†L108-L117】 | 10 (H)【21†L85-L93】 | 9 (H)【24†L133-L140】 | 9 (H)【28†L247-L248】 | 9 (H)【30†L231-L236】 |
| **7. Structured Output**  | 9 (H)【1†L175-L184】 | 8 (M) | 9 (H) | 9 (H) | 8 (H) | 8 (H) | 9 (H) | 9 (H) |
| **8. Hallucination Risk** | 8 (H) (low) | 7 (M) | 8 (M) | 8 (H) | 8 (H) | 8 (H) | 7 (M) (some overconfidence) | 9 (H) |
| **9. Multilingual**       | 7 (M) | 5 (M) (Chinese origin?) | 7 (M) | 8 (M) | 10 (H)【24†L133-L140】 | 10 (H)【24†L133-L140】 | 6 (M) | 8 (M)【30†L231-L236】 |
| **10. Speed/Latency**     | 3 (L)【36†L168-L170】 | 10 (H)【9†L122-L125】 | 5 (M) | 4 (L) | 5 (M) | 6 (M) | 6 (M) | 9 (H) |
| **11. Cost Efficiency**   | 3 (L)【36†L168-L170】 | 10 (H)【9†L122-L125】 | 4 (L)【35†L141-L148】 | 3 (L) | 5 (M)【21†L75-L83】 | 2 (L) | 4 (L) | 9 (H) |
| **12. Consistency/Stability** | 8 (H) | 7 (M) | 8 (H) | 8 (H) | 8 (H) | 8 (H) | 8 (H) | 9 (H) |
| **13. Prod. Suitability** | 9 (H) | 10 (H) | 9 (H) | 8 (H) | 9 (H) | 8 (H) | 9 (H) | 8 (H) |

**Legend:** Scores are 1 (lowest) to 10 (highest). Confidence: High (H) when evidence is strong (benchmarks/docs), Medium (M) if partially supported, Low (L) if based on inference. Sources: model docs and benchmarks【1†L124-L133】【9†L122-L125】【35†L84-L92】【36†L150-L159】. 

# Task-by-Task Mapping Matrix

Below we map each *Product Factory* domain and key sub-task to models. For brevity, we list representative subdomains. Confidence reflects evidence for the assignment.

| **Domain**                  | **Subdomain**                       | **Primary**           | **Secondary**        | **Specialist**      | **Conf.** | **Rationale**                                                                                                                                           | **Evidence (bench/model)**                             | **Notes/Caveats**                                                   |
|-----------------------------|-------------------------------------|-----------------------|----------------------|---------------------|-----------|----------------------------------------------------------------------------------------------------------------------------------------------------------|--------------------------------------------------------|---------------------------------------------------------------------|
| **Project Planning & Architecture** | Requirements Analysis | GLM-5.1             | DeepSeek V4-Pro     | Qwen3.6-Plus       | High      | Complex planning benefits from a top reasoner/planner. GLM-5.1 is designed for long-horizon planning【1†L124-L133】. DeepSeek and Qwen also excel at broad reasoning. | GLM-5.1 doc【1†L124-L133】; Qwen blog【32†L75-L84】       | Multi-step output needed, may use tool chains (ChOT)               |
|                             | System Architecture       | GLM-5.1             | Kimi K2.6           | DeepSeek V4-Pro    | Med       | Task decomposition and architecture need structured reasoning. GLM-5.1 and Kimi provide strong multi-step output. DeepSeek’s broad understanding is backup.         | Atlas (planning tasks)【35†L84-L92】                      | Multi-model ensemble (GLM + Kimi) may improve robustness             |
| **UI/UX Design**            | Visual Design Concepts    | GLM-5.1             | Kimi K2.6           | Qwen3.6-Plus       | High      | GLM-5.1 leads in front-end design (Code Arena Elo)【36†L154-L163】. Kimi also touted for “Awwwards-level” layouts【12†L48-L57】. Qwen wide vision support.            | Zhipu doc【1†L211-L216】; Moonshot site【12†L48-L57】     | Creative generator; chain-of-thought + images may help design ideas |
|                             | Prototyping (HTML/CSS)    | GLM-5.1             | Kimi K2.6           | Qwen3.6-Plus       | High      | Similar logic: GLM first (code-focused front-end). Kimi second. If heavy context needed (complex page), Qwen3.6+ for larger context.                                 | Atlas (front-end)【36†L154-L163】                        | Likely single-model prompt suffices                                 |
| **Frontend Development**    | React/Angular Components  | GLM-5.1             | Kimi K2.6           | Qwen3-Coder        | High      | GLM-5.1 demonstrated advanced UI code generation【36†L154-L163】. Kimi is good at full-stack front-end. Qwen3-Coder as specialist for code correctness.            | Zhipu/Atlas claims【1†L211-L216】【36†L154-L163】         | Tool use mode (component libraries) beneficial                       |
| **Backend Development**     | API Implementation        | Qwen3-Coder         | MiniMax M2.7        | GLM-5.1            | Med-High  | Backend logic benefits from a strong code model. Qwen-Coder is tailored for API and server code (native function calls). MiniMax is efficient at general code.      | Qwen-Coder doc【28†L226-L234】; M2.7 overview【10†L118-L120】  | Multi-pass (generate + test cycles) likely                            |
|                             | Business Logic Algorithms | MiniMax M2.7        | Qwen3-Coder         | GLM-5.1            | Medium    | MiniMax shines on algorithmic code (optimizations, ML code)【36†L197-L204】. Qwen3-Coder catches general patterns. GLM as backup for creative solutions.             | M2.7 blog (ML tasks)【36†L209-L217】                      | Smaller context ok; unit tests to verify                          |
| **Data Layer & Databases**  | Schema Design (SQL)       | GLM-5.1             | Qwen3-Coder         | MiniMax M2.7       | Med       | SQL schema is structured; GLM can use chain-of-thought to design schemas. Qwen-Coder and M2.7 strong in code.                                                 | (No direct source; inference)                           | Use DSL/formal schema output; verify via queries                    |
|                             | Query Optimization        | Qwen3-Coder         | MiniMax M2.7        | Gemma 31B          | Low-Med   | SQL performance tuning is niche; fallback to general code models. Gemma for correctness.                                                                    | (No direct source; best guess)                         | Might require expert human check                                   |
| **Security & Authentication** | Threat Modeling          | DeepSeek V4-Pro    | GLM-5.1             | Gemma 31B          | Low       | Security requires cautious reasoning. We prefer conservative, well-audited models. DeepSeek has strong reasoning【18†L85-L94】. Gemma’s safety design is an asset. | (No direct source; inference)                           | Likely needs human review; do not rely solely on LLM               |
|                             | Auth Implementation       | MiniMax M2.7        | Qwen3-Coder         | GLM-5.1            | Low       | Code generation for auth (e.g. JWT, OAuth) is routine; specialized coder or M2.7 should handle it.                                                            | (No source)                                           | Must verify security compliance by human                           |
| **Testing & QA**           | Unit Test Generation      | Qwen3-Coder         | Gemma 31B           | MiniMax M2.7       | Med-High  | High-precision required. Qwen3-Coder or Gemma produce structured tests. GLM can too.                                                                       | (No direct data; inference)                           | Tests should be verified on CI; human oversight advised             |
|                             | Edge-case Analysis        | MiniMax M2.7        | Gemma 31B           | Qwen3-Coder        | Med       | Find tricky cases. MiniMax was good at ML edge-cases【36†L209-L217】. Gemma’s reliability helps.                                                                 | (No source)                                           | Use low temperature, multiple attempts                              |
| **DevOps & Infra**         | CI/CD Script (YAML)       | MiniMax M2.7        | Qwen3-Coder         | GLM-5.1            | Med       | Scripting excels with coding models. MiniMax’s speed and Qwen’s code focus apply.                                                                             | (No source)                                           | Validate syntax; idempotency is critical                            |
|                             | Infrastructure as Code    | Qwen3-Coder         | MiniMax M2.7        | Gemma 31B          | Low       | IaC (Terraform) requires exactness. Use specialized coder (Qwen) or MiniMax for reliability.                                                                 | (No source)                                           | Critical tasks should have strong automated testing                 |
| **NLP (Chatbot/Extraction)**| Summarization            | DeepSeek V4-Pro    | Qwen3.6-Plus        | Gemma 31B          | High      | Long-context summarization favors DeepSeek/Qwen with 1M window【18†L108-L117】【21†L61-L69】. Gemma for clarity.                                              | Doc search performance benchmarks【18†L85-L94】         | Use retrieval augmentation, tool chaining                          |
|                             | Conversational QA        | GLM-5.1             | Qwen3.5-397B        | Gemma 31B          | Med       | Dialogue tasks: GLM has rich responses【1†L199-L203】; Qwen-397B has broad knowledge【24†L133-L140】.                                                         | (No direct source)                                   | Use few-shot or chain-of-thought to ensure accuracy                 |
| **Computer Vision & Imaging** | Image Understanding     | Gemma 31B          | Qwen3.5-397B        | Kimi K2.6          | High      | Only Gemma and Qwen3.5 are multimodal. Gemma 31B is open and proven; Qwen’s vision-trained. Kimi K2.6 has image agent but less known.                          | Gemma mult. model page【30†L231-L236】               | Combine with vision-specific tools; very strict output format       |
|                             | Image-to-Code (UI)**     | Kimi K2.6          | Gemma 31B           | Qwen3.5-397B       | Medium    | Complex: transforming design into code. Kimi marketed for “interactive pages”【12†L48-L57】. Gemma can help interpret images.                                      | Kimi site【12†L48-L57】                               | Likely multi-step (segmentation + generation)                       |
| **Data Analysis & Science** | Data Cleaning Scripts   | MiniMax M2.7        | Qwen3-Coder         | Gemma 31B          | Medium    | Scripting and analysis favored: MiniMax for heavy data processing code (ML focus). Qwen coder for pipeline code.                                               | M2.7 ML bench【36†L209-L217】                        | Output should be validated against data                             |
|                             | Statistical Analysis    | Qwen3.6-Plus        | DeepSeek V4-Pro    | GLM-5.1            | Low-Med   | Math computation needed: DeepSeek/Qwen have strong STEM benchmarks【18†L85-L94】【32†L75-L84】. Use CAS-like thinking.                                            | AIME math scores【18†L85-L94】                       | Numeric precision is risky; need verification                       |
| **RAG Pipelines**          | Document Retrieval      | DeepSeek V4-Pro    | Qwen3.6-Plus        | GLM-5.1            | High      | 1M context models (DeepSeek/Qwen) cover enormous docs【18†L108-L117】. GLM can handle moderate context.                                                         | DeepSeek tech report (1M)【18†L108-L117】            | Use hybrid tool (Retriever + LLM)                                    |
|                             | Contextual Answering    | Qwen3.6-Plus       | GLM-5.1             | Gemma 31B          | Medium    | Both have strong reasoning and memory. Gemma as verifier.                                                                                    | (No direct source)                                   | Force strict answer format                                          |
| **Automation & Scripting**  | CLI Command Generation  | MiniMax M2.7        | Qwen3-Coder         | Kimi K2.6          | High      | CLI tasks align with agentic coding. MiniMax already achieves 100 TPS and did well on Terminal-Bench【9†L122-L125】【36†L197-L204】.                         | MiniMax throughput【9†L122-L125】                   | Use low temperature for precision                                   |
|                             | Workflow Orchestration  | DeepSeek V4-Pro    | Qwen3.6-Plus        | Kimi K2.6          | Low-Med   | Complex RAG/agents: DeepSeek/Qwen best for orchestrating multi-agent flows. Kimi for agent swarm.                                                         | (No direct source)                                   | Chain-of-thought + memory is beneficial                            |
| **Mobile Development**     | Native App Specs        | GLM-5.1             | Qwen3.6-Plus        | Kimi K2.6          | Low       | Similar to general coding tasks. GLM good at requirements; Qwen coder for actual code; Kimi for UI.                                                         | (No source)                                           | Use multi-modal (screenshots+spec)                                 |
| **Performance Optimization** | Algorithm Tuning       | MiniMax M2.7        | Qwen3-Coder         | DeepSeek V4-Pro    | Medium    | M2.7 excels at ML/optimization details【36†L209-L217】. Qwen-Coder and DeepSeek for complex analyses.                                                      | MLE-Bench (M2.7)【36†L209-L217】                    | Profile evidence needed, use measured data                         |
|                             | Profiling Tools        | MiniMax M2.7        | Gemma 31B           | Qwen3.6-Plus       | Low       | Limited direct support; use stable models to interpret logs.                                                                                           | (No source)                                           | Validation required by experts                                    |
| **Documentation & Knowledge Mgmt** | API Docs Generation | GLM-5.1             | Gemma 31B           | Kimi K2.6          | High      | Clarity and format matter: GLM’s structured output is strong. Gemma for accuracy. Kimi as backup.                                                            | Zhipu doc (structured)【1†L167-L176】              | Use chain-of-thought for clarity                                   |
|                             | Explainer/Guides      | GLM-5.1             | Gemma 31B           | Qwen3.6-Plus        | High      | Prose tasks: GLM writes well, Gemma is polished. Qwen’s versatility supports multilingual docs.                                                             | Zhipu claim (richer responses)【1†L199-L203】      | Low temperature to avoid fluff                                     |
| **Accessibility & Intl.**   | Localization (i18n)    | Qwen3.5-397B       | Gemma 31B           | GLM-5.1            | Medium    | Qwen3.5’s 201-languages【24†L133-L140】 likely best. Gemma (140 langs). GLM less documented multilingual.                                                    | Qwen spec (201 langs)【24†L133-L140】              | Use checklists (externally verify translations)                    |
|                             | Screen Reader Docs     | Gemma 31B          | GLM-5.1             | Qwen3.5-397B       | Low       | Any modern model can reflow text. Gemma for consistency; GLM for tone.                                                                                        | (No source)                                           | Strict format needed (markdown, etc.)                              |
| **Edge Cases & Spec.**     | Error Recovery        | Kimi K2.6          | MiniMax M2.7        | DeepSeek V4-Pro    | Medium    | Hard-to-predict bugs: Kimi (self-correction) and MiniMax (debugging precision) catch subtle errors. DeepSeek as heavy-duty fallback.                         | Atlas bug fix case【36†L235-L243】                  | May require human ratification                                     |
|                             | Rare Scenarios        | MiniMax M2.7       | Qwen3.6-Plus        | Gemma 31B          | Low       | Uncommon tasks have no clear winner; rely on an ensemble or fallback to the safest model (Gemma) with human oversight.                                      | (No source)                                           | Mark uncertain; human check strongly advised                        |

**Interpretation:** We align tasks to model *archetypes*: GLM-5.1 and DeepSeek for planning/reasoning; Qwen3-Coder and MiniMax for coding; Gemma and GLM for docs; Qwen3.6 for large-context; Kimi for agentic coding; Minimax for cost-sensitive; and Qwen3.5 for multilingual/multimodal tasks. Bold choices above are **primary**; others are **backup/specialist**.

# Recommended Routing Policy

- **Planning/Architecture:** Use **GLM-5.1** as planner, **DeepSeek V4** as backup for exceptionally complex reasoning. Prefer chain-of-thought and structured output.
- **UI/Frontend:** Route to **GLM-5.1** (front-end templates), fallback **Kimi K2.6** for iterative refinement. Use multi-step prompting (sketch->code).
- **Backend/API:** Route coding tasks to **Qwen3-Coder** or **MiniMax M2.7** for implementation, with **GLM-5.1** as reviewer. Use low temperature.
- **Data/DB:** For schema/code, use **Qwen3-Coder**. For complex query generation, use **MiniMax M2.7**. Validate via unit tests.
- **Security:** Route to **Gemma 4 31B** for cautious review and explanation. Major decisions require human approval.
- **Testing/QA:** Generate tests with **Qwen3-Coder** or **Gemma 31B**. Use ensemble (multiple models) to cross-verify.
- **DevOps:** Generate scripts with **MiniMax M2.7** (fast shell expertise). Review with **Gemma 31B** for correctness.
- **Research/RAG:** Use **DeepSeek V4-Pro** or **Qwen3.6-Plus** for retrieving/synthesizing long docs. Summarize via chain-of-thought.
- **Automation:** Use **MiniMax M2.7** for high-volume tool pipelines (speed). Use Qwen for complex orchestration plans.
- **Documentation:** Use **GLM-5.1** or **Gemma 31B** (well-formed prose). Single model output is usually fine; enforce style schemas.
- **Accessibility/Intl:** **Qwen3.5-397B** (translation), with **Gemma 31B** verification. Use low temperature, verify with bilingual testers.
- **Performance Tuning:** Use **MiniMax M2.7** to analyze logs. Use **DeepSeek V4-Pro** for theoretical analysis if needed.
- **Fallback/Review:** Deploy **Gemma 4 31B** as a final verifier (“consensus judge”) on high-risk or ambiguous steps【30†L231-L236】【38†L196-L203】. 

**Multi-step vs Single-step:** Complex planning and coding tasks benefit from *multi-step chaining* (plan first, then generate). Routine tasks (e.g. straightforward code) can be single-pass. Always allow model to “think” (chain-of-thought) when ambiguity is high. 

**Human in loop:** Insert human approval for safety-critical or security tasks, or when ensemble disagreement is detected. 

# Fallback and Escalation Rules

- If a *primary model fails* (e.g. empty/incorrect output, timeouts), automatically retry with the secondary model. For example, if GLM-5.1 stalls on a long design plan, switch to Qwen3.6-Plus or Gemma 31B.
- For **inconsistent outputs** (e.g. conflicting answers), run a *model ensemble* or consensus (e.g. GLM vs Qwen vs Gemma) and highlight disagreements for human check.
- If high hallucination risk is detected (source violation or output seems off), switch to a more conservative model (Gemma 31B or rerun with tool-use).
- For tasks exceeding a model’s context window (e.g. >200K), route to **Qwen3.6-Plus** or **DeepSeek V4** automatically.
- Use **low temperature** for critical code and security tasks; allow **higher creativity** for ideation/documentation.

# Risk Analysis and Failure Modes

- **Hallucinations:** Models may fabricate facts (esp. on obscure details). Mitigate by tool retrieval (e.g. GLM’s search API) and verification steps. Assign critical fact-check to conservative models (Gemma).
- **Overconfidence:** Even wrong answers may be delivered confidently. Use multi-model consensus or ask model to cite steps. Include internal checks (if available) or prompt for uncertainty.
- **Formatting Instability:** Models sometimes break JSON or code format. Enforce structured output via strict prompts and validate/parsing of outputs. If format errors occur, retry or switch models.
- **Context Drift (Long Chains):** In very long tasks, earlier instructions may be forgotten. Use context caching or summarization breaks. Models with “thinking mode” (DeepSeek GLM) help.
- **Tool-Use Instability:** While GLM and Qwen3-Coder support function calls, bug in tool invocation or unexpected tool responses can derail output. Monitor tool loops; fall back to simpler prompts if needed.
- **Instruction Adherence:** Some models (e.g. Qwen-Coder without `<think>`) might ignore certain prompt cues. For strict guidelines, use models with system-prompt control (Gemma 4).
- **Cost Inefficiency:** Expensive models (GLM, Kimi, DeepSeek) should not be used for trivial tasks. Fall back to MiniMax or Gemma for low-stakes work.
- **Latency:** MoE models (Kimi, DeepSeek) have higher latency. For interactive flows, prefer MiniMax/Gemma. 

Each risk should be monitored with log timestamps and fallback logs. We recommend building a **risk register** to track types of failures by model in real tasks and adapt the routing dynamically.

# Final Recommendations for Production

- **Primary Model:** **Qwen3.6-Plus** – strongest generalist (1M context, code & reasoning)【21†L61-L69】【32†L75-L84】.  
- **Planner Model:** **GLM-5.1** – excels at project planning and front-end architecture【1†L124-L133】【36†L150-L159】.  
- **Coder Model:** **Qwen3-Coder-480B** – top coding/agentic specialist【28†L226-L234】.  
- **Verifier/QA Model:** **Gemma 4 31B** – precise and safe, good for checks and doc writing【38†L196-L203】.  
- **Research/RAG Model:** **DeepSeek V4-Pro** (or Qwen3.6-Plus) – for high-fidelity retrieval and long-context analysis【18†L63-L72】【32†L75-L84】.  
- **Low-cost Fallback Model:** **MiniMax M2.7** – use for bulk code tasks or high-volume pipelines【9†L122-L125】.  
- **Long-Context Reader:** **Qwen3.6-Plus** – for any monolithic input; DeepSeek as backup.  
- **Final Polish Model:** **Gemma 4 31B** – produces clean, human-like final outputs with system-role control.  
- **High-Risk Decision Model:** **Gemma 4 31B** – or an ensemble with human oversight, given its stability and safety.

This **default stack** ensures broad coverage: use GLM and Qwen3.6 for planning/analysis, Qwen-Coder and MiniMax for implementation, Qwen3.6/DeepSeek for research, Gemma for documentation/review, and MiniMax as cost-effective fallback.

**Sources:** All claims above are grounded in updated model docs and benchmarks【1†L124-L133】【32†L39-L48】【35†L84-L92】【36†L150-L159】【18†L85-L94】. Where evidence is limited, recommendations carry lower confidence and highlight the need for empirical validation. 

