import { expect, test, type Page } from "@playwright/test";

const PAGES = [
  ["Overview", "Coverage Dashboard"],
  ["Station siting", "Station siting"],
  ["Wards", "Wards and equity"],
  ["Hospitals", "Hospitals"],
  ["Capability", "Emergency capability"],
  ["Algorithms", "Algorithms"],
  ["Report", "Report"],
  ["Assumptions", "Assumptions"],
] as const;

function trackProblems(page: Page): string[] {
  const problems: string[] = [];
  page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
  page.on("console", (m) => m.type() === "error" && !/tile\.openstreetmap|Failed to load resource/.test(m.text()) && problems.push(`console: ${m.text()}`));
  return problems;
}
const nav = (page: Page, name: string) => page.getByRole("navigation", { name: "Sections" }).getByRole("button", { name, exact: true });

test("every page loads real data without errors", async ({ page }) => {
  const problems = trackProblems(page);
  await page.goto("/app/");
  for (const [label, heading] of PAGES) {
    await nav(page, label).click();
    await expect(page.getByRole("heading", { level: 1, name: heading }).or(page.getByRole("heading", { level: 2, name: heading }))).toBeVisible();
    await expect(page.locator("[role=alert]")).toHaveCount(0);
  }
  await expect(page.getByText("Quick brown fox")).toHaveCount(0);
  expect(problems).toEqual([]);
});

test("overview shows real numbers and reacts to the station stepper", async ({ page }) => {
  await page.goto("/app/");
  const card = page.locator(".spot", { hasText: "Inside" }).first();
  await expect(card).toContainText(/\d+\.\d%/);
  const stepper = page.locator('[aria-label="New stations"]').first();
  await expect(stepper).toContainText("+3 stations");
  await page.getByRole("button", { name: "More stations" }).first().click();
  await expect(stepper).toContainText("+4 stations");
  for (let i = 0; i < 4; i++) await page.getByRole("button", { name: "Fewer stations" }).first().click();
  await expect(stepper).toContainText("+0 stations");
  await expect(page.getByText("Add stations to see who they bring inside the target.")).toBeVisible();
});

test("shared link restores the exact view", async ({ page }) => {
  await page.goto("/app/#/siting?t=15&d=2&k=5&m=ambulance_reach&s=normal&c=equity_weighted");
  await expect(page.getByRole("heading", { level: 1, name: "Station siting" })).toBeVisible();
  await expect(page.locator('[aria-label="New stations"]').first()).toContainText("+5 stations");
  await expect(page.getByRole("tab", { name: "Equity", exact: true })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("tab", { name: "2m", exact: true })).toHaveAttribute("aria-selected", "true");
  expect(page.url()).toContain("k=5");
  await page.getByRole("button", { name: "More stations" }).first().click();
  await expect.poll(() => page.url()).toContain("k=6");
  // Garbage in the link falls back to defaults instead of breaking the app.
  await page.goto("/app/#/nowhere?t=999&k=-4&s=bogus");
  await expect(page.getByRole("heading", { name: "Coverage Dashboard" })).toBeVisible();
  await expect(page.locator('[aria-label="New stations"]').first()).toContainText("+3 stations");
});

test("dispatch delay shortens the travel budget", async ({ page }) => {
  await page.goto("/app/");
  const inside = page.locator(".spot", { hasText: "Inside" }).first();
  await expect(inside).toContainText("Inside 10 min");
  await page.getByRole("tab", { name: "2m", exact: true }).click();
  await expect(inside).toContainText("Inside 8 min");
});

test("dark mode toggles and persists", async ({ page }) => {
  await page.goto("/app/");
  await page.getByRole("button", { name: /Switch to dark mode/ }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
});

test("before/after view shows two synchronised maps", async ({ page }) => {
  await page.goto("/app/#/siting?t=10&d=0&k=3&m=ambulance_reach&s=peak&c=underserved_population");
  await page.getByRole("tab", { name: "Before / after" }).click();
  await expect(page.locator(".leaflet-container")).toHaveCount(2);
  await expect(page.getByText("Before: today's network")).toBeVisible();
  await expect(page.getByText("After: +3 stations")).toBeVisible();
});

test("report page lists the recommended stations", async ({ page }) => {
  await page.goto("/app/#/report?t=10&d=0&k=3&m=ambulance_reach&s=peak&c=underserved_population");
  await expect(page.getByRole("heading", { name: "Recommended stations" })).toBeVisible();
  await expect(page.locator(".report-sheet tbody tr").first()).toBeVisible();
  await expect(page.getByRole("button", { name: /Print or save as PDF/ })).toBeVisible();
});

test("hospital access mode explains that stations do not apply", async ({ page }) => {
  await page.goto("/app/");
  await page.getByRole("tab", { name: "Access", exact: true }).click();
  await expect(page.getByText(/Hospital access ignores new stations/)).toBeVisible();
});

test("chart is keyboard operable", async ({ page }) => {
  await page.goto("/app/");
  const chart = page.getByRole("slider", { name: /Share of people by travel time/ });
  await chart.focus();
  await expect(chart).toHaveAttribute("aria-valuetext", /0-5 minutes/);
  await page.keyboard.press("ArrowRight");
  await expect(chart).toHaveAttribute("aria-valuetext", /5-10 minutes/);
});

test("OSM names are escaped in map tooltips (no script injection)", async ({ page }) => {
  const evil = "<img src=x onerror=\"window.__pwned=1\">Evil Hospital";
  await page.route("**/api/v1/coverage/cells**", async (route) => {
    const res = await route.fetch();
    const body = await res.json();
    body.hospitals[0].name = evil;
    await route.fulfill({ response: res, json: body });
  });
  await page.goto("/app/");
  const pin = page.locator(".leaflet-marker-icon").first();
  await pin.waitFor();
  await pin.dispatchEvent("mouseover");
  const tip = page.locator(".leaflet-tooltip.gh-tip").first();
  await expect(tip).toBeVisible();
  await expect(tip).toContainText("<img");   // shown as text, not parsed
  expect(await page.evaluate(() => (window as unknown as { __pwned?: number }).__pwned)).toBeUndefined();
});

test("ward CSV export defuses spreadsheet formulas", async ({ page }) => {
  await page.route("**/api/v1/wards**", async (route) => {
    const res = await route.fetch();
    const body = await res.json();
    body.wards.filter((w: { unassigned?: boolean; total_population: number }) => !w.unassigned && w.total_population >= 1000)[0].ward = "=HYPERLINK(\"http://evil\")";
    await route.fulfill({ response: res, json: body });
  });
  await page.goto("/app/");
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export wards as CSV" }).click();
  const path = await (await download).path();
  const csv = (await import("node:fs")).readFileSync(path!, "utf8");
  expect(csv).not.toMatch(/^"?=HYPERLINK/m);
  expect(csv).toContain("'=HYPERLINK");
});

test("route finder returns a path and a clear error outside the network", async ({ page }) => {
  await page.goto("/app/#/algorithms?t=10&d=0&k=3&m=ambulance_reach&s=peak&c=underserved_population");
  await expect(page.getByText("Travel time")).toBeVisible();
  const res = await page.request.post("/api/v1/route", { data: { lat: 0, lon: 0 } });
  expect(res.status()).toBe(404);
  expect((await res.json()).error.code).toBe("OUTSIDE_NETWORK");
  const nan = await page.request.post("/api/v1/route", { data: '{"lat": NaN, "lon": 77.5}', headers: { "Content-Type": "application/json" } });
  expect(nan.status()).toBe(422);
});

test("busy-ambulance control lowers expected coverage and is shareable", async ({ page }) => {
  test.setTimeout(240_000); // the first busy estimate runs a two-nearest-base search (~30 s cold)
  await page.goto("/app/#/overview?t=10&d=0&b=30&k=3&m=ambulance_reach&s=peak&c=underserved_population");
  await expect(page.getByRole("tab", { name: "30%", exact: true })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByText(/If 30% busy:/)).toBeVisible({ timeout: 120_000 });
  const read = async () => Number((await page.getByText(/If 30% busy:/).innerText()).match(/(\d+\.\d)%/)![1]);
  const busy = await read();
  await page.getByRole("tab", { name: "10%", exact: true }).click();
  await expect(page.getByText(/If 10% busy:/)).toBeVisible();
  expect(Number((await page.getByText(/If 10% busy:/).innerText()).match(/(\d+\.\d)%/)![1])).toBeGreaterThan(busy);
  expect(page.url()).toContain("b=10");
});

test("measured scenario is labelled as a bus-based bound; hospitals explain missing capacity", async ({ page }) => {
  await page.goto("/app/#/hospitals?t=10&d=0&b=0&k=3&m=ambulance_reach&s=peak&c=underserved_population");
  await expect(page.getByRole("radio", { name: /Measured traffic/ })).toHaveAttribute("title", /pessimistic bound/);
  await expect(page.getByText(/No bed counts are loaded/)).toBeVisible();
  await expect(page.getByRole("note").filter({ hasText: /Call the hospital before you travel/ })).toBeVisible();
  const res = await page.request.get("/api/v1/overview?threshold_min=10&scenario=measured");
  expect(res.status()).toBe(200);
  const meta = await (await page.request.get("/api/v1/meta")).json();
  expect(meta.traffic_calibration.trips_used).toBeGreaterThan(500);
  expect(meta.traffic_calibration.note).toMatch(/slower than an ambulance/);
});

test("capability page: evidence changes the answer, patient check explains the nearest hospital", async ({ page }) => {
  await page.goto("/app/#/capability?t=10&d=0&b=0&k=3&m=ambulance_reach&s=peak&c=underserved_population&e=cardiac&v=probable");
  const big = page.locator("span.text-5xl").first();
  await expect(big).toContainText(/\d+\.\d%/, { timeout: 90_000 });
  const probable = Number((await big.innerText()).replace("%", ""));
  await page.getByRole("tab", { name: "name", exact: true }).click();
  await expect(big).not.toHaveText(new RegExp(`^${probable}%`), { timeout: 90_000 });
  const stricter = Number((await big.innerText()).replace("%", ""));
  expect(stricter).toBeLessThan(probable);                 // weaker evidence dropped, fewer people covered
  expect(page.url()).toContain("v=name");
  await expect(page.getByText(/Click the map to place a patient/)).toBeVisible();
  await page.locator(".leaflet-container").click({ position: { x: 300, y: 200 } });
  await expect(page.getByText(/nearest hospital|No hospital that can treat/i).first()).toBeVisible({ timeout: 60_000 });
  await expect(page.getByText(/listed facilities cannot receive an emergency patient/)).toBeVisible();
});
