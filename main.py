"""CLI for the Selenium Script Generator agent.

Usage:
    python main.py "Go to the login page, enter user@test.com into email, enter secret into password, click Login, verify dashboard is shown"
    python main.py --file examples/login_scenario.txt --out output/test_login
"""
import argparse
import sys

from agent import SeleniumGenerator
from llm_client import LLMClient


def read_scenario(args) -> str:
    if args.file:
        with open(args.file, encoding="utf-8") as f:
            return f.read()
    if args.scenario:
        return args.scenario
    if not sys.stdin.isatty():
        return sys.stdin.read()
    raise SystemExit("Provide a scenario as an argument, with --file, or via stdin.")


def main():
    p = argparse.ArgumentParser(description="Generate a Selenium POM test from a plain-English scenario.")
    p.add_argument("scenario", nargs="?", help="Scenario text")
    p.add_argument("--file", help="Read the scenario from a file")
    p.add_argument("--out", help="Write the .py test to output/<name>.py instead of stdout")
    args = p.parse_args()

    scenario = read_scenario(args)
    client = LLMClient()
    gen = SeleniumGenerator(client=client if client.live else None)
    script = gen.generate(scenario)

    if args.out:
        path = f"{args.out}.py"
        script.save(path)
        print(f"Wrote Selenium test ({len(script.steps)} steps) to {path}")
    else:
        print(script.code)

    mode = "live model" if gen.client.live else "offline mock"
    print(f"\n[generated via {mode}]", file=sys.stderr)


if __name__ == "__main__":
    main()
