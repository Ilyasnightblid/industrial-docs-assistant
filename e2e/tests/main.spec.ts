// One scenario against the running stack: sign in, upload, ask, click a source.
import { expect, test } from "@playwright/test";

const password = process.env.DEMO_PASSWORD ?? "demo-local-only";

test("sign in, upload, ask, open the cited source", async ({ page }) => {
  // A fresh reference each run: the same file twice would be refused as a duplicate.
  const code = `ZK-${Date.now() % 10000}`.padEnd(6, "0");
  const title = `essai-${code}-${Date.now()}`;

  await page.goto("/");
  await page.getByLabel("Adresse e-mail").fill("admin@demo.example");
  await page.getByLabel("Mot de passe").fill(password);
  await page.getByRole("button", { name: "Se connecter" }).click();

  await page.getByLabel("Espace").selectOption({ label: "Maintenance" });
  await page.getByLabel(/Ajouter un document/).setInputFiles({
    name: `${title}.md`,
    mimeType: "text/markdown",
    buffer: Buffer.from(
      `# Fiche d'essai ${title}\n\nDocument fictif.\n\n` +
        `## Réglage\nLe réglage de la machine d'essai ${code} se fait à 17 bar.\n`,
    ),
  });
  // Scoped to the document list: the answer also lists the document among its sources.
  const row = page.locator("section.documents").getByRole("listitem").filter({ hasText: title });
  await expect(row.getByText("prêt")).toBeVisible({ timeout: 180_000 });

  await page.getByLabel("Votre question").fill(`À quelle pression régler la machine ${code} ?`);
  await page.getByRole("button", { name: "Envoyer" }).click();
  const answer = page.locator("article.ASSISTANT").last();
  await expect(answer.locator("button.cite").first()).toBeVisible({ timeout: 120_000 });
  await answer.locator("button.cite").first().click();
  await expect(page.locator("aside.viewer")).toContainText("Fermer");

  page.on("dialog", (dialog) => void dialog.accept());
  await page.getByRole("button", { name: new RegExp(`Supprimer .*${title}`) }).click();
  await expect(row).toHaveCount(0);
});
