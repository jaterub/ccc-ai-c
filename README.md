# CCC AI

**AI agents do the work. A person approves every step that matters.**

A local control panel for running AI coding agents across several projects. See it with the rest of my work at [jaterub.github.io](https://jaterub.github.io).

I run several projects with Claude Code and Codex. The hard part stopped being the code and became the control: which agent is doing what, what it is allowed to touch, what it costs, and what is waiting for me. CCC puts that on one screen.

> **Status: in development.** The panel, the installer and the request matcher work and have automated tests. The "company of departments" around them is a design that no real project has completed end to end yet. The interface and the internal docs are in Spanish.

![Today view: decisions waiting, work in progress and projects](docs/today.png)

*Screenshots use made-up projects.*

## What it does

- **Shows what needs a decision.** Orders to approve, permissions an agent is asking for and pull requests ready to merge, from every project.
- **Separates who plans, who builds and who checks.** A read-only coordinator turns a request into an order. After approval, Codex or Claude Code works in its own Git worktree. The panel itself runs the agreed check, and the coordinator reviews the evidence.
- **Keeps a person in control.** Nothing merges without confirmation. An unanswered permission expires and is denied.
- **Measures the work.** Tokens, time, attempts and approvals per task. The token budget warns; it does not stop the agent yet.
- **Reuses parts between projects.** Agents, rules and permissions are stored with SHA-256 hashes, and the installer stops instead of overwriting local changes.
- **Matches requests between projects.** One project asks for something, and a tag search with no AI answers "have it", "similar" or "don't have it".

## One task, from request to review

**1. Approve.** Before an agent starts, I approve which files it may change, how the result is checked and how many tokens it may use.

![An order waiting for approval, with allowed files, check and token budget](docs/approve.webp)

**2. Review.** One agent builds, another checks, and I decide whether to publish.

![A finished order with the coordinator's verdict and the agent's summary](docs/review.webp)

**3. Measure.** Tokens, time and attempts stay on record for each task.

![Agents view with daily totals and a list of tasks](docs/usage.webp)

## How it is built

| Part | Choice | Why |
|---|---|---|
| Server | Python standard library only | Nothing to install, and small enough to audit |
| Interface | React, TypeScript, Vite | Works from a 390 px phone width to desktop |
| Source of truth | GitHub and the local folders | No second database to keep in sync |
| Access | Listens on `127.0.0.1` and rejects requests from other origins | The panel can run commands, so it stays closed by default |

GitHub Actions is set up to run the tests on Linux and Windows, plus a browser run on desktop and mobile widths with simulated data.

## Built the way it works

I build with AI coding agents. I decide what to build, set the limits and approve what ships. The agents write most of the code.

## Try it

You need Python 3.10+, Node.js 22+ and a GitHub token. Launching agents also needs Claude Code or Codex installed.

```bash
npm --prefix taller/panel/frontend ci
npm --prefix taller/panel/frontend run build
export GITHUB_TOKEN=<fine-grained token>
export CCC_PROYECTOS=<folder that holds your repos>
python taller/panel/panel.py
```

Then open `http://127.0.0.1:8765`. Token permissions and the Windows launcher are in the [panel guide](taller/panel/README.md).

Run the panel tests, which need no network:

```bash
python -m unittest discover -s taller/panel -p "test_*.py"
```

## Where things are

| Folder | Contents |
|---|---|
| [`taller/panel`](taller/panel) | The panel: server, interface and tests |
| [`piezas`](piezas) | Reusable agents, rules, permissions and checks |
| [`taller/instalador`](taller/instalador) | Installs those parts in a project and detects drift |
| [`proyectos`](proyectos) | What each project offers and asks for (made-up examples) |
| [`departamentos`](departamentos) | The organisation design: ten departments with their limits |
| [`CONTEXTO.md`](CONTEXTO.md) | What is done and what is not |

## Credits

The minimal-code rule and two review skills come from [ponytail](https://github.com/DietrichGebert/ponytail) (MIT, [license](piezas/reglas/LICENSE-ponytail)).
