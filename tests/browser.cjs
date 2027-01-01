const { chromium } = require(process.env.PLAYWRIGHT_PATH || "playwright");
const assert = require("node:assert/strict");
const path = require("node:path");
(async () => {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({
      viewport: { width: 1280, height: 720 },
      reducedMotion: "reduce",
    });
    const errors = [];
    page.on("pageerror", (err) => errors.push(err.message));
    page.setDefaultTimeout(9000);
    const shot = async (name, fullPage = true) => {
      await page.evaluate(async () => {
        await document.fonts.ready;
        await Promise.all(
          [...document.images].map((img) => img.decode().catch(() => {})),
        );
      });
      if (process.env.SHOTS)
        await page.screenshot({
          path: path.join(process.env.SHOTS, "take-" + name + ".jpg"),
          quality: 96,
          animations: "disabled",
          fullPage,
        });
    };
    const button = (name) => page.getByRole("button", { name, exact: true });
    const click = async (name) => button(name).click();
    const nav = async (name) =>
      page.getByRole("link", { name, exact: true }).click();
    await page.goto("http://127.0.0.1:18462/");
    await button("Saturn").waitFor();
    await shot("home");
    await click("Saturn");
    const check = "Checks for fact 1, 7 of 7 passed";
    await button(check).waitFor();
    await shot("results");
    await click(check);
    await page.getByText("Trace this decision", { exact: true }).click();
    await shot("proof");
    await click("Rejected 4");
    await page
      .getByText("Dimensional unit may have lost an exponent", { exact: false })
      .first()
      .waitFor();
    await shot("reject");
    await click("Fetch as reader");
    await button("Fetch next").waitFor();
    await shot("first");
    await click("Fetch next");
    await button("Fetch next").waitFor();
    await shot("second");
    await click("History");
    await page.getByText("6 distinct facts", { exact: true }).waitFor();
    assert.equal(await page.locator(".delivery").count(), 2);
    await shot("history", false);
    await click("Close");
    await nav("Explore");
    await click("Mercury Ambiguous");
    await button("Mercury (planet)").waitFor();
    await shot("mercury");
    await nav("Evaluation");
    await button("Models").waitFor();
    await shot("sample");
    await click("Models");
    await shot("models");
    await click("Cost & load");
    await shot("targets");
    await page.getByLabel("Device life").selectOption({ label: "2,000 hours" });
    assert.equal(
      await page.locator("#fresh-cost").textContent(),
      (await page.locator(".price").first().textContent()) + " local",
    );
    await shot("short");
    await page.locator("#hours").selectOption({ label: "6,000 hours" });
    await page.locator("#overhead").fill("1500");
    assert.match(await page.locator("#combined").innerText(), /Above/);
    await page.locator("#overhead").fill("300");
    assert.match(await page.locator("#combined").innerText(), /0.10375/);
    await shot("budget");
    await click("Experiments");
    await shot("experiments");
    console.log(
      await page
        .locator("#study-3 h2,#study-3 h3")
        .evaluateAll((els) =>
          els.map((e) => [
            e.innerText,
            e.offsetTop,
            e.getBoundingClientRect().top + scrollY,
          ]),
        ),
    );
    for (const width of [320, 375, 768, 1024, 1440]) {
      await page.setViewportSize({ width, height: 800 });
      for (const name of [
        "Experiments",
        "Cost & load",
        "Models",
        "Sample audit",
      ]) {
        await click(name);
        const scroll = await page.evaluate(
          () => document.documentElement.scrollWidth,
        );
        assert.ok(
          scroll <= width,
          name + " width " + width + " overflow " + scroll,
        );
      }
    }
    await nav("Explore");
    await click("Zorvathia Empty");
    await page.locator("#output").getByRole("heading").first().waitFor();
    assert.match(
      await page.locator("#output").innerText(),
      /No unseen matches/,
    );
    assert.equal(errors.length, 0, errors.join("; "));
    console.log("Browser checks passed");
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
