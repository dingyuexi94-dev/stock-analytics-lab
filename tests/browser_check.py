"""Chromium end-to-end verification with original illustrative inputs."""
import argparse
from pathlib import Path
import re
import os
import sys

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from stocklab.example import illustrative_csvs

parser = argparse.ArgumentParser()
parser.add_argument("--url", default="http://127.0.0.1:8501")
parser.add_argument("--screenshots", action="store_true")
args = parser.parse_args()
expect.set_options(timeout=18000)
base = args.url.rstrip("/")
price, cal = illustrative_csvs()


def radio(page, label):
    page.locator("[data-testid=stRadio] label").filter(has=page.get_by_text(label, exact=True)).click()


def section(page, name):
    radio(page, name)
    expect(page.get_by_role("heading", name=name, exact=True)).to_be_visible()


def go(page, name):
    page.get_by_role("button", name=name, exact=True).click()


def number(page, label, number):
    field = page.get_by_role("spinbutton", name=label, exact=True)
    field.fill(str(number))
    field.press("Tab")


def choose(page, label, option):
    page.locator("[data-testid=stSelectbox]").filter(has=page.get_by_text(label, exact=True)).get_by_role("combobox").click()
    page.get_by_role("option", name=option, exact=True).click()


def capture(page, name, height=1010, dy=0):
    if args.screenshots:
        page.locator("[data-testid=stMain]").evaluate("(el, y) => el.scrollTop = y", dy)
        page.wait_for_timeout(360)
        page.mouse.move(2, 2)
        page.screenshot(path=str(ROOT / "assets" / name), animations="disabled",
                        clip={"x": 0, "y": 0, "width": page.viewport_size["width"], "height": height})


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.environ.get("STOCKLAB_CHROME"),
                                args=["--disable-background-networking"])
    page = browser.new_page(viewport={"width": 1450, "height": 1550}, device_scale_factor=1.2)
    failures = []
    page.on("pageerror", lambda error: failures.append(str(error)))
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base + "/") else route.abort())
    page.goto(base)
    expect(page.get_by_text("generated input series for teaching", exact=False)).to_be_visible(timeout=25000)
    expect(page.get_by_text("155 aligned sessions", exact=False)).to_be_visible()
    expect(page.locator(".js-plotly-plot:visible").first).to_be_visible()
    capture(page, "app-example.png", 1180)
    radio(page, "Upload CSV")
    expect(page.get_by_text("Upload prices and a session calendar", exact=False)).to_be_visible(timeout=20000)
    capture(page, "app-empty.png", 830)
    uploads = page.locator("input[type=file]")
    uploads.nth(0).set_input_files({"name": "prices.csv", "mimeType": "text/csv", "buffer": price})
    uploads.nth(1).set_input_files({"name": "sessions.csv", "mimeType": "text/csv", "buffer": cal.splitlines()[0] + b"\n" + b"\n".join(cal.splitlines()[2:])})
    expect(page.get_by_text("sessions.csv", exact=True)).to_be_visible()
    go(page, "Validate files")
    expect(page.get_by_text("outside the supplied trading calendar", exact=False)).to_be_visible()
    uploads.nth(1).set_input_files({"name": "complete.csv", "mimeType": "text/csv", "buffer": cal})
    expect(page.get_by_text("complete.csv", exact=True)).to_be_visible()
    go(page, "Validate files")
    expect(page.get_by_text("155 aligned sessions", exact=False)).to_be_visible()
    expect(page.locator(".js-plotly-plot:visible").first).to_be_visible()
    radio(page, "Illustrative Example")
    expect(page.get_by_text("generated input series for teaching", exact=False)).to_be_visible()
    go(page, "Run SMA replay")
    expect(page.get_by_role("heading", name="Realized out-of-sample NAV")).to_be_visible()

    section(page, "Portfolio Optimizer")
    number(page, "Upper weight bound (%)", 20)
    expect(page.get_by_text("Infeasible long-only bounds.", exact=False)).to_be_visible()
    number(page, "Upper weight bound (%)", 65)
    go(page, "Solve portfolios and frontier")
    expect(page.get_by_role("heading", name=re.compile("Efficient Frontier"))).to_be_visible(timeout=20000)
    fig = page.locator(".js-plotly-plot:visible").first
    expect(fig).to_be_visible()
    traces = fig.evaluate("(el) => el.data.map(t => [t.name, t.x.length])")
    assert ["Solved efficient frontier", 28] in traces, traces
    assert ["Feasible allocations", 500] in traces, traces
    assert {entry[0] for entry in traces} >= {
        "Equal Weight", "Minimum Variance", "Maximum Sharpe", "Maximum Sortino",
    }
    bars = page.locator(".js-plotly-plot:visible").nth(1)
    expect(bars).to_be_visible()
    expect(page.get_by_role("heading", name="Allocation comparison")).to_be_visible()
    expect(page.get_by_text("Current estimation window only.", exact=False)).to_be_visible()
    point = fig.evaluate("(el) => el.data[0].customdata[0]")
    assert all(asset + ":" in point[1] for asset in ["LAB-A", "LAB-B", "LAB-C"])
    assert fig.evaluate("(el) => el.data[0].hovertemplate.includes('Sharpe Ratio')")
    assert fig.evaluate("(el) => el.layout.annotations.some(a => a.text === 'Illustrative Example')")
    weights = bars.evaluate("(el) => el.data.flatMap(t => Array.from(t.x))")
    assert bars.evaluate("(el) => el.data.every(t => t.orientation === 'h')")
    axis_title = bars.locator(".xtitle").bounding_box()
    legend = bars.locator(".legend").bounding_box()
    assert axis_title and legend and legend["y"] > axis_title["y"] + axis_title["height"], (axis_title, legend)
    assert set(bars.evaluate("(el) => Array.from(el.data[0].y)")) == {
        "Equal Weight", "Minimum Variance", "Maximum Sharpe", "Maximum Sortino",
    }
    visible_labels = bars.locator(".ytick text").all_text_contents()
    assert set(visible_labels) == {"Equal Weight", "Minimum Variance", "Maximum Sharpe", "Maximum Sortino"}
    assert weights and max(weights) <= .650001 and min(weights) >= -1e-8
    capture(page, "app-optimizer.png", 1500)

    go(page, "Run rolling evaluation")
    expect(page.get_by_role("heading", name="Realized out-of-sample NAV")).to_be_visible(timeout=20000)
    marker = page.get_by_role("heading", name="Allocation comparison")
    section_top = marker.evaluate("(el) => document.querySelector('[data-testid=stMain]').scrollTop + el.getBoundingClientRect().top - 85")
    capture(page, "app-allocations.png", 1100, dy=section_top)

    section(page, "Valuation Studio")
    go(page, "Calculate scenario")
    expect(page.locator(".js-plotly-plot:visible").first).to_be_visible()
    choose(page, "Valuation model", "FCFF DCF")
    expect(page.get_by_role("spinbutton", name="WACC (%)", exact=True)).to_be_visible()
    go(page, "Calculate scenario")
    expect(page.get_by_text("DCF scenario per share", exact=True)).to_be_visible()
    metric = page.locator("[data-testid=stMetricValue]").first
    initial = metric.inner_text()
    number(page, "WACC (%)", 12)
    go(page, "Calculate scenario")
    expect(metric).not_to_have_text(initial)
    capture(page, "app-valuation.png", 1260)
    number(page, "WACC (%)", 2)
    go(page, "Calculate scenario")
    expect(page.get_by_text("discount rate must exceed growth", exact=False)).to_be_visible()

    section(page, "Risk & Performance")
    choose(page, "Out-of-sample run", "Rolling portfolio")
    expect(page.get_by_text("Minimum Variance", exact=False).filter(has_text="lookback returns")).to_be_visible()
    expect(page.get_by_text("Historical VaR (daily loss)", exact=True)).to_be_visible()
    expect(page.get_by_text("Expected shortfall (daily loss)", exact=True)).to_be_visible()
    expect(page.locator(".js-plotly-plot:visible").nth(4)).to_be_visible()
    assert page.locator(".js-plotly-plot:visible").first.evaluate(
        "(el) => el.layout.annotations.some(a => a.text === 'Illustrative Example')"
    )
    number(page, "LAB-A shock (%)", -20)
    impact = page.locator("[data-testid=stMetric]").filter(has_text="Estimated instantaneous impact")
    expect(impact).to_contain_text(re.compile(r"-[0-9]"))
    capture(page, "app-risk.png", 1480)
    assert not failures, failures
    assert not page.locator("[data-testid=stException]").count()
    browser.close()

print("Chromium: 4 modules, incomplete/valid CSV, SMA, constrained frontier, rolling replay, DCF edits, risk charts and stress verified.")
