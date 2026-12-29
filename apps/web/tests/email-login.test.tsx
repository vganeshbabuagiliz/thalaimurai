import React from "react";
import { render, screen, fireEvent, waitFor, cleanup } from "@testing-library/react";
import { afterEach, beforeEach, it, expect, vi } from "vitest";
import EmailLogin from "../app/components/email-login";
const api = vi.hoisted(() => ({ request: vi.fn() }));
vi.mock("../app/lib/api", () => api);
beforeEach(() => { api.request.mockReset(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("requests a code then verifies with CSRF and navigates to the server return URL", async () => {
  const assign = vi.fn(); vi.stubGlobal("location", { assign });
  api.request.mockResolvedValueOnce({ sent: true }).mockResolvedValueOnce({ url: "/join" });
  render(<EmailLogin csrf="csrf" next="/?museum=test" />);
  fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "relative@example.test" } });
  fireEvent.click(screen.getByText("Email me a code"));
  await screen.findByLabelText("Sign-in code");
  expect(api.request).toHaveBeenNthCalledWith(1, "/auth/email/start", { csrf: "csrf", body: { email: "relative@example.test", next: "/?museum=test" } });
  fireEvent.change(screen.getByLabelText("Sign-in code"), { target: { value: "123456" } });
  fireEvent.click(screen.getByText("Verify and sign in"));
  await waitFor(() => expect(assign).toHaveBeenCalledWith("/join"));
  expect(api.request).toHaveBeenNthCalledWith(2, "/auth/email/verify", { csrf: "csrf", body: { code: "123456" } });
});

it("preserves input on delivery failure and permits a retry", async () => {
  api.request.mockRejectedValueOnce(new Error("Email could not be sent.")).mockResolvedValueOnce({ sent: true });
  render(<EmailLogin csrf="csrf" />);
  fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "relative@example.test" } });
  fireEvent.click(screen.getByText("Email me a code"));
  await screen.findByRole("alert");
  expect((screen.getByLabelText("Email address") as HTMLInputElement).value).toBe("relative@example.test");
  fireEvent.click(screen.getByText("Email me a code"));
  await screen.findByLabelText("Sign-in code");
});

it("shows expiry feedback, limits immediate resend and allows another email", async () => {
  api.request.mockResolvedValueOnce({ sent: true }).mockRejectedValueOnce(new Error("Code expired."));
  render(<EmailLogin csrf="csrf" />);
  fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "relative@example.test" } });
  fireEvent.click(screen.getByText("Email me a code"));
  await screen.findByLabelText("Sign-in code");
  fireEvent.change(screen.getByLabelText("Sign-in code"), { target: { value: "123456" } });
  fireEvent.click(screen.getByText("Verify and sign in"));
  await screen.findByText("Code expired.");
  fireEvent.click(screen.getByText("Send another code"));
  await screen.findByText("Wait a minute before requesting another code.");
  expect(api.request).toHaveBeenCalledTimes(2);
  fireEvent.click(screen.getByText("Use another email"));
  expect(screen.queryByLabelText("Sign-in code")).toBeNull();
  expect((screen.getByLabelText("Email address") as HTMLInputElement).disabled).toBe(false);
});
