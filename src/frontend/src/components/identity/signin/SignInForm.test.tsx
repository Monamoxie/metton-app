import { describe, it, expect, vi } from "vitest";
import { render } from "@testing-library/react";
import SignInForm from "./SignInForm";

vi.mock("next-intl", () => ({ useTranslations: () => (key: string) => key }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
  redirect: vi.fn(),
}));
vi.mock("@/hooks/use-recaptcha", () => ({
  default: () => ({ handleRecaptcha: vi.fn() }),
}));
vi.mock("@/services/auth-service", () => ({
  signIn: vi.fn(),
  persistUserSession: vi.fn(),
}));

describe("SignInForm", () => {
  it("posts the form, so a submit before JavaScript loads can't put the password in the URL", () => {
    const { container } = render(<SignInForm setIsFinished={vi.fn()} />);

    const form = container.querySelector("form");
    expect(form).not.toBeNull();
    expect(form?.getAttribute("method")?.toLowerCase()).toBe("post");
  });
});
