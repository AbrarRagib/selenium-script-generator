# 02 · Selenium Script Generator Agent

Describe a test in plain English; get back a **runnable Selenium (Python) test**
that follows the Page Object Model, uses explicit waits (never `time.sleep`), and
ends in a real assertion.

```bash
python main.py "Go to the login page, enter user@test.com into email, enter secret into password, click Login, verify dashboard is shown"
```

---

## Why it matters (the QA lesson)

The point of this agent is **not** "an LLM can write code." The point is that the
generated code follows a *house style* every single time — the exact things a
senior automation engineer would demand in code review:

- **Page Object Model** — locators and actions live in a page class, tests stay
  readable and maintainable.
- **Explicit waits only** — `WebDriverWait` + `expected_conditions`, never a raw
  sleep. Flaky tests are usually sleep-driven tests.
- **A meaningful assertion** — a "test" that navigates but never verifies anything
  is theatre.

These rules are enforced by a linter (`_lint`) that runs on *every* output —
including the model's. If a rule is violated, generation fails loudly rather than
handing you bad automation. That guardrail is the real product.

---

## Run it

Offline (no key, no dependencies needed to *generate* — Selenium is only needed to
*run* the result):

```bash
python main.py --file examples/login_scenario.txt --out output/test_login
```

With the real model:

```bash
pip install anthropic
export ANTHROPIC_API_KEY=sk-ant-...
python main.py --file examples/login_scenario.txt
```

The offline mode parses your scenario into `navigate / type / click / assert`
steps and renders a POM script from them. The live model handles messier prose and
infers better locators.

---

## How it works

```
"Go to login, enter email, click Login, verify dashboard"
      │
      ▼
 parse into steps  ──►  [navigate, type, click, assert]
      │
      ▼
 render POM script  ──►  _lint (enforce house rules)  ──►  test_login.py
```

The scenario parser is deliberately robust: it collapses line-wraps, segments on
action verbs (so it survives prose, comma-lists, and newline-lists), and keeps
emails and decimals intact.

## Test it

```bash
pytest
```

Includes a test that `compile()`s the generated code — so a syntax regression
fails the build.

---

## Extend it

- Swap the locator strategy: generate `data-testid` selectors instead of XPath.
- Emit Playwright instead of Selenium by adding a second renderer.
- Add a `conftest.py` with a shared WebDriver fixture and generate fixture-based
  tests.

Part of the [SQA AI Agents](../README.md) learning collection.
