// @vitest-environment jsdom
import { describe, expect, it } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";
import { OptionsPage } from "../components/OptionsPage";

describe("OptionsPage", () => {
  it("renders default tone and length selects", async () => {
    render(<OptionsPage />);
    expect(await screen.findByText("Default tone")).toBeInTheDocument();
    expect(screen.getByText("Default length")).toBeInTheDocument();
  });

  it("updates greeting field on input", async () => {
    render(<OptionsPage />);
    const greetingInput = await screen.findByPlaceholderText('e.g. "Hi [Name],"');
    fireEvent.change(greetingInput, { target: { value: "Hello there," } });
    expect(greetingInput).toHaveValue("Hello there,");
  });

  it("shows saved confirmation after clicking save", async () => {
    render(<OptionsPage />);
    const saveButton = await screen.findByRole("button", { name: /save preferences/i });
    fireEvent.click(saveButton);
    expect(await screen.findByText(/preferences saved successfully/i)).toBeInTheDocument();
  });

  it("resets saved confirmation when a field changes after saving", async () => {
    render(<OptionsPage />);
    const saveButton = await screen.findByRole("button", { name: /save preferences/i });
    fireEvent.click(saveButton);
    expect(await screen.findByText(/preferences saved successfully/i)).toBeInTheDocument();

    const signOffInput = screen.getByPlaceholderText('e.g. "Best regards,"');
    fireEvent.change(signOffInput, { target: { value: "Cheers," } });
    expect(screen.queryByText(/preferences saved successfully/i)).not.toBeInTheDocument();
  });
});
