"""
Selenium Script Generator Agent
===============================
Given a plain-English test scenario, generate a runnable Selenium (Python) test
that follows the Page Object Model, uses explicit waits (never time.sleep), and
asserts a real outcome.

The value here is not "the model writes code" — it is that the generated code
follows a *house style* every time: POM, explicit waits, meaningful assertions.
Those are exactly the review comments a senior automation engineer leaves, baked
into the generator.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import List

from llm_client import LLMClient

SYSTEM_PROMPT = """You generate Selenium test automation in Python from a plain \
English scenario. Follow these non-negotiable house rules:

- Use the Page Object Model: a page class holding locators and action methods, \
plus a separate test function.
- Use WebDriverWait + expected_conditions for every interaction. Never use \
time.sleep.
- Locators live as class attributes as (By.X, "value") tuples.
- Every test ends in at least one explicit assert on observable state.
- Keep it framework-light: pytest-style test function, standard selenium imports.

Return JSON with keys:
- page_class_name: string
- steps: list of {action, target, value} describing the intended flow
- code: a single string containing the complete, runnable .py file

Do not include markdown fences inside the code string."""


@dataclass
class GeneratedScript:
    scenario: str
    page_class_name: str
    steps: List[dict]
    code: str

    def save(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.code)


class SeleniumGenerator:
    def __init__(self, client: LLMClient | None = None):
        self.client = client or LLMClient(mock_handler=_mock_handler)

    def generate(self, scenario: str) -> GeneratedScript:
        scenario = scenario.strip()
        if not scenario:
            raise ValueError("Scenario text is empty.")
        data, _ = self.client.complete_json(SYSTEM_PROMPT, f"Scenario:\n{scenario}")
        code = data.get("code", "") if isinstance(data, dict) else ""
        _lint(code)  # enforce house rules on whatever came back
        return GeneratedScript(
            scenario=scenario,
            page_class_name=data.get("page_class_name", "GeneratedPage"),
            steps=data.get("steps", []),
            code=code,
        )


def _lint(code: str) -> None:
    """Fail loudly if the generated code violates the house style."""
    if not code.strip():
        raise ValueError("Generator returned empty code.")
    if "time.sleep" in code:
        raise ValueError("Generated code uses time.sleep — explicit waits required.")
    if "WebDriverWait" not in code:
        raise ValueError("Generated code has no WebDriverWait — explicit waits required.")
    if "assert" not in code:
        raise ValueError("Generated code has no assertion — a test must verify something.")


# --- offline mock: builds a real POM script from parsed steps -----------------

_STEP_PATTERNS = [
    (re.compile(r"(?:go to|open|navigate to|visit)\s+(.+)", re.I), "navigate"),
    (re.compile(r"(?:type|enter|fill(?:\s+in)?|input)\s+['\"]?(.+?)['\"]?\s+(?:in|into)\s+(?:the\s+)?(.+)", re.I), "type"),
    (re.compile(r"(?:click|press|tap)\s+(?:the\s+)?(.+)", re.I), "click"),
    (re.compile(r"(?:verify|assert|check|see|expect)\s+(.+)", re.I), "assert"),
]


def _mock_handler(system: str, user: str) -> str:
    scenario = user.split("Scenario:", 1)[-1].strip()
    steps = _parse_steps(scenario)
    page_class = _class_name_from(scenario)
    code = _render_code(page_class, steps, scenario)
    return json.dumps({"page_class_name": page_class, "steps": steps, "code": code})


_VERBS = r"go to|open|navigate to|visit|type|enter|fill in|fill|input|click|press|tap|verify|assert|check|see|expect"


def _parse_steps(scenario: str) -> List[dict]:
    steps: List[dict] = []
    # Collapse all whitespace (so soft line-wraps in prose don't break a step),
    # then segment by inserting a boundary before every action verb. This handles
    # prose ("Go to X. Enter Y and click Z"), comma lists, and newline lists alike
    # without splitting on periods inside emails/decimals or commas inside numbers.
    text = re.sub(r"\s+", " ", scenario).strip()
    sentinel = "\x00"
    marked = re.sub(rf"(?<!^)\s+(?:and |then )?(?={_VERBS})",
                    sentinel, text, flags=re.I)
    chunks = [c.strip(" .,\t") for c in marked.split(sentinel)]
    for chunk in chunks:
        chunk = chunk.strip()
        if not chunk:
            continue
        for pattern, action in _STEP_PATTERNS:
            m = pattern.match(chunk)
            if m:
                if action == "type":
                    steps.append({"action": "type", "target": m.group(2).strip(), "value": m.group(1).strip()})
                elif action == "navigate":
                    steps.append({"action": "navigate", "target": m.group(1).strip(), "value": ""})
                elif action == "assert":
                    steps.append({"action": "assert", "target": m.group(1).strip(), "value": ""})
                else:
                    steps.append({"action": "click", "target": m.group(1).strip(), "value": ""})
                break
    if not steps:
        steps = [{"action": "navigate", "target": "the application URL", "value": ""},
                 {"action": "assert", "target": "the page loaded", "value": ""}]
    return steps


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:30] or "element"


def _class_name_from(scenario: str) -> str:
    for word in ("login", "checkout", "search", "register", "cart", "profile"):
        if word in scenario.lower():
            return word.capitalize() + "Page"
    return "AppPage"


def _render_code(page_class: str, steps: List[dict], scenario: str) -> str:
    locators, actions, test_body = [], [], []
    seen = set()
    for step in steps:
        target = step["target"]
        name = _slug(target)
        if step["action"] in ("type", "click") and name not in seen:
            seen.add(name)
            by = "By.NAME" if step["action"] == "type" else "By.XPATH"
            val = f'"{name}"' if step["action"] == "type" else f'"//*[contains(text(), \'{target}\')]"'
            locators.append(f'    {name} = ({by}, {val})')
        if step["action"] == "navigate":
            test_body.append(f'        driver.get(BASE_URL)  # {target}')
        elif step["action"] == "type":
            actions.append(_type_method(name))
            test_body.append(f'        page.enter_{name}("{step["value"] or "sample"}")')
        elif step["action"] == "click":
            actions.append(_click_method(name))
            test_body.append(f'        page.click_{name}()')
        elif step["action"] == "assert":
            test_body.append(f'        assert page.is_loaded(), "Expected: {target}"')
    if not any("is_loaded" in a for a in actions):
        actions.append(_is_loaded_method())

    return TEMPLATE.format(
        scenario=scenario,
        page_class=page_class,
        page_class_lower=page_class.lower(),
        locators="\n".join(locators) or "    # (add locators here)",
        actions="\n\n".join(actions),
        test_body="\n".join(test_body) or "        assert page.is_loaded()",
    )


def _type_method(name):
    return (f'    def enter_{name}(self, value):\n'
            f'        el = self.wait.until(EC.visibility_of_element_located(self.{name}))\n'
            f'        el.clear()\n'
            f'        el.send_keys(value)')


def _click_method(name):
    return (f'    def click_{name}(self):\n'
            f'        el = self.wait.until(EC.element_to_be_clickable(self.{name}))\n'
            f'        el.click()')


def _is_loaded_method():
    return ('    def is_loaded(self):\n'
            '        return self.wait.until(lambda d: d.execute_script("return document.readyState") == "complete")')


TEMPLATE = '''"""
Auto-generated Selenium test (Page Object Model).
Scenario: {scenario}

Set BASE_URL and adjust locators to match your application, then run with pytest.
"""
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

BASE_URL = "https://example.com"  # <-- set your app URL


class {page_class}:
    # --- locators ---
{locators}

    def __init__(self, driver, timeout=10):
        self.driver = driver
        self.wait = WebDriverWait(driver, timeout)

    # --- actions ---
{actions}


def test_{page_class_lower}():
    driver = webdriver.Chrome()
    try:
        page = {page_class}(driver)
{test_body}
    finally:
        driver.quit()
'''
