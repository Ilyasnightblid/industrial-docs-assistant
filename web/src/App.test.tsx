import { render } from "@testing-library/react";
import { expect, test } from "vitest";
import App from "./App";

test("shows the application title", () => {
  const { container } = render(<App />);
  expect(container.textContent).toContain("Assistant documentaire industriel");
});
