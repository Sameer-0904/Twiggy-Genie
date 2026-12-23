import { act, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    replace: vi.fn(),
    push: vi.fn(),
  }),
  usePathname: () => "/profile",
}));

import { FormattedMessageText } from "@/components/genie/message-bubbles/rich-text";
import { LeftSidebar } from "@/components/shared/left-sidebar";
import { useSmoothStream } from "@/hooks/use-smooth-stream";
import { authActions } from "@/stores/auth-store";
import { genieActions } from "@/stores/genie-store";

afterEach(() => {
  authActions.resetForTest();
  genieActions.reset();
  vi.restoreAllMocks();
});

function StreamProbe({ text, active }: { text: string; active: boolean }) {
  const { displayedText, isRevealing } = useSmoothStream(text, active);
  return (
    <div>
      <span data-testid="stream-text">{displayedText}</span>
      <span data-testid="stream-state">{isRevealing ? "revealing" : "done"}</span>
    </div>
  );
}

describe("Sidebar Profile Merge & Smooth Streaming", () => {
  it("merges Profile and Preferences into one /profile sidebar item", () => {
    render(<LeftSidebar />);

    const profileLink = screen.getByRole("link", { name: "Profile & Preferences" });
    expect(profileLink.getAttribute("href")).toBe("/profile");
    expect(screen.queryByRole("link", { name: "Preferences" })).toBeNull();
  });

  it("hides partial trailing markdown delimiters while streaming", () => {
    const { container } = render(
      <FormattedMessageText content="Try **Kadai Paneer" partial={true} />,
    );
    expect(container.textContent).toBe("Try Kadai Paneer");
    expect(container.querySelector("strong")?.textContent).toBe("Kadai Paneer");

    const { container: trailingAsterisk } = render(
      <FormattedMessageText content="Hello **" partial={true} />,
    );
    expect(trailingAsterisk.textContent).toBe("Hello ");
  });

  it("snaps loaded history immediately and reveals live streams smoothly across frames", () => {
    const historyRender = render(
      <StreamProbe text="Loaded saved reply from database." active={false} />,
    );
    expect(historyRender.getByTestId("stream-text").textContent).toBe(
      "Loaded saved reply from database.",
    );
    expect(historyRender.getByTestId("stream-state").textContent).toBe("done");
    historyRender.unmount();

    let nextFrameCb: FrameRequestCallback | null = null;
    let fakeNow = 1000;
    vi.spyOn(performance, "now").mockImplementation(() => fakeNow);
    vi.spyOn(window, "requestAnimationFrame").mockImplementation((cb) => {
      nextFrameCb = cb;
      return 1;
    });
    vi.spyOn(window, "cancelAnimationFrame").mockImplementation(() => undefined);

    const longBurst =
      "I found spicy vegetarian Kadai Paneer and Dal Makhani ready for delivery under ₹300!";

    const { rerender } = render(<StreamProbe text="" active={true} />);
    rerender(<StreamProbe text={longBurst} active={true} />);

    // Frame 0 starts empty and advances gradually rather than dumping the full burst at once
    expect(screen.getByTestId("stream-text").textContent).toBe("");
    expect(screen.getByTestId("stream-state").textContent).toBe("revealing");

    act(() => {
      fakeNow += 16;
      nextFrameCb?.(fakeNow);
    });
    const afterOneFrame = screen.getByTestId("stream-text").textContent || "";
    expect(afterOneFrame.length).toBeGreaterThan(0);
    expect(afterOneFrame.length).toBeLessThan(longBurst.length);

    // Turning active=false mid-backlog continues revealing smoothly until finished
    rerender(<StreamProbe text={longBurst} active={false} />);
    expect(screen.getByTestId("stream-state").textContent).toBe("revealing");

    for (let i = 0; i < 60 && screen.getByTestId("stream-state").textContent === "revealing"; i += 1) {
      act(() => {
        fakeNow += 16;
        nextFrameCb?.(fakeNow);
      });
    }

    expect(screen.getByTestId("stream-text").textContent).toBe(longBurst);
    expect(screen.getByTestId("stream-state").textContent).toBe("done");
  });
});
