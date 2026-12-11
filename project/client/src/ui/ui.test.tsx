import { act, fireEvent, render, renderHook, screen, waitFor } from "@testing-library/react";
import { useTranslation } from "react-i18next";
import { useDraft } from "./drafts";
import { historyReducer, useHistory } from "./history";
import { handleKey } from "./keys";
import { useOptimistic } from "./optimistic";
import { ComputingLine, ConfirmDelete, Empty, ErrorLine, Info, NotReady, Status } from "./parts";

test("rule 10: undo and redo every edit; a new edit clears redo", () => {
  const { result } = renderHook(() => useHistory(0));
  act(() => result.current.set(1));
  act(() => result.current.set(2));
  act(() => result.current.undo());
  expect(result.current.value).toBe(1);
  act(() => result.current.redo());
  expect(result.current.value).toBe(2);
  act(() => result.current.undo());
  act(() => result.current.set(5));
  expect(result.current.canRedo).toBe(false);
  expect(historyReducer({ past: [], present: 1, future: [] }, { type: "undo" }).present).toBe(1);
});

test("rule 12: keys", () => {
  const calls: string[] = [];
  const h = { fullScreen: () => calls.push("F"), cancel: () => calls.push("Esc"),
    undo: () => calls.push("undo"), redo: () => calls.push("redo") };
  handleKey(new KeyboardEvent("keydown", { key: "f" }), h);
  handleKey(new KeyboardEvent("keydown", { key: "Escape" }), h);
  handleKey(new KeyboardEvent("keydown", { key: "z", ctrlKey: true }), h);
  handleKey(new KeyboardEvent("keydown", { key: "y", ctrlKey: true }), h);
  const input = document.createElement("input");
  const typed = new KeyboardEvent("keydown", { key: "f" });
  Object.defineProperty(typed, "target", { value: input });
  handleKey(typed, h);                                   // typing "f" in a field is not a shortcut
  expect(calls).toEqual(["F", "Esc", "undo", "redo"]);
});

test("rule 9: typed text survives closing the panel", () => {
  function Field() {
    const [v, set] = useDraft("scenario-name");
    return <input aria-label="name" value={v} onChange={(e) => set(e.target.value)} />;
  }
  const first = render(<Field />);
  fireEvent.change(screen.getByLabelText("name"), { target: { value: "Morning, snow" } });
  first.unmount();
  render(<Field />);
  expect(screen.getByLabelText("name")).toHaveValue("Morning, snow");
});

test("rule 8 example: the choice shows at once and goes back if saving fails", async () => {
  let fail = true;
  let release: () => void = () => {};
  const save = () => new Promise<void>((ok, err) => { release = () => (fail ? err(new Error("x")) : ok()); });
  const { result } = renderHook(() => useOptimistic("ambulance", save));
  let p: Promise<void>;
  act(() => { p = result.current.choose("fire"); });
  expect(result.current.value).toBe("fire");               // at once
  await act(async () => { release(); await p; });
  expect(result.current.value).toBe("ambulance");          // went back
  expect(result.current.error).toBeTruthy();
  fail = false;
  act(() => { p = result.current.choose("fire"); });
  await act(async () => { release(); await p; });
  expect(result.current.value).toBe("fire");
});

test("rules 1, 3, 4, 6, 7: info, empty, error, status, not ready", () => {
  const onAction = vi.fn();
  render(<>
    <Info text="People present follows the hour of the scenario." />
    <Empty action="New scenario" onAction={onAction} />
    <ErrorLine>The scenario could not be saved. Try again.</ErrorLine>
    <Status kind="ok">Synced</Status>
    <NotReady ready={false}><button type="button" onClick={onAction}>Recommend</button></NotReady>
  </>);
  expect(screen.queryByRole("note")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "More information" }));
  expect(screen.getByRole("note")).toHaveTextContent("People present");
  fireEvent.click(screen.getByRole("button", { name: "New scenario" }));
  expect(onAction).toHaveBeenCalledTimes(1);
  expect(screen.getByRole("alert")).toHaveTextContent("could not be saved");
  expect(screen.getByText(/Synced/).textContent).toBe("✓ Synced");
  fireEvent.click(screen.getByRole("button", { name: "Recommend" }));
  expect(onAction).toHaveBeenCalledTimes(1);               // greyed, takes no click, still shown
  expect(screen.getByRole("button", { name: "Recommend" })).toBeVisible();
});

test("rule 2: computing line shows progress", () => {
  const { rerender } = render(<ComputingLine progress={0.4} />);
  expect(screen.getByRole("progressbar", { name: "Computing" })).toHaveAttribute("aria-valuenow", "0.4");
  rerender(<ComputingLine progress={null} />);
  expect(screen.queryByRole("progressbar")).toBeNull();
});

test("rule 11 example: confirmation names exactly what is deleted", () => {
  function D() {
    const { t } = useTranslation();
    return <ConfirmDelete question={t("ui.delete_scenario", { name: "Morning, snow", count: 6 })} onConfirm={() => {}} onCancel={() => {}} />;
  }
  render(<D />);
  expect(screen.getByRole("dialog")).toHaveTextContent("Delete scenario 'Morning, snow' and its 6 changes?");
});

test("F key toggles the full-screen map in the app", async () => {
  const { default: App } = await import("../App");
  render(<App />);
  fireEvent.keyDown(window, { key: "f" });
  await waitFor(() => expect(screen.queryByTestId("left-panel")).toBeNull());
  fireEvent.keyDown(window, { key: "f" });
  await waitFor(() => expect(screen.getByTestId("left-panel")).toBeInTheDocument());
});
