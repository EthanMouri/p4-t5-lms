import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import FormattedAnswer from "./FormattedAnswer";

it("renders headings, bold text, inline code, bullet and numbered lists, and preserves fenced code whitespace",()=>{
  const text = "## Example\r\n\r\nUse **integer division** with `int`.\n\n- First\n- Second\n\n3. Third\n4. Fourth\n\n```java\nint x = 5;\n    System.out.println(x);\n```\n\n<iframe src=x>";
  const {container}=render(<FormattedAnswer text={text}/>);
  expect(screen.getByRole("heading",{name:"Example"})).toBeInTheDocument();
  expect(container.querySelector("strong")).toHaveTextContent("integer division");
  expect(container.querySelector("p code")).toHaveTextContent("int");
  expect(container.querySelector("pre code")?.textContent).toBe("int x = 5;\n    System.out.println(x);");
  expect(screen.getAllByRole("listitem")).toHaveLength(4);
  expect(container.querySelector("ol")).toHaveAttribute("start","3");
  expect(screen.getByText("<iframe src=x>")).toBeInTheDocument();
  expect(container.querySelector("iframe")).toBeNull();
});
it("handles incomplete fences, ordinary text, single list items and empty input",()=>{
  const {container,rerender}=render(<FormattedAnswer text={"Plain * text and `unfinished\n- Item\n1. Item\n```\n    code"}/>);
  expect(container.querySelector("pre")?.textContent).toBe("    code");
  expect(screen.getAllByRole("listitem")).toHaveLength(2);
  rerender(<FormattedAnswer text=""/>);
  expect(container.textContent).toBe("");
});

it("renders comparison tables with safe text, heading cells, formatting and following content",()=>{
  const text = "| **Feature** | HashSet | ArrayList |\n| :--- | ---: | :---: |\n| Duplicate values | No | Yes |\n| Method | `a \\| b` | <img src=bad> |\n\nNext steps.";
  const {container}=render(<FormattedAnswer text={text}/>);
  expect(screen.getByRole("table")).toBeInTheDocument();
  expect(screen.getAllByRole("columnheader")).toHaveLength(3);
  expect(screen.getAllByRole("row")).toHaveLength(3);
  expect(container.querySelector("th strong")).toHaveTextContent("Feature");
  expect(container.querySelector("td code")).toHaveTextContent("a | b");
  expect(screen.getByText("<img src=bad>")).toBeInTheDocument();
  expect(container.querySelector("img")).toBeNull();
  expect(screen.getByText("Next steps.")).toBeInTheDocument();
});
it("leaves malformed table text readable without swallowing later content",()=>{
  const {container,rerender}=render(<FormattedAnswer text={"| Broken header |\n| --- |\n| A | B |\n| --- | -- |\n| Not a table\nAfter"} />);
  expect(screen.queryByRole("table")).not.toBeInTheDocument();
  expect(screen.getByText("After")).toBeInTheDocument();
  rerender(<FormattedAnswer text={"| A | B |\n| --- | --- |\n| 1 | 2 |\n| wrong | count | extra |\nLast"} />);
  expect(screen.getByRole("table")).toBeInTheDocument();
  expect(screen.getByText("| wrong | count | extra |")).toBeInTheDocument();
  expect(container.querySelectorAll("tbody tr")).toHaveLength(1);
  rerender(<FormattedAnswer text="| A | B |"/>);
  expect(screen.queryByRole("table")).not.toBeInTheDocument();
});
