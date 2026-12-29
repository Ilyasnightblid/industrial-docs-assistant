import { cleanup, render } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { parseEvents, type Source } from "./api";
import Answer, { linkCitations } from "./Answer";
import Login from "./Login";

afterEach(cleanup);

const source: Source = {
  n: 1,
  kind: "DOCUMENT",
  document_id: "d",
  title: "Manuel",
  page: 2,
  excerpt: "40 Nm",
};

test("shows that the company is fictional", () => {
  const { container } = render(<Login onDone={() => {}} />);
  expect(container.textContent).toContain("Entreprise fictive");
});

test("parses complete events and keeps the unfinished one", () => {
  const { events, rest } = parseEvents(
    'event:token\ndata:{"text":"a"}\n\nevent: done\ndata: {}\n\nevent:tok',
  );
  expect(events).toEqual([
    { name: "token", data: { text: "a" } },
    { name: "done", data: {} },
  ]);
  expect(rest).toBe("event:tok");
});

test("only markers that match a source become links", () => {
  expect(linkCitations("a [1] b [2]", [source])).toBe("a [\\[1\\]](#source-1) b [2]");
});

test("a citation is a button that opens its source", () => {
  const onOpen = vi.fn();
  const { getByRole } = render(<Answer text="Serrer [1]." sources={[source]} onOpen={onOpen} />);
  getByRole("button", { name: "[1]" }).click();
  expect(onOpen).toHaveBeenCalledWith(source);
});

test("raw HTML from the model is never rendered", () => {
  const { container } = render(
    <Answer text={'<img src=x onerror="alert(1)"><script>1</script>ok'} sources={[]} onOpen={() => {}} />,
  );
  expect(container.querySelector("img, script")).toBeNull();
});
