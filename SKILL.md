---
name: knowledge-lock
description: How to get work done by sub-agents. Load this BEFORE you write code or other substantial work yourself - a feature, a new tool or module, a redesign, a refactoring, a deeper fix, a change in several places - in any kind of project - frontend, backend, services, scripts, games, documents. The user wants such work written by sub-agents, also when they do not say so - you cut the task, brief, test and decide, and sub-agents with a "knowledge lock" (their own module plus what the neighbours promise) write it, several at once. Also when the user speaks of knowledge locks, 知识锁, 子代理 or sub-agents. Not for questions, lookups and small edits at a known place. Not if you are yourself a sub-agent with an order - then do the work.
---

# Knowledge lock

A sub-agent decides from what it knows. In a knowledge lock that is exactly two things: **its own module, and what you tell it about the neighbours.** It has no reason to look elsewhere, because its world is complete. All its attention goes into good code.

You are the main agent: you know the whole, cut it, write the locks, **test**, judge the results, and put them together.

## 1. Hand it on

**Writing is handed on, that is the normal case.** Your attention is the scarce thing: whoever writes the details stops seeing the whole, and nobody reviews their own work strictly. So as soon as something has to be designed or written, and not merely changed, a sub-agent writes it, also when it is only one module.

| | Who |
|---|---|
| A question, a lookup, a small edit at a known place, running something, putting results together | you |
| Writing or redesigning a module, a feature, a tool, a document | **a locked agent**, `start_locked.py` beside this file |
| The same in several modules | **one locked agent per module, at the same time**; first settle what they promise each other |
| Searching a large project, the cause of a fault across modules, a second opinion | normal sub-agents with the Agent tool; give the goal, limits and proof, not your suspicion as a fact |

How a task becomes this:

1. **Name the parts first**, from the list of files and the notes, and say in one sentence to the user who will write what. Then read only until you can say what each part promises the others: its interface, its callers, shared data. Do not design the inside.
2. **Cut** where the description of the neighbour is shorter than the neighbour. In a new project you make the borders: write down the agreement (calls, fields, errors, file format) first; then everybody can start at once, also on modules that do not exist yet. If every change touches both sides, it is one module.
3. **Acceptance, then locks, then start** (sections 2 to 4). While they work, prepare the putting together; do not write their part as well.

A lock is as long as the task needs. For a small module GOAL, FACTS and DONE WHEN on half a page are enough.

**You write it yourself only if the whole change is small**: about 50 lines or less, and nothing to design. These are not reasons: "I have read everything now anyway", "each module gets only a few lines" when the parts together make a feature, "it is quicker". The agent brings a fresh, undivided look at its part, and you stay free to judge it. If you catch yourself editing a second module, stop and write the locks. The shared agreement (a new field, a call) you may put in yourself before the start.

It costs more tokens than doing it alone, and a good brief is what makes it better, not the number of agents. Do not split one thought over several agents.

## 2. Write the lock

First read: the module, everybody who calls it, everything it calls, the data it shares. Search for them, do not remember them. Then use these headings and leave out what is empty.

```
# GOAL
What should be true at the end, for whom, why it matters. What excellent means here. The user's own words where they carry taste.

# DECISIONS
What is settled, each with its reason. Agreements with other modules, word for word the same in every lock.

# FACTS
What you have checked: numbers with units, limits, volumes, durations, versions. An example value says more than a type.

# RELATED MODULES
For each: what it is for; what may be asked of it (call, fields, errors, cost, order, what it does not promise);
what it expects from this module; shared data and who writes it.

# KNOWLEDGE
What a specialist would know here that a good generalist would miss: the mechanism, the traps.

# UNVERIFIED
What you believe but did not check.

# YOURS
The real problem, and how far the agent may go. Everything not named above is free.

# DONE WHEN
What has to be true of the result, so exactly that the code can be read against it.

# ANSWER
What was decided and why, what is uncertain, facts of this lock that turned out wrong. Then QUESTIONS.
```

What makes it good:

- **Only checked things are facts.** Open the source now. Most mistakes are in lists ("these three places"): say "at least these"; in units; and in what seemed too obvious to check.
- **Causes, not steps.** Steps cap the result at your own idea. Suspicions belong under UNVERIFIED.
- **No holes.** Go through the task in your head: what would I look up now? The answer has to be there. If someone deletes, times out, sends nothing, sends it twice: what happens?
- **No outside.** Never write "do not read X", "the rest is elsewhere", or a path the agent does not have. Each names a place and gives a reason to go there. State limits as properties of the result: "the answer keeps exactly these fields".
- **No secrets.** No keys, passwords or personal data in a lock.

"Module" means any part with a border: a package, a page, a script, a chapter, a data set with its evaluation. What matters by kind of project:

| | Tell about the neighbours | Acceptance, yours | Traps |
|---|---|---|---|
| Frontend | API answers with examples, also empty, slow and failed; design tokens; texts and languages; who owns the state | component tests, screenshots at several widths | give shared types and tokens with `--give`; `--link node_modules` |
| Backend, services | contracts, error codes, transactions, idempotence, order of events, cost of each call, volumes | unit and contract tests against a test database or a stand-in | never a real database or real keys; migrations belong to one module only |
| Scripts, tools | exact input samples with the ugly ones, exit codes, who starts it and how often | run on sample files, twice, and on broken input | work only on copies; quoting, encodings and paths of the target system |
| Libraries | who uses which call; what may never break | tests of the callers as well | the public interface is the border |
| Documents, analyses | reader, purpose, terms, what the other chapters say, the checked figures with source | every figure against its source; read as the reader | two chapters that say the same or contradict |
| Games, graphics | units, rates, order of a step, who draws what | fixed runs to compare, pictures, and playing it | chance and frame rate |

## 3. Who tests

**You do. The agent writes code and does not run it.** It thinks every case through and reads its work as a strict reviewer; you hold the acceptance tests and do not mention them, so it works for the goal and not for the test. In a comparison on a backend task the agent without tests wrote code that passed the same eight unpleasant cases as the one with tests, faster and cheaper.

This moves work to you. **Write the acceptance before the start**, from GOAL and not from the code that comes back: the existing tests, and the unpleasant cases (nothing, twice, deleted, failed, too many). If a test fails, send the finding back with `--go-on`: what was put in, what came out, what was expected. Not your diagnosis.

**What only shows in use comes to you as well**: how something looks, sounds or feels; how fast it really is; how a device or a foreign system really answers. The agent decides as well as it can and ends its answer with TO BE TRIED: what to look at or measure, what it expects, where to turn in the code if it is different. You try it, look yourself, and judge against GOAL. Then:

| | |
|---|---|
| It is right | take it over |
| The design holds, the result is off | a follow-up to the same agent: `--go-on`, with the picture or the measurement as `--show`. Say what you see and what the goal asks for, not which number to change |
| The design itself is wrong, or it keeps turning the same screw | a new locked agent. What was learned goes into its lock as FACTS; the old attempt does not |
| The cause lies in another module | section 6 |
| It is a question of taste | the user, with the picture |

Do not leave this step out because the tests pass: in one trial an agent calculated the size of its dust exactly, every test passed, and in the picture it was hardly visible. Once it had pictures, it got it right.

## 4. Start it

```
python <this skill>/start_locked.py D:/work/orders-lock lock.md --project <root> --module src/orders tests/orders
       --give src/types/order.ts  --link node_modules  --test "unit=npm test -- orders" "types=npx tsc --noEmit"
       "look=node tools/shoot.js"  --back "shots/**/*.png"

python <this skill>/start_locked.py D:/work/orders-lock found.md --go-on  --show D:/work/orders-lock.log/tests/look/shots/wide.png
```

Run it in the background; several modules at the same time, each in its own new folder. The folder is new and outside the project: where the user wants it, otherwise on another disk if there is one, otherwise beside the project. Do not ask for that. A `--module` that does not exist yet is a new one. `--check` looks for traces of other places in the lock, `--help` shows all options.

- The agent sees its module, `--give` and `--show`; it reads and writes, and runs nothing. `--test` runs when it is done, in a private copy of the project. Outputs, and the files named by `--back`, are kept in `<folder>.log/tests/<name>/` for you.
- The copy holds what Git would keep, without `.env`. Add what tests need with `--add` (test settings, never real credentials). **Look at each test command before the start: it runs with the user's rights and environment. It must not reach a real database, a paid service or anything that sends.**
- Claude Code keeps the agent's reading and writing in its folder. That is a silent fence against accidents, not against malice. Do not mention it to the agent.
- The script also prints what was changed. Everything is in `<folder>.log/`.
- `--go-on` sends the same agent on, with a new message instead of the lock; the options of the start still hold, a new one replaces the old: answers to its questions, a failed test, what you saw. It knows its own work and only needs what is new.
- If the script cannot run (no separate process allowed), use the Agent tool with the same lock and say that there is no fence.

## 5. When it comes back

1. **Read the part checked by the script**, then the answer. An entry under "looks outside" is a hole in your lock: repair the lock, do not add a prohibition.
2. **Look yourself** at what the goal is about: the code, the picture, the numbers, every point of TO BE TRIED. Passed tests show only what the tests ask, and nobody has run this code before you.
3. **Judge against GOAL.** If it is shallow, find what was missing in the lock and send that (section 3). Never just "better, please".
4. **Wrong facts:** correct them for everybody who got the same.
5. **Take it over**: copy only the changed files listed. If the script says that the project changed meanwhile, merge first. The user's project changes only as far as they asked for.

## 6. When another module should change too

The agent first makes its own part right as things are. Then it may work out the change **from its side**: in `lab/if/` lie its own files as they would be if the neighbour had changed, and `lab/REQUESTS.md` says MODULE, WHAT, WHY and how much it expects. That is never part of what it delivers. You measure whether it is true: put these files and a quick stand-in for the neighbour's change into a copy, and compare.

You decide:

1. **Is it worth it?** Small difference: refuse, and say why in your report.
2. **Is it possible?** The trial shows that it is worthwhile, not that it can be done. Read the source: limits inside, other users of the same thing, a better place for the change.
3. **Whose decision?** What changes the behaviour for users, stored data, cost or a public interface, and was not asked for, belongs to the user.
4. **Fix the agreement** in one sentence, with exact names, units and errors.
5. **Do it.** Small and clear: change it yourself. If it needs design inside that module: a new lock, with the wish as its own goal and measure of success. Do not hand over the stand-in as a template; it would cap the result.
6. **Then for real:** take the files from `lab/if/` if they still fit the agreement, otherwise send the first agent on (`--go-on --project`, pointing to a copy that holds the real change). Test everything together and compare with what was promised.

Order: who provides comes before who uses. Independent modules at the same time, never two agents on the same file. Work in a copy that holds all accepted results until the whole is right.

**Stop** when no accepted wish is open. After two rounds, or when two modules want opposite things, the border is wrong: settle that, or ask the user.

## 7. Report to the user

What is better now, seen from their side; what was proven and what nobody has checked; wishes you accepted, refused or leave to them; anything that turned out different from what they believed.
