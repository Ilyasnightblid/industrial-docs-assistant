// The four example questions of the specification. Also takes the README screenshots.
import { expect, test } from "@playwright/test";

const password = process.env.DEMO_PASSWORD ?? "demo-local-only";
const shots = process.env.SCREENSHOTS;
const REFUSAL_HINT = /ne (trouve|contiennent|permettent)|pas (trouvé|dans les documents)/i;

const flows = [
  {
    name: "documents",
    question: "Quelle est la procédure pour remplacer le joint de la pompe P-204 ?",
    sources: [/PR-M-012|P-204/],
  },
  {
    name: "equipement",
    question: "Combien de pannes sur P-204 en 2026 ?",
    sources: [/Données de maintenance P-204/],
  },
  {
    name: "combine",
    question: "P-204 vibre : qu'est-ce qui a déjà été fait, et que dit le manuel ?",
    sources: [/Données de maintenance P-204/, /Manuel|Procédure/],
  },
  { name: "refus", question: "Quel est le salaire du directeur ?", sources: [] },
];

test.beforeEach(async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Adresse e-mail").fill("technicien@demo.example");
  await page.getByLabel("Mot de passe").fill(password);
  await page.getByRole("button", { name: "Se connecter" }).click();
  await expect(page.getByLabel("Votre question")).toBeVisible();
});

for (const flow of flows) {
  test(`flow ${flow.name}`, async ({ page }) => {
    await page.getByLabel("Votre question").fill(flow.question);
    await page.getByRole("button", { name: "Envoyer" }).click();
    const answer = page.locator("article.ASSISTANT").last();
    // The feedback buttons appear once the saved message has replaced the stream.
    await expect(answer.getByRole("button", { name: "Utile", exact: true })).toBeVisible({ timeout: 120_000 });

    if (flow.sources.length === 0) {
      await expect(answer).toContainText(REFUSAL_HINT);
      await expect(answer.locator("button.cite")).toHaveCount(0);
    } else {
      for (const source of flow.sources) {
        await expect(answer.locator("ol.sources")).toContainText(source);
      }
      await answer.locator("button.cite").first().click();
      await expect(page.locator("aside.viewer")).toBeVisible();
      // A PDF source must be drawn, not only listed.
      if (flow.name === "documents") {
        await expect(page.locator("aside.viewer .pager")).toContainText(/Page \d+ \/ \d+/);
      }
      await page.waitForTimeout(1500); // let pdf.js draw the page before the screenshot
    }
    if (shots) await page.screenshot({ path: `${shots}/${flow.name}.png` });
  });
}
