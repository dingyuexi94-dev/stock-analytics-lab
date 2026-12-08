"""Chromium integration at a nested GitHub Pages-style mount, using original inputs."""
from argparse import ArgumentParser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import os
import re
import sys

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "src"))
from stocklab.example import illustrative_csvs

PREFIX = "/portfolio/beyond-the-market/"
parser = ArgumentParser()
parser.add_argument("--screenshots", action="store_true")
args = parser.parse_args()
expect.set_options(timeout=18000)


class Mounted(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        if not self.path.startswith(PREFIX):
            self.send_error(404)
            return
        self.path = "/" + self.path[len(PREFIX):]
        super().do_GET()


def field(page,label,value):
    locator = page.get_by_label(label, exact=True)
    locator.fill(str(value))
    return locator


def action(page,label):
    page.get_by_role("button", name=label, exact=True).click()


def rendered(page,name):
    graph = page.locator(f'[data-chart="{name}"]')
    expect(graph.locator(".main-svg").first).to_be_visible()
    return graph


def section(page,name):
    action(page,name)
    expect(page.get_by_role("heading",name=name,exact=True)).to_be_visible()


server=ThreadingHTTPServer(("127.0.0.1",0),partial(Mounted,directory=DOCS))
Thread(target=server.serve_forever,daemon=True).start()
base=f"http://127.0.0.1:{server.server_port}{PREFIX}"
bad_requests=[]
errors=[]
workers=[]

def route_request(route):
    if route.request.url.startswith(base):
        route.continue_()
    else:
        bad_requests.append(route.request.url)
        route.abort()

def check_response(response):
    if response.status>=400 and not response.url.endswith("/favicon.ico"):
        errors.append(f"{response.status}: {response.url}")

def instrument(context):
    context.route("**/*",route_request)
    context.on("response",check_response)

def capture(page,name):
    if args.screenshots:
        page.screenshot(path=DOCS/"assets"/name,animations="disabled")

try:
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get("STOCKLAB_CHROME"),args=["--disable-background-networking"])
        desktop=browser.new_context(viewport={"width":1440,"height":1080},device_scale_factor=1.2)
        instrument(desktop)
        page=desktop.new_page()
        page.on("pageerror",lambda error: errors.append(str(error)))
        page.on("worker",lambda worker: workers.append(worker.url))
        page.goto(base,wait_until="load")
        expect(page.get_by_text("155 aligned sessions",exact=False)).to_be_visible()
        expect(page.locator("#example-note")).to_contain_text("Illustrative Example")
        rendered(page,"market-prices");rendered(page,"market-returns");rendered(page,"market-volatility")
        field(page,"Short SMA sessions",12)
        action(page,"Update market charts")
        expect(page.locator(".status")).to_have_text("")
        action(page,"Run SMA replay")
        nav=rendered(page,"sma-nav")
        assert nav.evaluate("(el)=>el.data.length") == 2
        section(page,"Portfolio Optimizer")
        cloud=rendered(page,"portfolio-cloud")
        traces=cloud.evaluate("(el)=>el.data.map(t=>[t.name,t.x.length])")
        assert ["Feasible allocations",500] in traces and ["Solved efficient frontier",28] in traces
        assert {t[0] for t in traces}>={"Equal Weight","Minimum Variance","Maximum Sharpe","Maximum Sortino"}
        assert "LAB-A:" in cloud.evaluate("(el)=>el.data[0].customdata[0][1]")
        field(page,"Upper weight bound (%)",20)
        action(page,"Solve portfolios and frontier")
        expect(page.get_by_text("Infeasible long-only bounds",exact=False)).to_be_visible()
        field(page,"Upper weight bound (%)",65)
        action(page,"Solve portfolios and frontier")
        cloud=rendered(page,"portfolio-cloud")
        w=rendered(page,"portfolio-weights")
        assert max(w.evaluate("(el)=>el.data.flatMap(t=>Array.from(t.x))"))<=.650001
        assert set(w.locator(".ytick text").all_text_contents())=={
            "Equal Weight","Minimum Variance","Maximum Sharpe","Maximum Sortino"}
        expect(page.get_by_role("heading",name="Volatility contributions")).to_be_visible()
        page.locator("summary",has_text="Asset-specific bounds").click()
        page.get_by_label("Apply asset-specific bounds").check()
        field(page,"LAB-A lower (%)",10)
        field(page,"LAB-A upper (%)",55)
        action(page,"Solve portfolios and frontier")
        specific_cloud=rendered(page,"portfolio-cloud")
        ticks=specific_cloud.evaluate("""(el)=>el.data[0].customdata.map(row =>
          Number(row[1].match(/LAB-A: ([0-9.]+)%/)[1]))""")
        assert min(ticks)>=9.99 and max(ticks)<=55.01
        page.get_by_label("Apply asset-specific bounds").uncheck()
        action(page,"Solve portfolios and frontier")
        rendered(page,"portfolio-cloud")
        page.locator("summary",has_text="Asset-specific bounds").click()
        page.get_by_label("Risk contribution allocation").select_option("Maximum Sharpe")
        page.locator("summary",has_text="Covariance and correlation").click()
        rendered(page,"portfolio-correlation");rendered(page,"portfolio-covariance")
        action(page,"Run rolling evaluation")
        rendered(page,"rolling-nav")
        page.evaluate("scrollTo(0,0)")
        page.set_viewport_size({"width":1440,"height":1510})
        capture(page,"web-portfolio.png")

        section(page,"Valuation Studio")
        rendered(page,"pe-sensitivity")
        selector=page.get_by_label("Valuation model")
        for model,label in [("ddm","DDM scenario per share"),("npv","Net present value"),("capm","CAPM required return")]:
            selector.select_option(model);action(page,"Calculate scenario")
            expect(page.get_by_text(label,exact=True)).to_be_visible()
        selector.select_option("dcf");action(page,"Calculate scenario")
        rendered(page,"dcf-sensitivity")
        initial=page.locator(".card strong").first.inner_text()
        field(page,"WACC (%)",12);action(page,"Calculate scenario")
        expect(page.locator(".card strong").first).not_to_have_text(initial)
        field(page,"WACC (%)",2);action(page,"Calculate scenario")
        expect(page.locator("#workspace-error")).to_contain_text("discount rate must exceed growth")

        section(page,"Risk & Performance")
        page.get_by_label("Out-of-sample run").select_option("rolling")
        rendered(page,"risk-nav");rendered(page,"risk-drawdown");rendered(page,"risk-distribution")
        rendered(page,"risk-weights");rendered(page,"risk-costs")
        expect(page.get_by_text("Historical VaR (daily loss)",exact=True)).to_be_visible()
        expect(page.get_by_text("Expected shortfall (daily loss)",exact=True)).to_be_visible()
        field(page,"Historical loss confidence (%)",90).press("Tab")
        rendered(page,"risk-distribution")
        field(page,"LAB-A shock (%)",-30)
        scenario=page.locator(".card").filter(has_text="Estimated instantaneous impact")
        expect(scenario.locator("strong")).to_contain_text(re.compile(r"-\d"))

        price,calendar=illustrative_csvs()
        choice=page.get_by_label("Data source")
        choice.select_option("upload")
        section(page,"Market Intelligence")
        page.get_by_label("Prices CSV").set_input_files({"name":"prices.csv","mimeType":"text/csv","buffer":price})
        shortened=b"\n".join([calendar.splitlines()[0],*calendar.splitlines()[2:]])+b"\n"
        page.get_by_label("Session calendar CSV").set_input_files({"name":"missing.csv","mimeType":"text/csv","buffer":shortened})
        action(page,"Validate files")
        expect(page.locator("#workspace-error")).to_contain_text("outside the supplied trading calendar")
        page.get_by_label("Session calendar CSV").set_input_files({"name":"calendar.csv","mimeType":"text/csv","buffer":calendar})
        action(page,"Validate files")
        expect(page.get_by_text("155 aligned sessions",exact=False)).to_be_visible()
        rendered(page,"market-prices")
        expect(page.locator("#example-note")).to_be_hidden()
        assert workers and all(url.startswith(base) for url in workers)
        desktop.close()

        mobile=browser.new_context(viewport={"width":390,"height":844},device_scale_factor=1.2,is_mobile=True,has_touch=True)
        instrument(mobile)
        phone=mobile.new_page()
        phone.on("pageerror",lambda error: errors.append(str(error)))
        phone.goto(base,wait_until="load")
        rendered(phone,"market-prices")
        assert phone.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        capture(phone,"web-mobile.png")
        phone.get_by_role("button",name="Portfolio Optimizer",exact=True).tap()
        rendered(phone,"portfolio-cloud")
        assert phone.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        mobile.close();browser.close()
        assert not (bad_requests or errors),(bad_requests,errors)
finally:
    server.shutdown()
    server.server_close()

print("Chromium verified nested GitHub Pages paths, local-only resources and worker, all four modules, CSV, and a 390 px touch viewport.")
